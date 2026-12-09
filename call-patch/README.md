# CallPatch

Patch music or a recorded message into a **WhatsApp Desktop** cell meeting on **Mac**. Mute your microphone in CallPatch while the track still reaches every listener.

## Why BlackHole is required

WhatsApp Desktop on Mac has **no microphone device picker**. It uses **System Settings → Sound → Input**. CallPatch mixes your mic + audio and plays that mix into **[BlackHole 2ch](https://existential.audio/blackhole/)**. Set Mac Sound Input to BlackHole so WhatsApp hears whatever CallPatch (or VLC) sends.

**Mute in CallPatch, not in WhatsApp.** WhatsApp mute silences BlackHole entirely (including music).

## Mac setup (WhatsApp Desktop)

1. Install BlackHole 2ch from [existential.audio/blackhole](https://existential.audio/blackhole/) or `brew install blackhole-2ch`
2. **System Settings → Sound → Input → BlackHole 2ch** (input volume near max)
3. **Quit WhatsApp completely** and open it again (so it picks up BlackHole)
4. Open CallPatch in your usual browser. After installing BlackHole, reopen that browser once so the device appears.
5. In CallPatch:
   - Click **Allow BlackHole output** → choose **BlackHole 2ch**
   - Microphone = your real mic
   - **Monitor off** (laptop speakers + mic cause feedback when the call ends)
6. Join the call → **Start session** → load audio → **Play into call**
7. While it plays, confirm **Sound → Input** level meter on BlackHole is moving
8. Use **Mute my mic** when only the track should be heard; unmute when you speak
9. Click **End session** when you hang up

## Play from VLC (or any other app)

1. Keep CallPatch session running (mic → BlackHole)
2. VLC → **Audio → Audio Device → BlackHole 2ch**
3. Stop and play again after selecting BlackHole
4. Check **Sound → Input** with BlackHole selected: the meter must bounce. If it stays flat, VLC is not reaching BlackHole
5. Mute your voice with CallPatch’s **Mute my mic** when only VLC should be heard

To hear VLC yourself while it still goes to the call: **Audio MIDI Setup** → `+` → **Create Multi-Output Device** → tick headphones + **BlackHole 2ch** → set VLC to that Multi-Output.

## Prove the path works (before blaming WhatsApp)

1. Sound Input = BlackHole
2. CallPatch → Play into call
3. Watch the BlackHole input meter move
4. Only then join / test the WhatsApp call

If the meter never moves, WhatsApp cannot hear anything — fix routing first.

## Run locally

```bash
cd call-patch
npm install
npm run dev
```

## Build

```bash
npm run build
npm run preview
```

## Notes

- Keep Monitor off unless you use headphones. Speakers + mic = feedback/howl (especially when the WhatsApp call ends).
- After installing BlackHole, reopen the browser you use for CallPatch so the device appears.
- WhatsApp on iPhone/Android cannot pick BlackHole; use WhatsApp Desktop on the Mac running CallPatch.
