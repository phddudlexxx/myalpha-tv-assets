#!/usr/bin/env python3
"""
CallPatch native Mac mixer — mic + music into BlackHole for WhatsApp.

Primary path (afternoon proven): duplex Stream at 48 kHz (MacBook mic → BlackHole).
Fallback: separate input/output streams with resampling (Bluetooth headsets).
Optional monitor stream: same mix on earphones/speakers so you hear what they hear.
"""

from __future__ import annotations

import collections
import subprocess
import threading
from pathlib import Path

import numpy as np

try:
    import sounddevice as sd
except ImportError as e:  # pragma: no cover
    raise SystemExit(
        "sounddevice missing. Run ./run.sh once, or:\n"
        "  pip install -r requirements.txt\n"
        "  brew install portaudio"
    ) from e


SAMPLE_RATE = 48000
CHANNELS = 2
BLOCK = 1024


def refresh_portaudio() -> None:
    """Force Core Audio re-scan so newly connected Bluetooth devices appear."""
    try:
        sd._terminate()  # noqa: SLF001 — PortAudio caches devices until re-init
    except Exception:
        pass
    try:
        sd._initialize()  # noqa: SLF001
    except Exception:
        # Older sounddevice still works with query_devices after terminate failure
        pass


def input_devices(*, refresh: bool = False) -> list[tuple[int, str]]:
    if refresh:
        refresh_portaudio()
    out: list[tuple[int, str]] = []
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] >= 1:
            out.append((i, d["name"]))
    return out


def output_devices(*, refresh: bool = False) -> list[tuple[int, str]]:
    if refresh:
        refresh_portaudio()
    out: list[tuple[int, str]] = []
    for i, d in enumerate(sd.query_devices()):
        if d["max_output_channels"] >= 1:
            out.append((i, d["name"]))
    return out


def prefer_index(devices: list[tuple[int, str]], prefer: list[str], exclude: list[str] | None = None) -> int:
    exclude = exclude or []
    for i, name in devices:
        lower = name.lower()
        if any(x in lower for x in exclude):
            continue
        if any(p in lower for p in prefer):
            return i
    return devices[0][0] if devices else 0


def looks_like_bluetooth(name: str) -> bool:
    l = name.lower()
    keys = (
        "airpod",
        "bluetooth",
        "hands-free",
        "handsfree",
        "hfp",
        "headset",
        "wh-",
        "wf-",
        "buds",
        "bose",
        "sony",
        "jabra",
        "beats",
        "powerbeats",
        "galaxy",
        "headphones",
        "earphone",
    )
    return any(k in l for k in keys)


def decode_file(path: Path) -> np.ndarray:
    """Decode any ffmpeg-readable file to float32 stereo at SAMPLE_RATE."""
    if not path.exists():
        raise FileNotFoundError(path)
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(path),
        "-f",
        "f32le",
        "-acodec",
        "pcm_f32le",
        "-ac",
        str(CHANNELS),
        "-ar",
        str(SAMPLE_RATE),
        "-",
    ]
    try:
        proc = subprocess.run(cmd, check=True, capture_output=True)
    except FileNotFoundError as e:
        raise RuntimeError("ffmpeg not found. Install with: brew install ffmpeg") from e
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Could not read file:\n{e.stderr.decode()}") from e

    audio = np.frombuffer(proc.stdout, dtype=np.float32)
    if audio.size == 0:
        raise RuntimeError(f"No audio found in {path}")
    return audio.reshape(-1, CHANNELS).copy()


def _to_stereo(block: np.ndarray) -> np.ndarray:
    if block.ndim == 1:
        block = block.reshape(-1, 1)
    if block.shape[1] == 1:
        return np.repeat(block, 2, axis=1)
    if block.shape[1] > 2:
        return block[:, :2]
    return block


def _match_channels(block: np.ndarray, out_ch: int) -> np.ndarray:
    if block.shape[1] == out_ch:
        return block
    if block.shape[1] == 1:
        return np.repeat(block, out_ch, axis=1)
    adjusted = np.zeros((len(block), out_ch), dtype=np.float32)
    adjusted[:, : min(out_ch, block.shape[1])] = block[:, :out_ch]
    return adjusted


