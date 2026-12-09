# CallPatch

Play music/messages into a WhatsApp cell meeting on Mac. Mute your mic while the track still reaches listeners. Hear the same mix in your headphones.

## Start (click)

After `git pull`:

1. Open Finder → `myalpha-tv-assets/call-patch/native/`
2. **Easiest / most reliable:** double-click **`Start CallPatch.command`**  
   A Terminal window opens and stays open — that is normal.  
   Or double-click **`CallPatch.app`** (green CP) — it opens that same Terminal flow.
3. Browser UI opens at **http://127.0.0.1:8765**. Leave Terminal open during the meeting.

Keep both files inside `call-patch/native/` (don’t move only the .app).

First open: right-click → **Open** if macOS warns about an unidentified developer.

```bash
cd ~/myalpha-tv-assets
git pull origin cursor/cell-call-audio-patch-35a6
cd call-patch/native
xattr -dr com.apple.quarantine CallPatch.app "Start CallPatch.command"
chmod +x "Start CallPatch.command" CallPatch.app/Contents/MacOS/CallPatch CallPatch.app/Contents/Resources/launch.sh run.sh
open "Start CallPatch.command"
```

If something fails, read the Terminal output. Also: `~/Library/Logs/CallPatch-launch.log`.

## Confirmed working call path

**CallPatch + BlackHole + WhatsApp Web in Chrome + [Original Sound](https://chromewebstore.google.com/detail/original-sound/ffhniinhbjmjakiabdojmfehdhnbcmdh)**

1. Install [BlackHole 2ch](https://existential.audio/blackhole/)
2. Sound → **Input** → BlackHole  
3. In CallPatch:
   - Microphone = MacBook mic  
   - Call output = **BlackHole 2ch** (what WhatsApp hears)  
   - Listen on = **Headphones**  
   - Start session → **Hear what they hear** should be on  
4. WhatsApp Web in **Chrome** → Original Sound: noise suppression + echo cancellation **off**  
5. During the call: More (⋯) → Microphone → **BlackHole 2ch**  
6. Play into call — you hear the mix on headphones; listeners hear it on the call  

Wear headphones so your open mic doesn’t feed back.

## Terminal start (optional)

```bash
cd ~/myalpha-tv-assets/call-patch/native
git pull
./run.sh
```

## If something breaks

1. QuickTime → New Audio Recording → BlackHole — proves CallPatch is sending audio  
2. Confirm WhatsApp Web mic is BlackHole during the call  
3. Confirm Original Sound still has processing off, then rejoin  
