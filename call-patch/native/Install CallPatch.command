#!/bin/bash
# One-time install into ~/Applications, then START CallPatch (browser UI).
# Drag the app to the Dock yourself once — macOS will not put it there automatically.
cd "$(dirname "$0")" || exit 1

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"

echo "Installing CallPatch…"
chmod +x sync-app-runtime.sh run.sh \
  CallPatch.app/Contents/MacOS/CallPatch \
  "Install CallPatch.command" \
  "Start CallPatch.command" \
  "Stop CallPatch.command" 2>/dev/null || true

# Helps lock Mac default input to BlackHole (WhatsApp Web has no mic menu)
if command -v brew >/dev/null 2>&1; then
  if ! command -v SwitchAudioSource >/dev/null 2>&1; then
    echo "Installing switchaudio-osx (locks Sound Input to BlackHole)…"
    brew install switchaudio-osx >/dev/null 2>&1 || true
  fi
fi

./sync-app-runtime.sh

DEST_DIR="$HOME/Applications"
DEST_APP="$DEST_DIR/CallPatch.app"
mkdir -p "$DEST_DIR"

rm -rf "$DEST_APP"
/usr/bin/ditto "CallPatch.app" "$DEST_APP"

/bin/chmod +x "$DEST_APP/Contents/MacOS/CallPatch"
/bin/chmod +x "$DEST_APP/Contents/Resources/runtime/run.sh" 2>/dev/null || true
/usr/bin/xattr -cr "$DEST_APP" 2>/dev/null || true

# Rebuild .icns with Apple's iconutil when available (Finder trusts this more)
if command -v iconutil >/dev/null 2>&1 && [[ -d "$DEST_APP/Contents/Resources/AppIcon.iconset" ]]; then
  echo "Building Finder/Dock icon…"
  /usr/bin/iconutil -c icns "$DEST_APP/Contents/Resources/AppIcon.iconset" \
    -o "$DEST_APP/Contents/Resources/AppIcon.icns" 2>/dev/null || true
fi

# Force the custom icon onto the .app (fixes generic icon in Finder/Dock)
ICON_PNG="$DEST_APP/Contents/Resources/AppIcon.png"
if [[ ! -f "$ICON_PNG" && -f callpatch-icon.png ]]; then
  cp -f callpatch-icon.png "$ICON_PNG"
fi
if [[ -f "$ICON_PNG" ]]; then
  /usr/bin/python3 - <<PY || true
import sys
try:
    from AppKit import NSImage, NSWorkspace
except Exception as e:
    print("AppKit icon set skipped:", e)
    sys.exit(0)
app = "$DEST_APP"
img = NSImage.alloc().initWithContentsOfFile_("$ICON_PNG")
if img is None:
    print("Could not load icon PNG")
    sys.exit(0)
ok = NSWorkspace.sharedWorkspace().setIcon_forFile_options_(img, app, 0)
print("setIcon:", bool(ok))
PY
fi

# Refresh Launch Services + Finder icon cache hints
LSREGISTER="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
if [[ -x "$LSREGISTER" ]]; then
  "$LSREGISTER" -f "$DEST_APP" 2>/dev/null || true
fi
/usr/bin/touch "$DEST_APP"
/usr/bin/killall Finder >/dev/null 2>&1 || true

echo "Installed: $DEST_APP"

# Keep a Stop helper next to the app for easy quit/update
cp -f "Stop CallPatch.command" "$DEST_DIR/Stop CallPatch.command"
chmod +x "$DEST_DIR/Stop CallPatch.command"
/usr/bin/xattr -cr "$DEST_DIR/Stop CallPatch.command" 2>/dev/null || true

# Stop any previous CallPatch on port 8765 before relaunching
echo "Stopping any old CallPatch…"
curl -fsS -m 2 -X POST "http://127.0.0.1:8765/api/shutdown" >/dev/null 2>&1 || true
sleep 1
OLD_PIDS="$(lsof -tiTCP:8765 -sTCP:LISTEN 2>/dev/null || true)"
if [[ -n "${OLD_PIDS}" ]]; then
  echo "Killing port 8765: ${OLD_PIDS}"
  kill ${OLD_PIDS} 2>/dev/null || true
  sleep 1
  kill -9 ${OLD_PIDS} 2>/dev/null || true
fi
if [[ -f "$HOME/Library/Logs/CallPatch.pid" ]]; then
  OLD_LAUNCH="$(tr -d '[:space:]' < "$HOME/Library/Logs/CallPatch.pid" || true)"
  if [[ -n "${OLD_LAUNCH}" ]]; then
    kill -TERM "-${OLD_LAUNCH}" 2>/dev/null || kill -TERM "${OLD_LAUNCH}" 2>/dev/null || true
    sleep 1
    kill -9 "-${OLD_LAUNCH}" 2>/dev/null || kill -9 "${OLD_LAUNCH}" 2>/dev/null || true
  fi
  rm -f "$HOME/Library/Logs/CallPatch.pid"
fi
pkill -f "CallPatch.app/Contents/MacOS/CallPatch" 2>/dev/null || true
pkill -f "CallPatch.app/Contents/Resources/runtime/mac_server.py" 2>/dev/null || true
sleep 1

echo "Starting CallPatch (this opens the browser UI)…"

"$DEST_APP/Contents/MacOS/CallPatch" >/dev/null 2>&1 &
LAUNCH_PID=$!

ok=0
for i in $(seq 1 90); do
  if /usr/bin/curl -fsS "http://127.0.0.1:8765/api/status" >/dev/null 2>&1; then
    ok=1
    /usr/bin/open "http://127.0.0.1:8765/"
    break
  fi
  if ! kill -0 "$LAUNCH_PID" 2>/dev/null; then
    break
  fi
  sleep 1
done

/usr/bin/open -R "$DEST_APP"

if [[ "$ok" -eq 1 ]]; then
  /usr/bin/osascript >/dev/null 2>&1 <<'EOF' || true
display dialog "CallPatch is running — the browser UI should be open.

Do this once:
1. Finder is showing CallPatch (green CP icon) in Applications
2. Drag that icon onto your Dock

Next time: click the Dock icon only.

If macOS asks the first time: right-click → Open." buttons {"OK"} default button 1 with title "CallPatch ready"
EOF
  echo
  echo "SUCCESS: UI at http://127.0.0.1:8765/"
  echo "Drag ~/Applications/CallPatch.app to your Dock once."
  echo "To stop later: open ~/Applications/Stop CallPatch.command  (or Quit in the UI)"
else
  /usr/bin/osascript >/dev/null 2>&1 <<'EOF' || true
display dialog "CallPatch was installed but the UI did not come up yet.

Try: double-click Start CallPatch.command in call-patch/native (shows errors in Terminal).

Or open ~/Library/Logs/CallPatch.log" buttons {"OK"} default button 1 with title "CallPatch"
EOF
  echo
  echo "UI did not respond. See ~/Library/Logs/CallPatch.log"
  tail -40 "$HOME/Library/Logs/CallPatch.log" 2>/dev/null || true
fi

echo
read -r -p "Press Return to close…"
