# CallPatch

Play music/messages into a WhatsApp cell meeting on Mac. Mute your mic while the track still reaches listeners. Hear the same mix in your headphones.

## Install once (Mac icon that just works)

After `git pull`, double-click **one** file:

**`call-patch/native/Install CallPatch.command`**

That puts **CallPatch** in your Applications folder with the green **CP** icon, starts it, and opens Finder so you can **drag it to the Dock once**.

After that:

1. Click the **CP** Dock icon  
2. Browser UI opens — audio runs in the background (no Terminal, no Cursor)  
3. Quit CallPatch from the Dock when the meeting ends  

If macOS blocks the first launch: right-click the icon → **Open**.

## Confirmed working call path

**CallPatch + BlackHole + WhatsApp Web in Chrome + [Original Sound](https://chromewebstore.google.com/detail/original-sound/ffhniinhbjmjakiabdojmfehdhnbcmdh)**

1. Sound → **Input** → BlackHole  
2. In CallPatch UI: mic = MacBook mic · call output = BlackHole · listen on = headphones · **Hear what they hear** on  
3. WhatsApp Web in Chrome + Original Sound (noise suppression off)  
4. During the call: More (⋯) → Microphone → **BlackHole 2ch**  

## After an update from git

```bash
cd ~/myalpha-tv-assets
git pull origin cursor/cell-call-audio-patch-35a6
```

Then double-click **`Install CallPatch.command`** again (refreshes the Applications icon).

## If it will not start

- Log: `~/Library/Logs/CallPatch.log`  
- Fallback with visible errors: `Start CallPatch.command`  
- Need once on the Mac: `brew install ffmpeg` (and Python 3)
