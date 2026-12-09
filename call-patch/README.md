# CallPatch

Play media into a WhatsApp cell call on Mac. Hear the same mix in your earphones. Mute/unmute your mic and talk over the track.

## Install once

```bash
cd ~/myalpha-tv-assets
git pull origin cursor/cell-call-audio-patch-35a6
open "call-patch/native/Install CallPatch.command"
```

Drag the green **CP** icon to the Dock. After that, just click the Dock icon.

## Chrome path (the one that works)

1. **WhatsApp Web in Chrome** — not Desktop, not Safari  
2. Chrome extension **[Original Sound](https://chromewebstore.google.com/detail/original-sound/ffhniinhbjmjakiabdojmfehdhnbcmdh)** → turn **off** noise suppression and echo cancellation (rejoin call after changing)  
3. Mac **Sound → Input = BlackHole 2ch**  
4. In CallPatch:
   - **Your microphone** = MacBook Mic *or* Bluetooth earphones  
   - **Call output** = **BlackHole 2ch**  
   - **Listen on** = your earphones (or speakers)  
   - Start session → **Hear what they hear** on  
   - Watch **Your mic level** while talking; raise **Mic loudness** if needed  
5. WhatsApp call → More (⋯) → Microphone → **BlackHole 2ch**  
6. Play into call · Mute my mic keeps music on · unmute to talk over content  

## After updates

```bash
cd ~/myalpha-tv-assets
git pull origin cursor/cell-call-audio-patch-35a6
open "call-patch/native/Install CallPatch.command"
```

## Troubleshooting

- Log: `~/Library/Logs/CallPatch.log`  
- Visible errors: `Start CallPatch.command`  
- Need: `brew install ffmpeg` and Python 3  
- Connect Bluetooth **before** Start session, then **Refresh devices**  
