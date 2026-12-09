#!/bin/bash
# Stop CallPatch even if the Dock icon shows it as not running.
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"

echo "Stopping CallPatch…"

# Prefer graceful stop via the local API if it is up
if curl -fsS -X POST "http://127.0.0.1:8765/api/shutdown" >/dev/null 2>&1; then
  sleep 1
fi

# Kill anything still bound to the UI port
PIDS="$(lsof -tiTCP:8765 -sTCP:LISTEN 2>/dev/null || true)"
if [[ -n "${PIDS}" ]]; then
  echo "Killing port 8765: ${PIDS}"
  kill ${PIDS} 2>/dev/null || true
  sleep 1
  PIDS="$(lsof -tiTCP:8765 -sTCP:LISTEN 2>/dev/null || true)"
  if [[ -n "${PIDS}" ]]; then
    kill -9 ${PIDS} 2>/dev/null || true
  fi
fi

# Catch leftover mixer / server processes from this app
pkill -f "call-patch/native/.*/mac_server.py" 2>/dev/null || true
pkill -f "CallPatch.app/Contents/Resources/runtime/mac_server.py" 2>/dev/null || true
pkill -f "call-patch/native/mac_server.py" 2>/dev/null || true

if curl -fsS "http://127.0.0.1:8765/api/status" >/dev/null 2>&1; then
  echo "Still responding on 8765 — force-kill failed."
  read -r -p "Press Return to close…"
  exit 1
fi

echo "CallPatch is stopped."
echo "To reload: double-click Start CallPatch.command (or Install CallPatch.command for a fresh app + icon)."
read -r -p "Press Return to close…"
exit 0
