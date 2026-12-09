#!/bin/bash
# One-time install into ~/Applications, then START CallPatch (browser UI).
# Drag the app to the Dock yourself once — macOS will not put it there automatically.
cd "$(dirname "$0")" || exit 1

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"

echo "Installing CallPatch…"
chmod +x sync-app-runtime.sh run.sh \
  CallPatch.app/Contents/MacOS/CallPatch \
  "Install CallPatch.command" \
  "Start CallPatch.command" 2>/dev/null || true

./sync-app-runtime.sh

DEST_DIR="$HOME/Applications"
DEST_APP="$DEST_DIR/CallPatch.app"
mkdir -p "$DEST_DIR"

rm -rf "$DEST_APP"
/usr/bin/ditto "CallPatch.app" "$DEST_APP"

# Ensure launcher is executable + strip quarantine (fixes many -600 launch failures)
/bin/chmod +x "$DEST_APP/Contents/MacOS/CallPatch"
/bin/chmod +x "$DEST_APP/Contents/Resources/runtime/run.sh" 2>/dev/null || true
/usr/bin/xattr -cr "$DEST_APP" 2>/dev/null || true

# Refresh Launch Services so Finder shows it as an app (and picks up the icon)
LSREGISTER="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
if [[ -x "$LSREGISTER" ]]; then
  "$LSREGISTER" -f "$DEST_APP" 2>/dev/null || true
fi

echo "Installed: $DEST_APP"
echo "Starting CallPatch (this opens the browser UI)…"

# Do NOT rely on `open App.app` — that caused error -600 on your Mac.
# Launch the executable directly, then wait for the UI.
"$DEST_APP/Contents/MacOS/CallPatch" >/dev/null 2>&1 &
LAUNCH_PID=$!

ok=0
for i in $(seq 1 90); do
  if /usr/bin/curl -fsS "http://127.0.0.1:8765/api/status" >/dev/null 2>&1; then
    ok=1
    /usr/bin/open "http://127.0.0.1:8765/"
    break
  fi
  # If launcher died early, stop waiting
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
1. Finder is showing CallPatch in Applications
2. Drag CallPatch onto your Dock

Next time: click the Dock icon only.

If the icon looks generic, that’s OK — it still works. Right-click → Open the first time if macOS asks." buttons {"OK"} default button 1 with title "CallPatch ready"
EOF
  echo
  echo "SUCCESS: UI at http://127.0.0.1:8765/"
  echo "Drag ~/Applications/CallPatch.app to your Dock once."
else
  /usr/bin/osascript >/dev/null 2>&1 <<'EOF' || true
display dialog "CallPatch was installed but the UI did not come up yet.

Try: double-click Start CallPatch.command in call-patch/native (shows errors in Terminal).

Or open ~/Library/Logs/CallPatch.log" buttons {"OK"} default button 1 with title "CallPatch"
EOF
  echo
  echo "UI did not respond. See ~/Library/Logs/CallPatch.log"
  echo "Fallback: open Start CallPatch.command"
  tail -40 "$HOME/Library/Logs/CallPatch.log" 2>/dev/null || true
fi

echo
read -r -p "Press Return to close…"
