#!/usr/bin/env python3
"""
CallPatch native Mac mixer — mic + music into BlackHole for WhatsApp.

Uses separate input/output streams so Bluetooth headsets (often 16 kHz)
keep working while BlackHole stays at 48 kHz.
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


def input_devices() -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] >= 1:
            out.append((i, d["name"]))
    return out


def output_devices() -> list[tuple[int, str]]:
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
        "galaxy",
        "earmuffs",
        "headphones",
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
        self.mic_gain = 3.0
        self.music_gain = 0.85
        self.master_gain = 1.0
        self.monitor_gain = 1.0
        self.monitor_enabled = False
        self.mic_level = 0.0
        self._in: sd.InputStream | None = None
        self._out: sd.OutputStream | None = None
        self._monitor: sd.OutputStream | None = None
        self._mic_rate = float(SAMPLE_RATE)
        self._mon_rate = float(SAMPLE_RATE)
        self._mic_buf = np.zeros((0, CHANNELS), dtype=np.float32)
        self._mon_q: collections.deque[np.ndarray] = collections.deque(maxlen=48)
        self._lock = threading.Lock()
        self.on_music_ended = None  # optional callback

    @property
    def running(self) -> bool:
        return self._out is not None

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

    def _mic_callback(self, indata, frames, time_info, status):  # noqa: ANN001
        mic = _to_stereo(indata.copy())
        mic = _resample(mic, self._mic_rate, SAMPLE_RATE)
        if self.mic_muted:
            mic *= 0.0
        else:
            mic *= self.mic_gain
        level = float(np.sqrt(np.mean(np.square(mic)))) if mic.size else 0.0
        self.mic_level = (0.75 * self.mic_level) + (0.25 * min(1.0, level * 5.0))
        with self._lock:
            self._mic_buf = np.concatenate([self._mic_buf, mic], axis=0)
            # Avoid unbounded growth if output is stalled
            max_keep = SAMPLE_RATE  # ~1s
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

    def _music_chunk(self, frames: int, out_ch: int) -> np.ndarray:
        music = np.zeros((frames, out_ch), dtype=np.float32)
        with self._lock:
            if self.playing and self.music is not None:
                end = self.music_pos + frames
                piece = self.music[self.music_pos : end]
                n = len(piece)
                if n > 0:
                    if piece.shape[1] == out_ch:
                        music[:n] = piece
                    elif piece.shape[1] == 1:
                        music[:n] = np.repeat(piece, out_ch, axis=1)
                    else:
                        music[:n, : min(out_ch, piece.shape[1])] = piece[:, :out_ch]
                self.music_pos = end
                if self.music_pos >= len(self.music):
                    self.playing = False
                    self.music_pos = 0
                    cb = self.on_music_ended
                    if cb:
                        threading.Thread(target=cb, daemon=True).start()
                music *= self.music_gain
        return music

    def _out_callback(self, outdata, frames, time_info, status):  # noqa: ANN001
        out_ch = outdata.shape[1]
        mic = self._take_mic(frames)
        if mic.shape[1] != out_ch:
            if mic.shape[1] == 1:
                mic = np.repeat(mic, out_ch, axis=1)
            else:
                adjusted = np.zeros((frames, out_ch), dtype=np.float32)
                adjusted[:, : min(out_ch, mic.shape[1])] = mic[:, :out_ch]
                mic = adjusted
        music = self._music_chunk(frames, out_ch)
        mix = (mic + music) * self.master_gain
        np.clip(mix, -1.0, 1.0, out=mix)
        outdata[:] = mix
        if self.monitor_enabled and self._monitor is not None:
            self._mon_q.append((mix * self.monitor_gain).astype(np.float32, copy=True))

    def _monitor_callback(self, outdata, frames, time_info, status):  # noqa: ANN001
        out_ch = outdata.shape[1]
        if self._mon_q:
            chunk48 = self._mon_q.popleft()
            chunk = _resample(chunk48, SAMPLE_RATE, self._mon_rate)
            if chunk.shape[1] != out_ch:
                if chunk.shape[1] == 1:
                    chunk = np.repeat(chunk, out_ch, axis=1)
                else:
                    adjusted = np.zeros((len(chunk), out_ch), dtype=np.float32)
                    adjusted[:, : min(out_ch, chunk.shape[1])] = chunk[:, :out_ch]
                    chunk = adjusted
            # Fit to requested frames
            if len(chunk) >= frames:
                outdata[:] = chunk[:frames]
            else:
                outdata[: len(chunk)] = chunk
                outdata[len(chunk) :] = 0
        else:
            outdata.fill(0)

    def _open_input(self, mic_id: int, in_ch: int) -> sd.InputStream:
        info = sd.query_devices(mic_id)
        candidates = []
        default_rate = float(info.get("default_samplerate") or SAMPLE_RATE)
        for rate in (SAMPLE_RATE, default_rate, 44100, 16000, 8000):
            rate = int(rate)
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
            except Exception as e:  # noqa: BLE001 — try next rate
                last_err = e
        raise RuntimeError(
            f"Could not open microphone (tried rates {candidates}). "
            f"Select your Bluetooth headset under Your microphone, then Start session again. "
            f"Detail: {last_err}"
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
        self.monitor_enabled = bool(monitor_enabled and monitor_id is not None)
        self._mon_q.clear()
        self._mic_buf = np.zeros((0, CHANNELS), dtype=np.float32)
        self.mic_level = 0.0

        in_info = sd.query_devices(mic_id)
        out_info = sd.query_devices(out_id)
        in_ch = max(1, min(CHANNELS, int(in_info["max_input_channels"])))
        out_ch = max(1, min(CHANNELS, int(out_info["max_output_channels"])))

        # Bluetooth mics are often quiet — bump gain a bit
        mic_name = str(in_info.get("name") or "")
        if looks_like_bluetooth(mic_name) and self.mic_gain < 3.5:
            self.mic_gain = 4.0

        self._in = self._open_input(mic_id, in_ch)
        self._out = sd.OutputStream(
            device=out_id,
            samplerate=SAMPLE_RATE,
            channels=out_ch,
            dtype="float32",
            blocksize=BLOCK,
            callback=self._out_callback,
        )
        self._out.start()

        if self.monitor_enabled and monitor_id is not None:
            if monitor_id == out_id:
                self.monitor_enabled = False
                return
            mon_info = sd.query_devices(monitor_id)
            mon_ch = max(1, min(CHANNELS, int(mon_info["max_output_channels"])))
            mon_rate = int(mon_info.get("default_samplerate") or SAMPLE_RATE)
            # Prefer 48k when possible; fall back to device default (BT often 16k/44.1k)
            for rate in (SAMPLE_RATE, mon_rate, 44100, 16000):
                try:
                    self._monitor = sd.OutputStream(
                        device=monitor_id,
                        samplerate=rate,
                        channels=mon_ch,
                        dtype="float32",
                        blocksize=BLOCK,
                        callback=self._monitor_callback,
                    )
                    self._monitor.start()
                    self._mon_rate = float(rate)
                    break
                except Exception:
                    self._monitor = None
            if self._monitor is None:
                self.monitor_enabled = False

    def stop(self) -> None:
        for attr in ("_monitor", "_out", "_in"):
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

    def set_monitor_enabled(self, enabled: bool) -> None:
        """Toggle host headphone monitor while session is running."""
        enabled = bool(enabled)
        if not self.running:
            self.monitor_enabled = enabled
            return
        if enabled == self.monitor_enabled and (not enabled or self._monitor is not None):
            return
        mic_id, out_id, mon_id = self.mic_id, self.out_id, self.monitor_id
        was_playing = self.playing
        pos = self.music_pos
        gain = self.mic_gain
        self.start(mic_id, out_id, monitor_id=mon_id, monitor_enabled=enabled)
        self.mic_gain = gain
        with self._lock:
            self.music_pos = pos
        self.playing = was_playing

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
