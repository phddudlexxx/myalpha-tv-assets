#!/usr/bin/env python3
"""
CallPatch native Mac mixer — mic + music into BlackHole for WhatsApp.

Core audio engine used by the GUI (mac_gui.py) and optional CLI.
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
        self._stream: sd.Stream | None = None
        self._monitor: sd.OutputStream | None = None
        self._mon_q: collections.deque[np.ndarray] = collections.deque(maxlen=24)
        self._lock = threading.Lock()
        self.on_music_ended = None  # optional callback

    @property
    def running(self) -> bool:
        return self._stream is not None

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

    def _callback(self, indata, outdata, frames, time_info, status):  # noqa: ANN001
        out_ch = outdata.shape[1]

        if indata is None:
            mic = np.zeros((frames, out_ch), np.float32)
        else:
            mic = indata.copy()
            if mic.shape[1] == 1 and out_ch > 1:
                mic = np.repeat(mic, out_ch, axis=1)
            elif mic.shape[1] > out_ch:
                mic = mic[:, :out_ch]
            elif mic.shape[1] < out_ch:
                pad = np.zeros((frames, out_ch - mic.shape[1]), np.float32)
                mic = np.concatenate([mic, pad], axis=1)

        if self.mic_muted:
            mic *= 0.0
        else:
            mic *= self.mic_gain

        music = np.zeros((frames, out_ch), np.float32)
        with self._lock:
            if self.playing and self.music is not None:
                end = self.music_pos + frames
                chunk = self.music[self.music_pos : end]
                n = len(chunk)
                if n > 0:
                    if chunk.shape[1] == out_ch:
                        music[:n] = chunk
                    elif chunk.shape[1] == 1:
                        music[:n] = np.repeat(chunk, out_ch, axis=1)
                    else:
                        music[:n, : min(out_ch, chunk.shape[1])] = chunk[:, :out_ch]
                self.music_pos = end
                if self.music_pos >= len(self.music):
                    self.playing = False
                    self.music_pos = 0
                    cb = self.on_music_ended
                    if cb:
                        threading.Thread(target=cb, daemon=True).start()
                music *= self.music_gain

        mix = (mic + music) * self.master_gain
        np.clip(mix, -1.0, 1.0, out=mix)
        outdata[:] = mix
        if self.monitor_enabled and self._monitor is not None:
            # Same mix listeners get — host hears it on headphones.
            self._mon_q.append((mix * self.monitor_gain).astype(np.float32, copy=True))

    def _monitor_callback(self, outdata, frames, time_info, status):  # noqa: ANN001
        out_ch = outdata.shape[1]
        if self._mon_q:
            chunk = self._mon_q.popleft()
            n = min(frames, len(chunk))
            if chunk.shape[1] == out_ch:
                outdata[:n] = chunk[:n]
            elif chunk.shape[1] == 1:
                outdata[:n] = np.repeat(chunk[:n], out_ch, axis=1)
            else:
                outdata[:n, : min(out_ch, chunk.shape[1])] = chunk[:n, :out_ch]
            if n < frames:
                outdata[n:] = 0
        else:
            outdata.fill(0)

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

        # MacBook mic is often mono (1 in); BlackHole is stereo (2 out).
        # Request matching channel counts or PortAudio returns -9998.
        in_info = sd.query_devices(mic_id)
        out_info = sd.query_devices(out_id)
        in_ch = max(1, min(CHANNELS, int(in_info["max_input_channels"])))
        out_ch = max(1, min(CHANNELS, int(out_info["max_output_channels"])))

        self._stream = sd.Stream(
            device=(self.mic_id, self.out_id),
            samplerate=SAMPLE_RATE,
            channels=(in_ch, out_ch),
            dtype="float32",
            blocksize=BLOCK,
            callback=self._callback,
        )
        self._stream.start()

        if self.monitor_enabled and monitor_id is not None:
            if monitor_id == out_id:
                # Already hearing via Multi-Output / same device — no second stream.
                self.monitor_enabled = False
                return
            mon_info = sd.query_devices(monitor_id)
            mon_ch = max(1, min(CHANNELS, int(mon_info["max_output_channels"])))
            self._monitor = sd.OutputStream(
                device=monitor_id,
                samplerate=SAMPLE_RATE,
                channels=mon_ch,
                dtype="float32",
                blocksize=BLOCK,
                callback=self._monitor_callback,
            )
            self._monitor.start()

    def stop(self) -> None:
        if self._monitor is not None:
            try:
                self._monitor.stop()
                self._monitor.close()
            except Exception:
                pass
            self._monitor = None
        self._mon_q.clear()
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None
        self.playing = False
        self.monitor_enabled = False

    def set_monitor_enabled(self, enabled: bool) -> None:
        """Toggle host headphone monitor while session is running."""
        enabled = bool(enabled)
        if not self.running:
            self.monitor_enabled = enabled
            return
        if enabled == self.monitor_enabled and (not enabled or self._monitor is not None):
            return
        # Restart with same devices so monitor stream is created/torn down cleanly.
        mic_id, out_id, mon_id = self.mic_id, self.out_id, self.monitor_id
        was_playing = self.playing
        pos = self.music_pos
        self.start(mic_id, out_id, monitor_id=mon_id, monitor_enabled=enabled)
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
