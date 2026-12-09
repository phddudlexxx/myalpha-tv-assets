# CallPatch

Patch music or a recorded message into a **WhatsApp Desktop** cell meeting on **Mac**.

## Reliable Mac setup (Multi-Output)

Browsers often fail to send audio straight into BlackHole. This path works:

1. Install [BlackHole 2ch](https://existential.audio/blackhole/)
2. Open **Audio MIDI Setup** → `+` → **Create Multi-Output Device**
3. Tick **Headphones** (or speakers) **and BlackHole 2ch**
4. **System Settings → Sound → Output** → that Multi-Output Device
5. **System Settings → Sound → Input** → **BlackHole 2ch**
6. Quit and reopen **WhatsApp Desktop**
7. Run CallPatch with **Mac Multi-Output mode** checked:
   ```bash
   cd call-patch
   npm install
   npm run dev
   ```
8. Mic = **MacBook Pro Microphone** → Start session → **Play into call**
9. Confirm **Sound → Input** (BlackHole) meter moves while music plays
10. Mute in **CallPatch**, not WhatsApp. Use **headphones** to avoid feedback.

## Why this works

CallPatch plays the mic+music mix to the Mac’s system output. The Multi-Output Device copies that sound to BlackHole. WhatsApp uses BlackHole as its microphone, so the meeting hears the mix.

## Notes

- Never set CallPatch’s microphone to BlackHole.
- Keep laptop speakers off / use headphones.
- Click **End session** when the call ends.
