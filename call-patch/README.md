# CallPatch

Play music/messages into a WhatsApp cell meeting on Mac. Mute your mic while the track still reaches listeners.

## Confirmed working setup

**CallPatch + BlackHole + WhatsApp Web in Chrome + [Original Sound](https://chromewebstore.google.com/detail/original-sound/ffhniinhbjmjakiabdojmfehdhnbcmdh)**

1. Install [BlackHole 2ch](https://existential.audio/blackhole/)
2. Audio MIDI Setup → Multi-Output Device → Headphones + BlackHole  
3. Sound → **Output** → Multi-Output · Sound → **Input** → BlackHole  
4. Run CallPatch (`./run.sh` below) — mic = MacBook mic, call output = Multi-Output / BlackHole  
5. Open [web.whatsapp.com](https://web.whatsapp.com) in **Chrome** (not Desktop WhatsApp, not Safari)  
6. Install **Original Sound** → on the WhatsApp tab turn **off** echo cancellation and noise suppression  
7. Start/join the call → **More (⋯)** → Microphone → **BlackHole 2ch**  
8. Rejoin or flip the mic once so Original Sound applies → Play into call in CallPatch  

Mute your mic in CallPatch (not in WhatsApp) when you want silence from yourself while the track keeps going.

Desktop WhatsApp on Mac often ignores BlackHole. Safari cannot disable WebRTC noise suppression the same way Chrome can.

## Open CallPatch

```bash
cd ~/myalpha-tv-assets/call-patch/native
git pull
./run.sh
```

Opens **http://127.0.0.1:8765** (file picker, timer, play/mute). Audio is native via BlackHole — leave Terminal open.

While playing, **Sound → Input (BlackHole) meter must move**.

## If something breaks

1. **QuickTime proof** — New Audio Recording → mic = BlackHole. Hear the track → CallPatch is fine.  
2. Confirm WhatsApp Web mic is still **BlackHole** during the call (More ⋯).  
3. Confirm Original Sound still has noise suppression / echo cancellation **off**, then rejoin.  
4. Fallbacks: Zoom with Original sound for musicians + BlackHole, or send the file in the WhatsApp group for local playalong.
