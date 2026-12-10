#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"

export TK_SILENCE_DEPRECATION=1
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"

# Prefer native Homebrew Python (arm64 on Apple Silicon) over Rosetta /x86_64 python3
resolve_python() {
  local candidates=(
    "/opt/homebrew/bin/python3"
    "/usr/local/bin/python3"
    "$(command -v python3 || true)"
  )
  local p arch host
  host="$(uname -m)"
  for p in "${candidates[@]}"; do
    [[ -n "$p" && -x "$p" ]] || continue
    arch="$("$p" -c 'import platform; print(platform.machine())' 2>/dev/null || true)"
    if [[ "$host" == "arm64" && "$arch" == "arm64" ]]; then
      echo "$p"
      return 0
    fi
    if [[ "$host" == "x86_64" && "$arch" == "x86_64" ]]; then
      echo "$p"
      return 0
    fi
  done
  # Fall back to whatever python3 exists
  command -v python3
}

PY="$(resolve_python)"
if [[ -z "${PY}" ]]; then
  echo "python3 is required"
  exit 1
fi
echo "Using Python: ${PY} ($("${PY}" -c 'import platform; print(platform.machine())'))"

if ! command -v ffmpeg >/dev/null; then
  echo "ffmpeg is required. Install with: brew install ffmpeg"
  exit 1
fi

venv_ok() {
  [[ -x .venv/bin/python ]] || return 1
  local host varch
  host="$(uname -m)"
  varch="$(.venv/bin/python -c 'import platform; print(platform.machine())' 2>/dev/null || true)"
  [[ "$varch" == "$host" ]] || return 1
  .venv/bin/python -c 'import numpy, sounddevice' 2>/dev/null || return 1
  return 0
}

ensure_venv() {
  if venv_ok; then
    # shellcheck disable=SC1091
    source .venv/bin/activate
    return 0
  fi

  echo "Creating/fixing Python environment for $(uname -m)…"
  rm -rf .venv
  "${PY}" -m venv .venv
  # shellcheck disable=SC1091
  source .venv/bin/activate
  python -m pip install --upgrade pip
  if ! python -m pip install -r requirements.txt; then
    echo "Installing portaudio then retrying sounddevice…"
    brew install portaudio || true
    python -m pip install -r requirements.txt
  fi
  if ! python -c 'import numpy, sounddevice'; then
    echo "ERROR: numpy/sounddevice still failing after reinstall."
    python -c 'import platform; print(platform.platform(), platform.machine())'
    exit 1
  fi
}

ensure_venv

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
