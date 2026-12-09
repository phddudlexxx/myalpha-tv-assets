# CallPatch

Desktop app for Mac: play music/messages into a WhatsApp cell meeting, and mute your mic while the track still reaches listeners.

## Open the app (UI)

```bash
cd ~/myalpha-tv-assets/call-patch/native
git pull
./run.sh
```

A **CallPatch window** opens with:
- microphone / output dropdowns
- **Choose file…** button (no Terminal dragging)
- **Start session**
- **Play into call** / **Mute my mic**

Keep that window open during the meeting.

## One-time Mac audio setup

1. Install [BlackHole 2ch](https://existential.audio/blackhole/)
2. **Audio MIDI Setup** → `+` → **Create Multi-Output Device** → tick **Headphones** + **BlackHole 2ch**
3. **Sound → Output** → that Multi-Output
4. **Sound → Input** → **BlackHole 2ch**
5. Quit and reopen WhatsApp

In CallPatch UI:
- Microphone = **MacBook Pro Microphone**
- Call output = **Multi-Output** (or BlackHole)

## If WhatsApp is silent

BlackHole’s Sound → Input meter should move while you play. If it moves but WhatsApp is silent, fully quit/reopen WhatsApp, or use WhatsApp Web and set the call mic to BlackHole.
