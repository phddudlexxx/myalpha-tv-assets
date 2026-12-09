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

## If WhatsApp Desktop stays on MacBook mic

WhatsApp Desktop on Mac often **refuses virtual mics** (BlackHole) and keeps the system mic even after reboot. CallPatch cannot override that.

**Use WhatsApp Web for the meeting call:**

1. Keep CallPatch running (`./run.sh`) with Sound → Input = BlackHole
2. Open [web.whatsapp.com](https://web.whatsapp.com) in Chrome/Safari and link your phone
3. Start/join the **voice call from WhatsApp Web** (not the Desktop app)
4. In the call window, open mic/camera settings and set microphone to **BlackHole 2ch**
5. Play into call in CallPatch — listeners should hear it

Optional Mac workaround some people use: Audio MIDI Setup → Create **Aggregate Device** containing only BlackHole 2ch → set Sound → Input to that Aggregate → quit/reopen WhatsApp Desktop. Web is more reliable.
