#!/bin/bash
# Copy the runtime into CallPatch.app so the icon works from Dock / Applications / Desktop.
set -euo pipefail
cd "$(dirname "$0")"
DEST="CallPatch.app/Contents/Resources/runtime"
RES="CallPatch.app/Contents/Resources"
mkdir -p "$DEST/web"
cp -f run.sh mac_server.py mac_mixer.py requirements.txt "$DEST/"
cp -f web/index.html web/app.js web/styles.css "$DEST/web/"
# Keep icon assets inside the app bundle
if [[ -d AppIcon.iconset ]]; then
  rm -rf "$RES/AppIcon.iconset"
  cp -R AppIcon.iconset "$RES/AppIcon.iconset"
fi
if [[ -f AppIcon.icns ]]; then
  cp -f AppIcon.icns "$RES/AppIcon.icns"
fi
if [[ -f callpatch-icon.png ]]; then
  cp -f callpatch-icon.png "$RES/AppIcon.png"
fi
chmod +x "$DEST/run.sh" CallPatch.app/Contents/MacOS/CallPatch
# Do not copy .venv — created on first launch inside the app.
echo "Synced runtime → $DEST"
