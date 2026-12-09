# CallPatch

Send music/messages into a **WhatsApp** cell meeting on **Mac**, with mic mute that still lets the track through.

## Use the native Mac mixer (recommended)

The browser version is unreliable for WhatsApp. Use the native tool:

### One-time setup
1. Install [BlackHole 2ch](https://existential.audio/blackhole/) (`brew install blackhole-2ch`)
2. Install ffmpeg if needed: `brew install ffmpeg`
3. **Audio MIDI Setup** → `+` → **Create Multi-Output Device** → tick **Headphones** + **BlackHole 2ch**
4. **Sound → Output** → that Multi-Output Device (so you can hear)
5. **Sound → Input** → **BlackHole 2ch** (so WhatsApp hears the mix)
6. Quit and reopen WhatsApp Desktop (or use WhatsApp Web and set mic to BlackHole)

### Run
```bash
cd call-patch/native
chmod +x run.sh
./run.sh --file ~/path/to/your-audio-or-video.mp4
```

First run creates a Python venv and installs `sounddevice`.

When prompted, pick:
- **Input:** MacBook Pro Microphone (not BlackHole)
- **Output:** your Multi-Output Device (or BlackHole 2ch)

### Controls (type a key, then Enter)
| Key | Action |
|-----|--------|
| `p` | Play / pause music |
| `m` | Mute / unmute your mic (music keeps going) |
| `r` | Restart music |
| `+` / `-` | Music louder / quieter |
| `q` | Quit |

Keep the Terminal window open during the call.

### If WhatsApp is still silent
1. Confirm **Sound → Input = BlackHole** and its meter moves while the mixer plays
2. Fully **Quit WhatsApp** and open again
3. Or use **WhatsApp Web** → call mic setting → **BlackHole 2ch**

## Browser UI (optional / experimental)

```bash
cd call-patch
npm install
npm run dev
```

Prefer the native mixer if the browser path does not reach the call.
