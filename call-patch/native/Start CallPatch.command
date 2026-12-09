#!/bin/bash
# Double-click in Finder — runs in Terminal so you can see startup output.
cd "$(dirname "$0")" || exit 1
chmod +x ./run.sh ./CallPatch.app/Contents/MacOS/CallPatch 2>/dev/null || true
/usr/bin/xattr -dr com.apple.quarantine "./CallPatch.app" "./Start CallPatch.command" 2>/dev/null || true

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"

if /usr/bin/curl -fsS "http://127.0.0.1:8765/api/status" >/dev/null 2>&1; then
  /usr/bin/open "http://127.0.0.1:8765/"
  echo "CallPatch is already running — opened the UI."
  exit 0
fi

exec ./run.sh
