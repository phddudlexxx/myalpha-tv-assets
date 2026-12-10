#!/usr/bin/env python3
"""
CallPatch native Mac mixer — mic + music into BlackHole for WhatsApp.

Primary path (afternoon proven): duplex Stream at 48 kHz (MacBook mic → BlackHole).
Fallback: separate input/output streams with resampling (Bluetooth headsets).
Optional monitor stream: same mix on earphones/speakers so you hear what they hear.
"""

from __future__ import annotations

import collections
import math
import shutil
import subprocess
import threading
import time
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


def find_blackhole_output() -> tuple[int, str] | None:
    for i, name in output_devices():
        if "blackhole" in name.lower():
            return i, name
    return None


def find_blackhole_input() -> tuple[int, str] | None:
    for i, name in input_devices():
        if "blackhole" in name.lower():
            return i, name
    return None


def blackhole_input_name() -> str | None:
    for _, name in input_devices():
        if "blackhole" in name.lower():
            return name
    return None


def set_system_default_input_blackhole(*, open_ui: bool = False) -> str:
    """Point macOS default input at BlackHole so Chrome/WhatsApp Web use it.

    WhatsApp Web has no in-call mic picker — it uses Chrome’s mic, which follows
    the Mac default input (or Chrome site mic setting).
    """
    bh = blackhole_input_name()
    if not bh:
        return "BlackHole input not found"

    switch = shutil.which("SwitchAudioSource")
    if switch:
        try:
            subprocess.run(
                [switch, "-t", "input", "-s", bh],
                check=True,
                capture_output=True,
                text=True,
            )
            return f"System input locked to {bh}"
        except subprocess.CalledProcessError as e:
            return f"SwitchAudioSource failed: {e.stderr or e}"

    if open_ui:
        subprocess.run(
            ["open", "x-apple.systempreferences:com.apple.Sound-Settings.extension"],
            check=False,
            capture_output=True,
        )
    return (
        f"Set Mac Sound → Input → {bh} (WhatsApp Web has no mic menu). "
        "Install helper: brew install switchaudio-osx — then CallPatch can lock it automatically."
    )


