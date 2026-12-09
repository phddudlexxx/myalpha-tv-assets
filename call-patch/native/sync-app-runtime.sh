#!/bin/bash
# Copy the runtime into CallPatch.app so the icon works from Dock / Applications / Desktop.
set -euo pipefail
cd "$(dirname "$0")"
DEST="CallPatch.app/Contents/Resources/runtime"
mkdir -p "$DEST/web"
cp -f run.sh mac_server.py mac_mixer.py requirements.txt "$DEST/"
cp -f web/index.html web/app.js web/styles.css "$DEST/web/"
chmod +x "$DEST/run.sh" CallPatch.app/Contents/MacOS/CallPatch
# Do not copy .venv — created on first launch inside the app.
echo "Synced runtime → $DEST"
