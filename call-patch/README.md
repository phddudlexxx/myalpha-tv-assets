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

While playing, **Sound → Input (BlackHole) meter must move**. If it does, CallPatch is working.

## If WhatsApp stays silent (Desktop or Web)

CallPatch cannot force WhatsApp to use BlackHole or to pass music. Two separate failures:

### 1) Prove the pipe with QuickTime

1. Play into call in CallPatch  
2. QuickTime Player → File → New Audio Recording  
3. Next to the red button, choose **BlackHole 2ch** → record a few seconds → play back  

- Hear the track in QuickTime → CallPatch/BlackHole are fine; WhatsApp is the problem.  
- Silence in QuickTime → fix routing (Multi-Output / Call output / sample rate 48 kHz) first.

### 2) Lock the mic on WhatsApp Web

WhatsApp Desktop on Mac often refuses virtual mics. On Web:

1. Join the call from [web.whatsapp.com](https://web.whatsapp.com) (not the Desktop app)  
2. During the call: **More (⋯)** → Microphone → **BlackHole 2ch**  
3. Also lock the site: browser site settings for `web.whatsapp.com` → Microphone → BlackHole  

### 3) WhatsApp noise cancellation strips music

Even with BlackHole selected, WhatsApp’s call processing often removes music (BlackHole’s author has pointed at this). WhatsApp has **no music / original-sound mode**.

**Try on Chrome (WhatsApp Web only):**

1. Install the [Original Sound](https://chromewebstore.google.com/detail/original-sound/ffhniinhbjmjakiabdojmfehdhnbcmdh) extension  
2. Open it on the WhatsApp Web tab → turn **off** echo cancellation and noise suppression  
3. Change mic or hang up and rejoin so settings apply  
4. Confirm mic is still **BlackHole 2ch**, then play in CallPatch  

Safari cannot do this WebRTC override the same way.

## Options that actually work (ranked)

WhatsApp is a weak fit for shared worship/message audio. Prefer one of these:

### 1) Zoom + CallPatch (best if you can leave WhatsApp for the meeting)

1. Keep BlackHole + CallPatch as today (Sound → Input = BlackHole)  
2. Host the cell on **Zoom**  
3. Zoom → Settings → Audio → **Original sound for musicians** (on)  
4. Zoom mic = **BlackHole 2ch**  
5. Play / mute mic in CallPatch as usual  

Same CallPatch UI; Zoom simply does not strip music.

### 2) Stay on WhatsApp — don’t inject audio

Keep the voice/video call for talking. **Send the track in the WhatsApp group** (or a private note) and ask everyone to play it on their phone at the same time. Host mutes during that stretch. Ugly but reliable; no BlackHole needed.

### 3) Google Meet

Meet in Chrome → turn **noise cancellation off** in audio settings. Mic = BlackHole, or **Present → a tab / window with audio** for the track. CallPatch still works for mic+music mix if you point Meet at BlackHole.

### 4) Discord

Voice channel → User Settings → Voice → turn off noise suppression / noise reduction. Mic = BlackHole. Or screen-share with audio.

### 5) In-person room only

If the cell is together in one room: play on speakers and leave WhatsApp on speakerphone. Does **not** help remote listeners.

---

Paid apps (Loopback, Audio Hijack) hit the **same** WhatsApp noise-cancellation wall. They do not unlock WhatsApp.

Optional Desktop workaround: Audio MIDI Setup → **Aggregate Device** with only BlackHole → Sound → Input = that Aggregate → quit/reopen WhatsApp. This helps device selection; it does **not** disable WhatsApp noise cancellation.
