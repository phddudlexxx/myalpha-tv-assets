#!/bin/bash
# One-time install: CallPatch icon in Applications — click it forever after that.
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
chmod +x "$DEST_APP/Contents/MacOS/CallPatch"
xattr -dr com.apple.quarantine "$DEST_APP" 2>/dev/null || true

# Reveal in Finder so you can drag to Dock once
/usr/bin/open -R "$DEST_APP"
/usr/bin/open "$DEST_APP"

/usr/bin/osascript >/dev/null 2>&1 <<'EOF' || true
display dialog "CallPatch is installed in your Applications folder and is starting now.

Do this once: drag the green CP icon to your Dock (Finder window is open).

After that, only click the Dock icon — audio runs in the background, browser UI opens. No Terminal. No Cursor.

If macOS blocks it the first time: right-click → Open." buttons {"OK"} default button 1 with title "CallPatch installed"
EOF

echo
echo "Installed: $DEST_APP"
echo "Drag it to the Dock once, then you are done."
read -r -p "Press Return to close…"
