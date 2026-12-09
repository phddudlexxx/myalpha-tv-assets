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
            WhatsApp Desktop on Mac cannot play a file into the call by itself. CallPatch mixes your
            mic and music, then sends that mix into <strong>BlackHole</strong>. WhatsApp listens to
            BlackHole as its microphone.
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
              <strong>In CallPatch (any browser on your Mac)</strong>
              <ul>
                <li>Your microphone = built-in or headset mic</li>
                <li>Call output = <em>BlackHole 2ch</em></li>
                <li>Turn Monitor on and wear headphones so the room mic does not pick up the music</li>
              </ul>
            </li>
            <li>
              <strong>In WhatsApp Desktop</strong>
              <ul>
                <li>WhatsApp → Settings → Audio (or Voice &amp; video)</li>
                <li>Microphone = <em>BlackHole 2ch</em></li>
                <li>Speaker = your headphones / Mac speakers (not BlackHole)</li>
                <li>
                  Leave WhatsApp’s mute <em>off</em> while music plays. Mute yourself with CallPatch’s
                  “Mute my mic” so the track still goes through.
                </li>
              </ul>
            </li>
            <li>
              <strong>Meeting flow (file in CallPatch)</strong>
              <ul>
                <li>Join the WhatsApp call on Desktop</li>
                <li>Start session → load audio → Play into call</li>
                <li>Mute mic in CallPatch when only the track should be heard</li>
                <li>Unmute in CallPatch when you need to speak</li>
              </ul>
            </li>
            <li>
              <strong>Or play from VLC / another app</strong>
              <ul>
                <li>In CallPatch: Start session with output = BlackHole (no need to load a file)</li>
                <li>
                  In VLC: Audio → Audio Device → <em>BlackHole 2ch</em> (so VLC feeds the call)
                </li>
                <li>
                  To hear VLC yourself: open <em>Audio MIDI Setup</em> → create a Multi-Output Device
                  with your headphones <em>and</em> BlackHole, then set VLC (or Mac sound output) to
                  that Multi-Output
                </li>
                <li>
                  Mute with CallPatch’s mic mute when you want only VLC heard; keep WhatsApp unmuted
                </li>
              </ul>
            </li>
          </ol>

          <aside className="callout">
            CallPatch runs in whatever browser you already use. Safari 18.4+ can select BlackHole as
            output; older Safari may not. WhatsApp Desktop does not need that browser — only
            CallPatch does.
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