def _resample(block: np.ndarray, src_rate: float, dst_rate: float) -> np.ndarray:
    if block.size == 0 or abs(src_rate - dst_rate) < 1.0:
        return block.astype(np.float32, copy=False)
    n_in = block.shape[0]
    n_out = max(1, int(round(n_in * dst_rate / src_rate)))
    x_old = np.linspace(0.0, 1.0, n_in, endpoint=False)
    x_new = np.linspace(0.0, 1.0, n_out, endpoint=False)
    ch = block.shape[1]
    out = np.empty((n_out, ch), dtype=np.float32)
    for c in range(ch):
        out[:, c] = np.interp(x_new, x_old, block[:, c]).astype(np.float32)
    return out


class Mixer:
    def __init__(self) -> None:
        self.mic_id = 0
        self.out_id = 0
        self.monitor_id: int | None = None
        self.music: np.ndarray | None = None
        self.music_name = ""
        self.music_pos = 0
        self.playing = False
        self.mic_muted = False
        self.mic_gain = 2.5
        self.music_gain = 0.85
        self.master_gain = 1.0
        self.monitor_gain = 1.0
        self.monitor_enabled = False
        self.mic_level = 0.0
        self.mode = "off"  # duplex | split | off
        self.monitor_warning = ""
        self._stream: sd.Stream | None = None
        self._in: sd.InputStream | None = None
        self._out: sd.OutputStream | None = None
        self._monitor: sd.OutputStream | None = None
        self._mic_rate = float(SAMPLE_RATE)
        self._mon_rate = float(SAMPLE_RATE)
        self._mic_buf = np.zeros((0, CHANNELS), dtype=np.float32)
        self._mon_q: collections.deque[np.ndarray] = collections.deque(maxlen=48)
        self._lock = threading.Lock()
        self.on_music_ended = None

    @property
    def running(self) -> bool:
        return self._stream is not None or self._out is not None

    @property
    def duration_sec(self) -> float:
        if self.music is None:
            return 0.0
        return len(self.music) / SAMPLE_RATE

    @property
    def position_sec(self) -> float:
        return self.music_pos / SAMPLE_RATE

    def load_music(self, path: Path) -> None:
        audio = decode_file(path)
        with self._lock:
            self.music = audio
            self.music_name = path.name
            self.music_pos = 0
            self.playing = False

    def clear_music(self) -> None:
        with self._lock:
            self.music = None
            self.music_name = ""
            self.music_pos = 0
            self.playing = False

    def _update_mic_level(self, mic: np.ndarray) -> None:
        if mic.size == 0:
            return
        level = float(np.sqrt(np.mean(np.square(mic))))
        self.mic_level = (0.7 * self.mic_level) + (0.3 * min(1.0, level * 5.0))

    def _music_chunk(self, frames: int, out_ch: int) -> np.ndarray:
        music = np.zeros((frames, out_ch), dtype=np.float32)
        with self._lock:
            if self.playing and self.music is not None:
                end = self.music_pos + frames
                piece = self.music[self.music_pos : end]
                n = len(piece)
                if n > 0:
                    music[:n] = _match_channels(piece, out_ch)[:n]
                self.music_pos = end
                if self.music_pos >= len(self.music):
                    self.playing = False
                    self.music_pos = 0
                    cb = self.on_music_ended
                    if cb:
                        threading.Thread(target=cb, daemon=True).start()
                music *= self.music_gain
        return music

    def _mix(self, mic: np.ndarray, frames: int, out_ch: int) -> np.ndarray:
        mic = _match_channels(mic, out_ch)
        # Meter shows real speech even while muted, so you can confirm mute is gating
        self._update_mic_level(mic)
        muted = self.mic_muted
        if muted:
            mic = np.zeros((frames, out_ch), dtype=np.float32)
        else:
            mic = mic * self.mic_gain
        music = self._music_chunk(frames, out_ch)
        # Music always goes to BlackHole (call). Monitor is a local copy only.
        mix = (mic + music) * self.master_gain
        np.clip(mix, -1.0, 1.0, out=mix)
        if self.monitor_enabled and self._monitor is not None:
            self._mon_q.append((mix * self.monitor_gain).astype(np.float32, copy=True))
        return mix

    # --- Duplex path (proven with MacBook mic → BlackHole) ---

    def _duplex_callback(self, indata, outdata, frames, time_info, status):  # noqa: ANN001
        out_ch = outdata.shape[1]
        if indata is None:
            mic = np.zeros((frames, out_ch), dtype=np.float32)
        else:
            mic = indata.copy()
        outdata[:] = self._mix(mic, frames, out_ch)

    # --- Split path (Bluetooth-friendly) ---

    def _mic_callback(self, indata, frames, time_info, status):  # noqa: ANN001
        mic = _to_stereo(indata.copy())
        mic = _resample(mic, self._mic_rate, SAMPLE_RATE)
        with self._lock:
            self._mic_buf = np.concatenate([self._mic_buf, mic], axis=0)
            max_keep = SAMPLE_RATE
            if len(self._mic_buf) > max_keep:
                self._mic_buf = self._mic_buf[-max_keep:]

    def _take_mic(self, frames: int) -> np.ndarray:
        with self._lock:
            if len(self._mic_buf) >= frames:
                chunk = self._mic_buf[:frames].copy()
                self._mic_buf = self._mic_buf[frames:]
                return chunk
            chunk = np.zeros((frames, CHANNELS), dtype=np.float32)
            n = len(self._mic_buf)
            if n:
                chunk[:n] = self._mic_buf
                self._mic_buf = self._mic_buf[:0]
            return chunk

    def _out_callback(self, outdata, frames, time_info, status):  # noqa: ANN001
        out_ch = outdata.shape[1]
        mic = self._take_mic(frames)
        outdata[:] = self._mix(mic, frames, out_ch)

    def _monitor_callback(self, outdata, frames, time_info, status):  # noqa: ANN001
        out_ch = outdata.shape[1]
        if not self._mon_q:
            outdata.fill(0)
            return
        chunk48 = self._mon_q.popleft()
        chunk = _resample(chunk48, SAMPLE_RATE, self._mon_rate)
        chunk = _match_channels(chunk, out_ch)
        if len(chunk) >= frames:
            outdata[:] = chunk[:frames]
        else:
            outdata[: len(chunk)] = chunk
            outdata[len(chunk) :] = 0

    def _open_split_input(self, mic_id: int, in_ch: int) -> sd.InputStream:
        info = sd.query_devices(mic_id)
        default_rate = float(info.get("default_samplerate") or SAMPLE_RATE)
        candidates: list[int] = []
        for rate in (int(default_rate), SAMPLE_RATE, 44100, 16000, 8000):
            if rate not in candidates:
                candidates.append(rate)
        last_err: Exception | None = None
        for rate in candidates:
            try:
                stream = sd.InputStream(
                    device=mic_id,
                    samplerate=rate,
                    channels=in_ch,
                    dtype="float32",
                    blocksize=BLOCK,
                    callback=self._mic_callback,
                )
                stream.start()
                self._mic_rate = float(rate)
                return stream
            except Exception as e:  # noqa: BLE001
                last_err = e
        raise RuntimeError(
            f"Could not open microphone. Try another mic in the list, or reconnect Bluetooth. ({last_err})"
        )

    def _start_monitor(self, monitor_id: int) -> None:
        self.monitor_warning = ""
        if monitor_id == self.out_id:
            self.monitor_enabled = False
            self.monitor_warning = "Listen device was the same as call output — pick earphones/speakers."
            return
        mon_info = sd.query_devices(monitor_id)
        mon_ch = max(1, min(CHANNELS, int(mon_info["max_output_channels"])))
        default_rate = int(mon_info.get("default_samplerate") or SAMPLE_RATE)
        rates: list[int] = []
        for rate in (SAMPLE_RATE, default_rate, 44100, 16000):
            if rate not in rates:
                rates.append(rate)
        last_err: Exception | None = None
        for rate in rates:
            try:
                stream = sd.OutputStream(
                    device=monitor_id,
                    samplerate=rate,
                    channels=mon_ch,
                    dtype="float32",
                    blocksize=BLOCK,
                    callback=self._monitor_callback,
                )
                stream.start()
                self._monitor = stream
                self._mon_rate = float(rate)
                self.monitor_enabled = True
                return
            except Exception as e:  # noqa: BLE001
                last_err = e
                self._monitor = None
        self.monitor_enabled = False
        self.monitor_warning = (
            f"Could not open listen device ({last_err}). Call audio still works — pick another Listen on device."
        )

    def start(
        self,
        mic_id: int,
        out_id: int,
        monitor_id: int | None = None,
        monitor_enabled: bool = False,
    ) -> None:
        self.stop()
        self.mic_id = mic_id
        self.out_id = out_id
        self.monitor_id = monitor_id
        want_monitor = bool(monitor_enabled and monitor_id is not None)
        self._mon_q.clear()
        self._mic_buf = np.zeros((0, CHANNELS), dtype=np.float32)
        self.mic_level = 0.0
        self.monitor_warning = ""

        in_info = sd.query_devices(mic_id)
        out_info = sd.query_devices(out_id)
        in_ch = max(1, min(CHANNELS, int(in_info["max_input_channels"])))
        out_ch = max(1, min(CHANNELS, int(out_info["max_output_channels"])))
        mic_name = str(in_info.get("name") or "")

        # Slightly higher default gain for Bluetooth mics (often quiet)
        if looks_like_bluetooth(mic_name) and self.mic_gain <= 2.5:
            self.mic_gain = 3.5

        duplex_err: Exception | None = None
        # Afternoon-proven path first (unless clearly a BT headset mic)
        try_duplex = not looks_like_bluetooth(mic_name)
        if try_duplex:
            try:
                self._stream = sd.Stream(
                    device=(mic_id, out_id),
                    samplerate=SAMPLE_RATE,
                    channels=(in_ch, out_ch),
                    dtype="float32",
                    blocksize=BLOCK,
                    callback=self._duplex_callback,
                )
                self._stream.start()
                self.mode = "duplex"
            except Exception as e:  # noqa: BLE001
                duplex_err = e
                self._stream = None

        if self._stream is None:
            try:
                self._in = self._open_split_input(mic_id, in_ch)
                self._out = sd.OutputStream(
                    device=out_id,
                    samplerate=SAMPLE_RATE,
                    channels=out_ch,
                    dtype="float32",
                    blocksize=BLOCK,
                    callback=self._out_callback,
                )
                self._out.start()
                self.mode = "split"
            except Exception as e:
                self.stop()
                detail = f" Duplex also failed: {duplex_err}" if duplex_err else ""
                raise RuntimeError(f"Could not start audio.{detail} ({e})") from e

        # Open listen device whenever chosen. Music always goes to BlackHole regardless.
        if monitor_id is not None:
            self._start_monitor(monitor_id)
            if not want_monitor:
                self.monitor_enabled = False
                self._mon_q.clear()
        else:
            self.monitor_enabled = False

    def stop(self) -> None:
        for attr in ("_monitor", "_stream", "_out", "_in"):
            stream = getattr(self, attr)
            if stream is not None:
                try:
                    stream.stop()
                    stream.close()
                except Exception:
                    pass
                setattr(self, attr, None)
        self._mon_q.clear()
        self._mic_buf = np.zeros((0, CHANNELS), dtype=np.float32)
        self.playing = False
        self.monitor_enabled = False
        self.mic_level = 0.0
        self.mode = "off"

    def set_monitor_enabled(self, enabled: bool) -> None:
        """Toggle local listen without tearing down the BlackHole mix."""
        enabled = bool(enabled)
        if not self.running:
            self.monitor_enabled = enabled
            return
        if enabled:
            if self._monitor is None and self.monitor_id is not None:
                self._start_monitor(self.monitor_id)
            else:
                self.monitor_enabled = True
        else:
            self.monitor_enabled = False
            self._mon_q.clear()

    def play(self) -> None:
        if self.music is None:
            raise RuntimeError("Load an audio file first")
        self.playing = True

    def pause(self) -> None:
        self.playing = False

    def toggle_play(self) -> None:
        if self.playing:
            self.pause()
        else:
            self.play()

    def restart(self) -> None:
        with self._lock:
            self.music_pos = 0
        self.playing = True

    def set_mic_muted(self, muted: bool) -> None:
        self.mic_muted = muted
