#!/bin/bash
# Shared starter used by CallPatch.app — always runs in Terminal so you can see errors.
set -u

ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
cd "$ROOT" || {
  echo "ERROR: cannot cd to $ROOT"
  read -r -p "Press Return to close…"
  exit 1
}

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"
export TK_SILENCE_DEPRECATION=1

chmod +x ./run.sh 2>/dev/null || true

echo "CallPatch folder: $ROOT"
echo "Starting… (leave this window open during your meeting)"
echo

if /usr/bin/curl -fsS "http://127.0.0.1:8765/api/status" >/dev/null 2>&1; then
  echo "Already running — opening UI."
  /usr/bin/open "http://127.0.0.1:8765/"
  read -r -p "Press Return to close this window…"
  exit 0
fi

./run.sh
status=$?
echo
if [[ "$status" -ne 0 ]]; then
  echo "CallPatch exited with error code $status"
else
  echo "CallPatch stopped."
fi
read -r -p "Press Return to close…"
exit "$status"
