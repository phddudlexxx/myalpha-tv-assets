#!/bin/bash
# Stop CallPatch completely (server + Dock launcher leftovers).
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"

echo "Stopping CallPatch…"

PIDFILE="$HOME/Library/Logs/CallPatch.pid"

# 1) Ask the server to shut down cleanly
curl -fsS -m 2 -X POST "http://127.0.0.1:8765/api/shutdown" >/dev/null 2>&1 || true
sleep 1

# 2) Kill whatever still listens on 8765
for _ in 1 2 3; do
  PIDS="$(lsof -tiTCP:8765 -sTCP:LISTEN 2>/dev/null || true)"
  if [[ -z "${PIDS}" ]]; then
    break
  fi
  echo "Killing port 8765: ${PIDS}"
  kill ${PIDS} 2>/dev/null || true
  sleep 1
  PIDS="$(lsof -tiTCP:8765 -sTCP:LISTEN 2>/dev/null || true)"
  if [[ -n "${PIDS}" ]]; then
    kill -9 ${PIDS} 2>/dev/null || true
  fi
done

# 3) Kill launcher pid from pidfile (process group)
if [[ -f "$PIDFILE" ]]; then
  PPID_VAL="$(tr -d '[:space:]' < "$PIDFILE" || true)"
  if [[ -n "${PPID_VAL}" ]]; then
    echo "Killing launcher pid ${PPID_VAL}"
    kill -TERM "-${PPID_VAL}" 2>/dev/null || kill -TERM "${PPID_VAL}" 2>/dev/null || true
    sleep 1
    kill -9 "-${PPID_VAL}" 2>/dev/null || kill -9 "${PPID_VAL}" 2>/dev/null || true
  fi
  rm -f "$PIDFILE"
fi

# 4) Sweep known process names
pkill -f "CallPatch.app/Contents/MacOS/CallPatch" 2>/dev/null || true
pkill -f "CallPatch.app/Contents/Resources/runtime/mac_server.py" 2>/dev/null || true
pkill -f "CallPatch.app/Contents/Resources/runtime/run.sh" 2>/dev/null || true
pkill -f "call-patch/native/mac_server.py" 2>/dev/null || true
pkill -f "call-patch/native/run.sh" 2>/dev/null || true
pkill -f "call-patch/native/.venv/bin/python.*mac_server" 2>/dev/null || true

sleep 1

if curl -fsS -m 1 "http://127.0.0.1:8765/api/status" >/dev/null 2>&1; then
  echo "Still responding on 8765 — force-kill failed."
  echo "Try Activity Monitor → search CallPatch or Python → Quit."
  read -r -p "Press Return to close…"
  exit 1
fi

echo "CallPatch is stopped."
echo "To reload after git pull:"
echo "  open \"$(pwd)/Install CallPatch.command\""
read -r -p "Press Return to close…"
exit 0