def open_chrome_microphone_settings() -> str:
    """Open Chrome mic pages — WhatsApp keeps its OWN mic, separate from the global default."""
    # Site-specific settings override chrome://settings/content/microphone
    urls = (
        "chrome://settings/content/siteDetails?site=https%3A%2F%2Fweb.whatsapp.com",
        "chrome://settings/content/microphone",
        "https://web.whatsapp.com",
    )
    for app in ("Google Chrome", "Chrome"):
        opened = False
        for url in urls[:2]:
            try:
                subprocess.run(["open", "-a", app, url], check=True, capture_output=True)
                opened = True
            except subprocess.CalledProcessError:
                continue
        if opened:
            return (
                "Opened WhatsApp’s Chrome site settings + global mic page. "
                "On the WhatsApp site page: Microphone → BlackHole 2ch (or Reset permissions). "
                "Global default alone is not enough — WhatsApp remembers MacBook/Powerbeats."
            )
    subprocess.run(["open", "https://web.whatsapp.com"], check=False, capture_output=True)
    return (
        "On web.whatsapp.com click the tune/lock icon → Microphone → choose BlackHole 2ch "
        "(arrow beside Microphone). Then reload and rejoin the call."
    )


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
        self.mic_level = 0.0  # raw mic (before mute gate)
        self.mic_sent_level = 0.0  # what actually goes into the BlackHole mix
        self.out_level = 0.0  # full mix written to BlackHole
        self.mode = "off"  # duplex | split | off
        self.monitor_warning = ""
        self.out_device_name = ""
        self.route_hint = ""
        self._tone_left = 0  # frames of test tone remaining
        self._tone_phase = 0.0
        self._stream: sd.Stream | None = None
        self._in: sd.InputStream | None = None
        self._out: sd.OutputStream | None = None
        self._monitor: sd.OutputStream | None = None
        self._mic_rate = float(SAMPLE_RATE)
        self._out_rate = float(SAMPLE_RATE)
        self._mon_rate = float(SAMPLE_RATE)
        self._mic_buf = np.zeros((0, CHANNELS), dtype=np.float32)
        self._mon_q: collections.deque[np.ndarray] = collections.deque(maxlen=48)
        self._lock = threading.Lock()
        self.on_music_ended = None
        self.last_verify: dict = {}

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

    def _smooth_level(self, attr: str, block: np.ndarray, scale: float) -> None:
        if block.size == 0:
            setattr(self, attr, 0.7 * float(getattr(self, attr)))
            return
        level = float(np.sqrt(np.mean(np.square(block))))
        cur = float(getattr(self, attr))
        setattr(self, attr, (0.65 * cur) + (0.35 * min(1.0, level * scale)))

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

    def _tone_chunk(self, frames: int, out_ch: int) -> np.ndarray:
        """Loud 880 Hz beep used to verify BlackHole is receiving CallPatch audio."""
        with self._lock:
            left = self._tone_left
            phase = self._tone_phase
            if left <= 0:
                return np.zeros((frames, out_ch), dtype=np.float32)
            n = min(frames, left)
            t = (np.arange(n, dtype=np.float32) + phase) / SAMPLE_RATE
            wave = (0.55 * np.sin(2.0 * math.pi * 880.0 * t)).astype(np.float32)
            chunk = np.repeat(wave.reshape(-1, 1), out_ch, axis=1)
            if n < frames:
                pad = np.zeros((frames - n, out_ch), dtype=np.float32)
                chunk = np.concatenate([chunk, pad], axis=0)
            self._tone_left = left - n
            self._tone_phase = phase + n
            return chunk

    def _mix(self, mic: np.ndarray, frames: int, out_ch: int) -> np.ndarray:
        mic = _match_channels(mic, out_ch)
        # Raw mic meter (moves when you talk even if muted)
        self._smooth_level("mic_level", mic, 5.0)
        muted = self.mic_muted
        if muted:
            sent = np.zeros((frames, out_ch), dtype=np.float32)
        else:
            sent = mic * self.mic_gain
        # Sent-mic meter drops to 0 when muted — proves CallPatch gate is working
        self._smooth_level("mic_sent_level", sent, 5.0)
        music = self._music_chunk(frames, out_ch)
        tone = self._tone_chunk(frames, out_ch)
        # Music/tone always go to BlackHole (call). Monitor is a local copy only.
        mix = (sent + music + tone) * self.master_gain
        np.clip(mix, -1.0, 1.0, out=mix)
        self._smooth_level("out_level", mix, 4.0)
        if self.monitor_enabled and self._monitor is not None:
            self._mon_q.append((mix * self.monitor_gain).astype(np.float32, copy=True))
        return mix

    def play_test_tone(self, seconds: float = 3.0) -> None:
        if not self.running:
            raise RuntimeError("Start session first (call output must be BlackHole).")
        with self._lock:
            self._tone_left = int(max(0.5, seconds) * SAMPLE_RATE)
            self._tone_phase = 0.0

    def verify_blackhole(self, seconds: float = 1.5) -> dict:
        """Write a beep into BlackHole and read it back — proves the cable works."""
        if not self.running:
            raise RuntimeError("Start session first.")
        bh_in = find_blackhole_input()
        if bh_in is None:
            result = {
                "ok": False,
                "level": 0.0,
                "message": "No BlackHole input device found. Reinstall BlackHole 2ch.",
            }
            self.last_verify = result
            return result

        in_id, in_name = bh_in
        info = sd.query_devices(in_id)
        in_ch = max(1, min(CHANNELS, int(info["max_input_channels"])))
        rate = int(info.get("default_samplerate") or SAMPLE_RATE)
        self.play_test_tone(max(2.0, seconds + 0.5))
        time.sleep(0.15)
        try:
            recorded = sd.rec(
                int(seconds * rate),
                samplerate=rate,
                channels=in_ch,
                dtype="float32",
                device=in_id,
                blocking=True,
            )
        except Exception as e:  # noqa: BLE001
            result = {
                "ok": False,
                "level": 0.0,
                "message": f"Could not read BlackHole input ({in_name}): {e}",
            }
            self.last_verify = result
            return result

        level = float(np.sqrt(np.mean(np.square(recorded)))) if recorded.size else 0.0
        ok = level >= 0.01
        result = {
            "ok": ok,
            "level": round(level, 4),
            "device": in_name,
            "message": (
                f"PASS — heard CallPatch on {in_name} (level {level:.3f}). "
                "If WhatsApp still hears your real voice, the call is not using this BlackHole stream "
                "(try a brand-new call, or Loopback as an alternative)."
                if ok
                else (
                    f"FAIL — wrote a beep but {in_name} stayed quiet (level {level:.3f}). "
                    "BlackHole is the problem: open Audio MIDI Setup, set BlackHole 2ch to 48000 Hz, "
                    "or reinstall BlackHole. Alternatives: Rogue Amoeba Loopback, or a Multi-Output Device."
                )
            ),
        }
        self.last_verify = result
        return result

    # --- Duplex path (proven with MacBook mic → BlackHole) ---

    def _duplex_callback(self, indata, outdata, frames, time_info, status):  # noqa: ANN001
        out_ch = outdata.shape[1]
        if indata is None:
            mic = np.zeros((frames, out_ch), dtype=np.float32)
        else:
            mic = indata.copy()
        # Duplex runs at stream rate; keep mix at that rate (no resample)
        outdata[:] = self._mix(mic, frames, out_ch)

    # --- Split path (Bluetooth-friendly / rate-matched BlackHole) ---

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
        # Mix at 48k using enough source frames, then resample to BlackHole's rate
        src_frames = frames
        if abs(self._out_rate - SAMPLE_RATE) >= 1.0:
            src_frames = max(1, int(round(frames * SAMPLE_RATE / self._out_rate)))
        mic = self._take_mic(src_frames)
        mix48 = self._mix(mic, src_frames, out_ch)
        mix = _resample(mix48, SAMPLE_RATE, self._out_rate)
        mix = _match_channels(mix, out_ch)
        if len(mix) >= frames:
            outdata[:] = mix[:frames]
        else:
            outdata[: len(mix)] = mix
            outdata[len(mix) :] = 0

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
        self.mic_sent_level = 0.0
        self.out_level = 0.0
        self.monitor_warning = ""
        self.route_hint = ""
        with self._lock:
            self._tone_left = 0

        # Always send the call mix to BlackHole — correct wrong picker silently when possible
        out_info = sd.query_devices(out_id)
        out_name = str(out_info.get("name") or "")
        if "blackhole" not in out_name.lower():
            bh = find_blackhole_output()
            if bh is None:
                raise RuntimeError(
                    "BlackHole 2ch is required as Call output. Install BlackHole, then Refresh devices."
                )
            out_id, out_name = bh
            self.out_id = out_id
            out_info = sd.query_devices(out_id)
        self.out_device_name = out_name

        in_info = sd.query_devices(mic_id)
        in_ch = max(1, min(CHANNELS, int(in_info["max_input_channels"])))
        out_ch = max(1, min(CHANNELS, int(out_info["max_output_channels"])))
        mic_name = str(in_info.get("name") or "")

        # Slightly higher default gain for Bluetooth mics (often quiet)
        if looks_like_bluetooth(mic_name) and self.mic_gain <= 2.5:
            self.mic_gain = 3.5

        self.route_hint = (
            f"Call mix → {out_name}. Use MacBook mic (not Powerbeats). "
            "Unmute in CallPatch. Chrome/WhatsApp mic must stay BlackHole."
        )
        self._out_rate = float(SAMPLE_RATE)

        # Proven path: duplex MacBook → BlackHole @ 48 kHz (worked when the call succeeded)
        duplex_err: Exception | None = None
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
            # Fallback for Bluetooth mics / duplex failure
            bh_rate = int(out_info.get("default_samplerate") or SAMPLE_RATE)
            out_rates: list[int] = []
            for rate in (SAMPLE_RATE, bh_rate, 44100):
                if rate not in out_rates:
                    out_rates.append(rate)
            last_err: Exception | None = None
            opened = False
            for rate in out_rates:
                try:
                    self._in = self._open_split_input(mic_id, in_ch)
                    self._out = sd.OutputStream(
                        device=out_id,
                        samplerate=rate,
                        channels=out_ch,
                        dtype="float32",
                        blocksize=BLOCK,
                        callback=self._out_callback,
                    )
                    self._out.start()
                    self._out_rate = float(rate)
                    self.mode = "split"
                    opened = True
                    break
                except Exception as e:  # noqa: BLE001
                    last_err = e
                    for attr in ("_out", "_in"):
                        stream = getattr(self, attr)
                        if stream is not None:
                            try:
                                stream.stop()
                                stream.close()
                            except Exception:
                                pass
                            setattr(self, attr, None)
            if not opened:
                self.stop()
                detail = f" Duplex also failed: {duplex_err}" if duplex_err else ""
                raise RuntimeError(f"Could not start audio into BlackHole.{detail} ({last_err})")

        # Listen is optional — enable with the button after session is live
        if want_monitor and monitor_id is not None:
            self._start_monitor(monitor_id)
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
        self.mic_sent_level = 0.0
        self.out_level = 0.0
        with self._lock:
            self._tone_left = 0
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
