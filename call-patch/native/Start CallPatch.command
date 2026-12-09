#!/bin/bash
# Double-click in Finder to start CallPatch (opens Terminal).
cd "$(dirname "$0")" || exit 1
if curl -fsS "http://127.0.0.1:8765/api/status" >/dev/null 2>&1; then
  open "http://127.0.0.1:8765/"
  exit 0
fi
exec ./run.sh
