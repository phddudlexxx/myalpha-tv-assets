#!/usr/bin/env python3
"""
CallPatch native Mac mixer — sends mic + music into BlackHole for WhatsApp.

This bypasses the browser. WhatsApp Desktop/Web must use:
  System Settings → Sound → Input → BlackHole 2ch

Recommended output device in this tool:
  a Multi-Output Device (Headphones + BlackHole) so you can hear it too
  OR BlackHole 2ch alone (you won't hear the mix unless WhatsApp/speakers elsewhere)

Usage:
  python3 mac_mixer.py
  python3 mac_mixer.py --file ~/Desktop/message.mp4
"""

from __future__ import annotations

import argparse
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np

try:
    import sounddevice as sd
except ImportError:
    print("Missing dependency. On your Mac run:")
    print("  cd call-patch/native")
    print("  python3 -m venv .venv && source .venv/bin/activate")
    print("  pip install -r requirements.txt")
    print("If sounddevice fails: brew install portaudio && pip install sounddevice")
    sys.exit(1)


SAMPLE_RATE = 48000
CHANNELS = 2
BLOCK = 1024


def list_devices() -> None:
    print("\nAudio devices (sounddevice):\n")
    print(sd.query_devices())
    print()


def pick_device(kind: str, prefer: list[str]) -> int:
    devices = sd.query_devices()
    print(f"\nSelect {kind} device:")
    candidates: list[tuple[int, str]] = []
    for i, d in enumerate(devices):
        if kind == "input" and d["max_input_channels"] < 1:
            continue
        if kind == "output" and d["max_output_channels"] < 1:
            continue
        name = d["name"]
        mark = ""
        lower = name.lower()
        if any(p in lower for p in prefer):
            mark = "  <-- recommended"
        print(f"  [{i}] {name}{mark}")
        candidates.append((i, name))

    if not candidates:
        raise SystemExit(f"No {kind} devices found.")

    # Auto-pick first recommended
    for i, name in candidates:
        lower = name.lower()
        if any(p in lower for p in prefer):
            # Prefer non-blackhole for input
            if kind == "input" and "blackhole" in lower:
                continue
            print(f"Auto-selected {kind}: [{i}] {name}")
            return i

    raw = input(f"{kind} device number: ").strip()
    return int(raw)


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
    except FileNotFoundError:
        raise SystemExit("ffmpeg not found. Install with: brew install ffmpeg")
    except subprocess.CalledProcessError as e:
        raise SystemExit(f"ffmpeg failed to read {path}:\n{e.stderr.decode()}")

    audio = np.frombuffer(proc.stdout, dtype=np.float32)
    if audio.size == 0:
        raise SystemExit(f"No audio decoded from {path}")
    return audio.reshape(-1, CHANNELS).copy()


class Mixer:
    def __init__(self, mic_id: int, out_id: int, music: np.ndarray | None):
        self.mic_id = mic_id
        self.out_id = out_id
        self.music = music
        self.music_pos = 0
        self.playing = False
        self.mic_muted = False
        self.mic_gain = 2.5
        self.music_gain = 0.85
        self.master_gain = 1.0
        self._q: queue.Queue[np.ndarray] = queue.Queue(maxsize=8)
        self._stop = threading.Event()

    def _callback(self, indata, outdata, frames, time_info, status):  # noqa: ANN001
        if status:
            # xruns etc. — keep going
            pass

        mic = indata.copy() if indata is not None else np.zeros((frames, CHANNELS), np.float32)
        if mic.shape[1] == 1:
            mic = np.repeat(mic, CHANNELS, axis=1)
        elif mic.shape[1] > CHANNELS:
            mic = mic[:, :CHANNELS]

        if self.mic_muted:
            mic *= 0.0
        else:
            mic *= self.mic_gain

        music = np.zeros((frames, CHANNELS), np.float32)
        if self.playing and self.music is not None:
            end = self.music_pos + frames
            chunk = self.music[self.music_pos : end]
            n = len(chunk)
            if n > 0:
                music[:n] = chunk
            self.music_pos = end
            if self.music_pos >= len(self.music):
                self.playing = False
                self.music_pos = 0
                print("\n[music ended]")
            music *= self.music_gain

        mix = (mic + music) * self.master_gain
        np.clip(mix, -1.0, 1.0, out=mix)
        outdata[:] = mix

    def run(self) -> None:
        print("\nControls (press Enter after the key):")
        print("  p  play / pause music")
        print("  m  mute / unmute mic")
        print("  r  restart music from beginning")
        print("  +  / -  music louder / quieter")
        print("  q  quit")
        print("\nLeave this running during the WhatsApp call.")
        print("Sound → Input must be BlackHole. Prefer headphones.\n")

        with sd.Stream(
            device=(self.mic_id, self.out_id),
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="float32",
            blocksize=BLOCK,
            callback=self._callback,
        ):
            if self.music is not None:
                self.playing = True
                print("[playing music into the mix]")
            while not self._stop.is_set():
                try:
                    cmd = input("> ").strip().lower()
                except EOFError:
                    break
                if cmd == "q":
                    break
                if cmd == "p":
                    if self.music is None:
                        print("No music file loaded.")
                        continue
                    self.playing = not self.playing
                    print("[playing]" if self.playing else "[paused]")
                elif cmd == "m":
                    self.mic_muted = not self.mic_muted
                    print("[mic MUTED — music still on]" if self.mic_muted else "[mic OPEN]")
                elif cmd == "r":
                    self.music_pos = 0
                    self.playing = True
                    print("[restarted music]")
                elif cmd == "+":
                    self.music_gain = min(2.0, self.music_gain + 0.1)
                    print(f"[music gain {self.music_gain:.1f}]")
                elif cmd == "-":
                    self.music_gain = max(0.0, self.music_gain - 0.1)
                    print(f"[music gain {self.music_gain:.1f}]")
                else:
                    print("Unknown. Use p / m / r / + / - / q")


def main() -> None:
    parser = argparse.ArgumentParser(description="Native CallPatch mixer for Mac + WhatsApp")
    parser.add_argument("--file", "-f", type=Path, help="Audio/video file to play into the call")
    parser.add_argument("--list", action="store_true", help="List devices and exit")
    args = parser.parse_args()

    if args.list:
        list_devices()
        return

    list_devices()

    mic = pick_device(
        "input",
        prefer=["macbook", "built-in", "microphone", "usb", "headset", "airpods"],
    )
    # Prefer multi-output so user can hear; else BlackHole
    out = pick_device(
        "output",
        prefer=["multi-output", "multi output", "blackhole"],
    )

    music = None
    if args.file:
        print(f"Decoding {args.file} …")
        music = decode_file(args.file)
        print(f"Loaded {len(music) / SAMPLE_RATE:.1f}s of audio")
    else:
        path = input("Path to music/message file (or Enter for mic-only): ").strip()
        if path:
            music = decode_file(Path(path).expanduser())
            print(f"Loaded {len(music) / SAMPLE_RATE:.1f}s of audio")

    print("\nBefore you start a WhatsApp call:")
    print("  1. System Settings → Sound → Input → BlackHole 2ch")
    print("  2. If output is BlackHole only, use headphones via Multi-Output or you may get feedback")
    print("  3. Quit and reopen WhatsApp (Desktop) OR in WhatsApp Web pick mic = BlackHole")
    input("Press Enter to start the mixer… ")

    Mixer(mic, out, music).run()
    print("Stopped.")


if __name__ == "__main__":
    main()
