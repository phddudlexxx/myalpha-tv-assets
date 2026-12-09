#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"

export TK_SILENCE_DEPRECATION=1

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

# Default: browser UI + native audio (reliable on modern macOS).
# ./run.sh --tk   → old Tk window (often blank on macOS)
# ./run.sh --cli  → terminal controls
case "${1:-}" in
  --tk)
    shift
    python mac_gui.py "$@"
    ;;
  --cli)
    shift
    python mac_mixer_cli.py "$@"
    ;;
  *)
    python mac_server.py "$@"
    ;;
esac
