#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null; then
  echo "python3 is required"
  exit 1
fi

if ! command -v ffmpeg >/dev/null; then
  echo "ffmpeg is required. Install with: brew install ffmpeg"
  exit 1
fi

if [ ! -d .venv ]; then
  python3 -m venv .venv
  # shellcheck disable=SC1091
  source .venv/bin/activate
  pip install --upgrade pip
  pip install -r requirements.txt || {
    echo "Installing portaudio then retrying sounddevice…"
    brew install portaudio
    pip install -r requirements.txt
  }
else
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

# Default: open the desktop UI. Pass --cli for the old terminal controls.
if [ "${1:-}" = "--cli" ]; then
  shift
  python mac_mixer_cli.py "$@"
else
  python mac_gui.py "$@"
fi
