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
            If CallPatch meters move but WhatsApp hears nothing, the browser is not reaching
            BlackHole. Use <strong>Mac Multi-Output mode</strong> instead — it is the reliable path.
          </p>

          {blackHoleFound ? (
            <p className="banner banner--ok">BlackHole is installed on this Mac.</p>
          ) : (
            <p className="banner banner--warn">
              BlackHole is not detected yet. Install BlackHole 2ch first.
            </p>
          )}

          <ol className="steps">
            <li>
              <strong>Install BlackHole 2ch</strong>
              <ul>
                <li>
                  <a href="https://existential.audio/blackhole/" target="_blank" rel="noreferrer">
                    existential.audio/blackhole
                  </a>{' '}
                  or <code>brew install blackhole-2ch</code>
                </li>
              </ul>
            </li>
            <li>
              <strong>Create a Multi-Output Device</strong>
              <ul>
                <li>Spotlight → open <em>Audio MIDI Setup</em></li>
                <li>Bottom-left <code>+</code> → <em>Create Multi-Output Device</em></li>
                <li>Tick your <em>Headphones</em> (or speakers) and <em>BlackHole 2ch</em></li>
                <li>Right-click the Multi-Output → Use This Device For Sound Output (optional)</li>
              </ul>
            </li>
            <li>
              <strong>Mac Sound settings</strong>
              <ul>
                <li>System Settings → Sound → <em>Output</em> → your Multi-Output Device</li>
                <li>System Settings → Sound → <em>Input</em> → BlackHole 2ch</li>
                <li>Quit WhatsApp fully, then open it again</li>
              </ul>
            </li>
            <li>
              <strong>In CallPatch</strong>
              <ul>
                <li>Leave <em>Mac Multi-Output mode</em> checked</li>
                <li>Microphone = MacBook Pro Microphone (or headset)</li>
                <li>Start session → Play into call</li>
                <li>While music plays, Sound → Input (BlackHole) meter should move</li>
                <li>Mute in CallPatch when you want only the track heard</li>
                <li>Wear headphones — laptop speakers + mic = feedback</li>
              </ul>
            </li>
          </ol>

          <aside className="callout">
            If BlackHole’s Sound → Input meter moves but WhatsApp is silent: prove the pipe with
            QuickTime (New Audio Recording → BlackHole). On WhatsApp Web, set mic during the call
            via More (⋯). WhatsApp noise cancellation often strips music — try Chrome’s “Original
            Sound” extension, or use Zoom with Original Sound for musicians.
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
