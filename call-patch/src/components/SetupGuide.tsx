type Props = {
  open: boolean
  onClose: () => void
  blackHoleFound: boolean
}

export function SetupGuide({ open, onClose, blackHoleFound }: Props) {
  if (!open) return null

  return (
    <div className="modal" role="dialog" aria-modal="true" aria-labelledby="setup-title">
      <div className="modal__backdrop" onClick={onClose} />
      <div className="modal__panel">
        <header className="modal__header">
          <h2 id="setup-title">Mac + WhatsApp Desktop</h2>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">
            ✕
          </button>
        </header>

        <div className="modal__body">
          <p className="lead">
            WhatsApp Desktop on Mac has <strong>no microphone device picker</strong>. It uses
            whatever is selected in Mac <strong>System Settings → Sound → Input</strong>. Set that
            to BlackHole, then quit and reopen WhatsApp.
          </p>

          {blackHoleFound ? (
            <p className="banner banner--ok">BlackHole is already visible in your device list.</p>
          ) : (
            <p className="banner banner--warn">
              BlackHole is not detected yet. Install it, then click Refresh devices.
            </p>
          )}

          <ol className="steps">
            <li>
              <strong>Install BlackHole 2ch</strong>
              <ul>
                <li>
                  Download from{' '}
                  <a href="https://existential.audio/blackhole/" target="_blank" rel="noreferrer">
                    existential.audio/blackhole
                  </a>{' '}
                  (or <code>brew install blackhole-2ch</code>)
                </li>
                <li>Allow the installer in System Settings → Privacy &amp; Security if macOS blocks it</li>
                <li>
                  After install, quit and reopen the browser you use for CallPatch so BlackHole
                  shows up in the device list
                </li>
              </ul>
            </li>
            <li>
              <strong>Point WhatsApp at BlackHole (Mac Sound settings)</strong>
              <ul>
                <li>System Settings → Sound → Input → <em>BlackHole 2ch</em></li>
                <li>Input volume near max</li>
                <li>
                  Quit WhatsApp completely (WhatsApp → Quit) and open it again so it picks up the
                  new input
                </li>
                <li>Speaker / output stays on your headphones — not BlackHole</li>
              </ul>
            </li>
            <li>
              <strong>In CallPatch</strong>
              <ul>
                <li>Click <em>Allow BlackHole output</em> and choose BlackHole 2ch</li>
                <li>Your microphone = built-in or headset mic</li>
                <li>
                  Leave <em>Monitor</em> off (speakers + mic = feedback / howl when the call ends)
                </li>
                <li>Start session, then Play into call (or use VLC — see below)</li>
                <li>While audio plays, the Sound → Input meter on BlackHole should move</li>
                <li>Click End session when the call ends — don’t leave it running into speakers</li>
              </ul>
            </li>
            <li>
              <strong>Play from VLC</strong>
              <ul>
                <li>Keep CallPatch session running (mic → BlackHole)</li>
                <li>VLC → Audio → Audio Device → BlackHole 2ch</li>
                <li>Stop and play again after selecting BlackHole</li>
                <li>
                  Check System Settings → Sound → Input (BlackHole selected): the level meter must
                  bounce. If it stays flat, VLC is not reaching BlackHole yet
                </li>
                <li>
                  To hear VLC yourself: Audio MIDI Setup → Multi-Output Device (headphones +
                  BlackHole), then set VLC to that Multi-Output
                </li>
              </ul>
            </li>
          </ol>

          <aside className="callout">
            Easiest test: ignore VLC first. In CallPatch click Play into call while Sound Input is
            BlackHole and WhatsApp was restarted. If the BlackHole input meter moves, the call path
            works — then add VLC.
          </aside>
        </div>

        <footer className="modal__footer">
          <button type="button" className="btn btn--primary" onClick={onClose}>
            Got it
          </button>
        </footer>
      </div>
    </div>
  )
}
