#!/usr/bin/env python3
"""Optional terminal controls for CallPatch native mixer."""

from __future__ import annotations

import argparse
from pathlib import Path

from mac_mixer import Mixer, input_devices, output_devices, prefer_index


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", "-f", type=Path)
    args = parser.parse_args()

    inputs = input_devices()
    outputs = output_devices()
    print("Inputs:")
    for i, n in inputs:
        print(f"  [{i}] {n}")
    print("Outputs:")
    for i, n in outputs:
        print(f"  [{i}] {n}")

    mic = prefer_index(inputs, ["macbook", "microphone"], exclude=["blackhole"])
    out = prefer_index(outputs, ["multi-output", "blackhole"])
    print(f"Using mic={mic}, out={out}")

    mixer = Mixer()
    if args.file:
        mixer.load_music(args.file)
        mixer.play()
    mixer.start(mic, out)
    print("Controls: p play/pause, m mute, r restart, q quit (then Enter)")
    try:
        while True:
            cmd = input("> ").strip().lower()
            if cmd == "q":
                break
            if cmd == "p":
                mixer.toggle_play()
            elif cmd == "m":
                mixer.set_mic_muted(not mixer.mic_muted)
                print("muted" if mixer.mic_muted else "open")
            elif cmd == "r":
                mixer.restart()
    finally:
        mixer.stop()


if __name__ == "__main__":
    main()
