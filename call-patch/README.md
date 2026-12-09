# CallPatch

Play music/messages into a WhatsApp cell meeting on Mac. Mute your mic while the track still reaches listeners.

## Open CallPatch

```bash
cd ~/myalpha-tv-assets/call-patch/native
git pull
./run.sh
```

Your browser opens **http://127.0.0.1:8765** with the full UI (file picker, big timer, play/mute).  
Audio is handled natively (not by the browser), through BlackHole.

Leave the Terminal window open while you use it.

## Mac sound setup (once)

1. Install [BlackHole 2ch](https://existential.audio/blackhole/)
2. Audio MIDI Setup → Create Multi-Output Device → Headphones + BlackHole
3. Sound → **Output** → Multi-Output
4. Sound → **Input** → BlackHole
5. Quit and reopen WhatsApp

In CallPatch:
- Microphone = MacBook Pro Microphone
- Call output = Multi-Output (or BlackHole)
- Start session → Choose file → Play into call

## If WhatsApp is silent

While playing, BlackHole’s Sound → Input meter must move. If it moves but the call is silent, fully quit/reopen WhatsApp (or pick BlackHole as mic in WhatsApp Web).
