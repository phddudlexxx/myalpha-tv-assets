# CallPatch

Patch music or a recorded message into a **WhatsApp Desktop** cell meeting on **Mac**. Mute your microphone in CallPatch while the track still reaches every listener.

## Why BlackHole is required

WhatsApp Desktop cannot take audio from a web page directly. CallPatch mixes your mic + an audio file and plays that mix into **[BlackHole 2ch](https://existential.audio/blackhole/)**. WhatsApp uses BlackHole as its microphone, so the meeting hears whatever CallPatch sends.

**Mute in CallPatch, not in WhatsApp.** WhatsApp mute silences BlackHole entirely (including music).

## Mac setup (WhatsApp Desktop)

1. Install BlackHole 2ch from [existential.audio/blackhole](https://existential.audio/blackhole/) or `brew install blackhole-2ch`
2. Open CallPatch in your usual browser (Safari 18.4+, Chrome, Edge, or Firefox). After installing BlackHole, reopen that browser once so the new device appears.
3. In CallPatch:
   - Microphone = your real mic
   - Call output = **BlackHole 2ch**
   - Monitor on + headphones (avoids echo)
4. In WhatsApp Desktop → Settings → Audio / Voice & video:
   - Microphone = **BlackHole 2ch**
   - Speaker = headphones / Mac speakers (not BlackHole)
5. Join the call → **Start session** → load audio → **Play into call**
6. Use **Mute my mic** when only the track should be heard; unmute when you speak

## Play from VLC (or any other app)

You do not have to load the file into CallPatch.

1. Start a CallPatch session with call output = **BlackHole 2ch** (keeps your mic on the call)
2. In VLC: **Audio → Audio Device → BlackHole 2ch**
3. Play the file in VLC — WhatsApp hears it through BlackHole
4. Mute your voice with CallPatch’s **Mute my mic** when only VLC should be heard

To hear VLC yourself while it still goes to the call: open **Audio MIDI Setup** (Spotlight → “Audio MIDI Setup”) → `+` → **Create Multi-Output Device** → tick your headphones and **BlackHole 2ch** → set VLC (or System Settings → Sound → Output) to that Multi-Output device.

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

- Prefer headphones when Monitor is on.
- After installing BlackHole, reopen the browser you use for CallPatch so the device appears.
- WhatsApp on iPhone/Android cannot pick BlackHole; use WhatsApp Desktop on the Mac running CallPatch.
