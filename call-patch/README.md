# CallPatch

Play music/messages into a WhatsApp cell meeting on Mac. Mute your mic while the track still reaches listeners. Hear the same mix in your headphones.

## Start (click)

After `git pull`:

1. Open Finder → `myalpha-tv-assets/call-patch/native/`
2. Double-click **`CallPatch.app`** (green **CP** icon)  
   (or **`Start CallPatch.command`** if macOS blocks the app the first time)
3. Terminal opens and runs CallPatch → browser UI at **http://127.0.0.1:8765**

Drag `CallPatch.app` to your Dock or Desktop for next time. If it’s already running, the launcher just reopens the UI. If the icon still looks generic after pull, move the app out of the folder and back, or log out/in once so Finder refreshes.

First run may ask macOS to allow Terminal / the app — click Open.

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
