#!/bin/bash
# Most reliable starter: double-click this in Finder (opens Terminal with logs).
cd "$(dirname "$0")" || exit 1
chmod +x ./run.sh ./CallPatch.app/Contents/MacOS/CallPatch ./CallPatch.app/Contents/Resources/launch.sh 2>/dev/null || true
xattr -dr com.apple.quarantine ./CallPatch.app ./Start\ CallPatch.command 2>/dev/null || true
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"
export TK_SILENCE_DEPRECATION=1

echo "CallPatch folder: $(pwd)"
if curl -fsS "http://127.0.0.1:8765/api/status" >/dev/null 2>&1; then
  open "http://127.0.0.1:8765/"
  echo "Already running — opened the UI."
  read -r -p "Press Return to close…"
  exit 0
fi

./run.sh
status=$?
echo
echo "CallPatch stopped (exit $status)."
read -r -p "Press Return to close…"
exit "$status"
