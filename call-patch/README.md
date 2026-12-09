# CallPatch

Play music/messages into a WhatsApp cell meeting on Mac. Mute your mic while the track still reaches listeners. Hear the same mix in your headphones.

## Start (click)

After `git pull`:

1. Open Finder → `myalpha-tv-assets/call-patch/native/`
2. Double-click **`CallPatch.app`** (green **CP** icon)  
   Keep it **inside** `call-patch/native/` (don’t move only the .app elsewhere).  
   Or use **`Start CallPatch.command`** if you want to see Terminal output.
3. Browser UI opens at **http://127.0.0.1:8765** — Dock icon stays until you quit CallPatch

First open: right-click → **Open** if macOS warns about an unidentified developer.

If the Dock icon only flashes: pull the latest fix, then in Terminal:

```bash
cd ~/myalpha-tv-assets/call-patch/native
xattr -dr com.apple.quarantine CallPatch.app
chmod +x CallPatch.app/Contents/MacOS/CallPatch run.sh
open CallPatch.app
```

Startup errors land in `~/Library/Logs/CallPatch-launch.log`.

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
