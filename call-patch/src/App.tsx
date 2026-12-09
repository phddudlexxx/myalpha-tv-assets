import { useEffect, useRef, useState } from 'react'
import { AudioEngine, type DeviceInfo, type EngineState } from './audio/AudioEngine'
import { LevelMeter } from './components/LevelMeter'
import { SetupGuide } from './components/SetupGuide'
import './App.css'

function formatTime(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) return '0:00'
  const m = Math.floor(seconds / 60)
  const s = Math.floor(seconds % 60)
  return `${m}:${s.toString().padStart(2, '0')}`
}

function looksLikeBlackHole(label: string): boolean {
  const l = label.toLowerCase()
  return l.includes('blackhole') || l.includes('black hole')
}

function looksLikeVirtualCable(label: string): boolean {
  const l = label.toLowerCase()
  return (
    looksLikeBlackHole(label) ||
    l.includes('cable') ||
    l.includes('vb-audio') ||
    l.includes('virt') ||
    l.includes('null') ||
    l.includes('monitor of')
  )
}

const idleState: EngineState = {
  running: false,
  micMuted: false,
  musicPlaying: false,
  musicEnded: false,
  musicName: null,
  micLevel: 0,
  musicLevel: 0,
  outLevel: 0,
  position: 0,
  duration: 0,
  micTrackLabel: null,
  micTrackLive: false,
}

export default function App() {
  const engineRef = useRef<AudioEngine | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)

  const [inputs, setInputs] = useState<DeviceInfo[]>([])
  const [outputs, setOutputs] = useState<DeviceInfo[]>([])
  const [micId, setMicId] = useState('')
  const [outId, setOutId] = useState('')
  const [monitor, setMonitor] = useState(false)
  /** Recommended on Mac: play to system output via Multi-Output (Headphones + BlackHole). */
  const [systemOutputMode, setSystemOutputMode] = useState(true)
  const [musicVol, setMusicVol] = useState(0.85)
  const [masterVol, setMasterVol] = useState(1)
  const [guideOpen, setGuideOpen] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [info, setInfo] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [state, setState] = useState<EngineState>(idleState)
  const [ready, setReady] = useState(false)

  useEffect(() => {
    const engine = new AudioEngine()
    engineRef.current = engine
    const unsub = engine.subscribe(setState)
    setReady(true)
    return () => {
      unsub()
      engine.dispose()
      engineRef.current = null
    }
  }, [])

  useEffect(() => {
    engineRef.current?.setMusicVolume(musicVol)
  }, [musicVol, ready])

  useEffect(() => {
    engineRef.current?.setMasterVolume(masterVol)
  }, [masterVol, ready])

  useEffect(() => {
    engineRef.current?.setMonitor(monitor)
  }, [monitor, ready])

  async function refreshDevices() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      stream.getTracks().forEach((t) => t.stop())
    } catch {
      /* labels may stay generic until granted */
    }
    const [ins, outs] = await Promise.all([AudioEngine.listInputs(), AudioEngine.listOutputs()])
    setInputs(ins)
    setOutputs(outs)
    setMicId((prev) => {
      const stillOk =
        prev &&
        ins.some((d) => d.deviceId === prev && !looksLikeVirtualCable(d.label))
      if (stillOk) return prev
      const realMic = ins.find((d) => !looksLikeVirtualCable(d.label))
      return realMic?.deviceId || ''
    })
    setOutId((prev) => {
      if (prev) {
        const stillThere = outs.some((d) => d.deviceId === prev)
        if (stillThere) return prev
      }
      const blackHole = outs.find((d) => looksLikeBlackHole(d.label))
      const virtual = outs.find((d) => looksLikeVirtualCable(d.label))
      return blackHole?.deviceId || virtual?.deviceId || outs[0]?.deviceId || ''
    })
  }

  useEffect(() => {
    void refreshDevices()
    const onChange = () => void refreshDevices()
    navigator.mediaDevices?.addEventListener?.('devicechange', onChange)
    return () => navigator.mediaDevices?.removeEventListener?.('devicechange', onChange)
  }, [])

  async function startSession() {
    const engine = engineRef.current
    if (!engine) return
    setError(null)

    const micLabel = inputs.find((d) => d.deviceId === micId)?.label || ''
    if (!micId || looksLikeVirtualCable(micLabel)) {
      setError(
        'Your microphone must be MacBook Pro Microphone (or a headset) — not BlackHole. BlackHole is only for Call output.',
      )
      return
    }
    if (!systemOutputMode && micId && outId && micId === outId) {
      setError('Mic and call output cannot be the same device. That creates a feedback loop.')
      return
    }

    setBusy(true)
    try {
      await engine.start({
        micDeviceId: micId || undefined,
        systemOutputMode,
        callOutputId: systemOutputMode ? undefined : outId || undefined,
        monitor: systemOutputMode ? false : monitor,
      })
      engine.setMusicVolume(musicVol)
      engine.setMasterVolume(masterVol)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not start audio session')
    } finally {
      setBusy(false)
    }
  }

  async function stopSession() {
    setBusy(true)
    try {
      await engineRef.current?.stop()
    } finally {
      setBusy(false)
    }
  }

  async function onFile(file: File | undefined) {
    if (!file || !engineRef.current) return
    setError(null)
    try {
      await engineRef.current.loadMusic(file)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not load audio')
    }
  }

  async function togglePlay() {
    const engine = engineRef.current
    if (!engine) return
    setError(null)
    try {
      if (state.musicPlaying) engine.pauseMusic()
      else await engine.playMusic()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Playback failed')
    }
  }

  async function onOutputChange(id: string) {
    setOutId(id)
    if (state.running) {
      try {
        await engineRef.current?.setCallOutput(id)
        setError(null)
      } catch (e) {
        setError(e instanceof Error ? e.message : 'Could not switch output')
      }
    }
  }

  async function allowBlackHoleOutput() {
    setError(null)
    setInfo(null)
    try {
      const device = await AudioEngine.pickOutputDevice()
      setOutId(device.deviceId)
      setOutputs((prev) => {
        if (prev.some((d) => d.deviceId === device.deviceId)) return prev
        return [...prev, device]
      })
      if (state.running) {
        await engineRef.current?.setCallOutput(device.deviceId)
      }
      if (!looksLikeBlackHole(device.label) && !looksLikeVirtualCable(device.label)) {
        setError(`Picked “${device.label}”. Choose BlackHole 2ch in that dialog so WhatsApp can hear the mix.`)
      } else {
        setInfo(`Output locked to ${device.label}. Start session, then run Test BlackHole.`)
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not authorize call output')
    }
  }

  async function testBlackHole() {
    setError(null)
    setInfo(null)
    setBusy(true)
    try {
      const result = await engineRef.current?.testBlackHolePath()
      if (!result) return
      if (result.ok) setInfo(result.detail)
      else setError(result.detail)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'BlackHole test failed')
    } finally {
      setBusy(false)
    }
  }

  const selectedOut = outputs.find((d) => d.deviceId === outId)
  const selectedMic = inputs.find((d) => d.deviceId === micId)
  const blackHoleFound = outputs.some((d) => looksLikeBlackHole(d.label))
  const blackHoleSelected = selectedOut ? looksLikeBlackHole(selectedOut.label) : false
  const micIsVirtual = selectedMic ? looksLikeVirtualCable(selectedMic.label) : false
  const realMics = inputs.filter((d) => !looksLikeVirtualCable(d.label))
  const virtualMics = inputs.filter((d) => looksLikeVirtualCable(d.label))

  return (
    <div className="app">
      <div className="atmosphere" aria-hidden />

      <header className="hero">
        <p className="brand">CallPatch</p>
        <h1>Send audio into your WhatsApp cell meeting</h1>
        <p className="tagline">
          Built for WhatsApp Desktop on Mac. Play worship or a message to everyone. Mute your mic
          here — the track still reaches your listeners.
        </p>
        <div className="hero__actions">
          {!state.running ? (
            <button type="button" className="btn btn--primary" disabled={busy || !ready} onClick={() => void startSession()}>
              Start session
            </button>
          ) : (
            <button type="button" className="btn btn--danger" disabled={busy} onClick={() => void stopSession()}>
              End session
            </button>
          )}
          <button type="button" className="btn btn--ghost" onClick={() => setGuideOpen(true)}>
            Mac setup guide
          </button>
        </div>
      </header>

      <p className="mac-strip">
        {blackHoleFound ? (
          <>
            <strong>Working Mac path:</strong> Audio MIDI Setup → Multi-Output Device (Headphones +
            BlackHole). Sound → <em>Output</em> = that Multi-Output. Sound → <em>Input</em> =
            BlackHole. In CallPatch leave <em>Mac Multi-Output mode</em> on, then Play into call.
          </>
        ) : (
          <>
            <strong>First step on Mac:</strong> install{' '}
            <a href="https://existential.audio/blackhole/" target="_blank" rel="noreferrer">
              BlackHole 2ch
            </a>
            , then create a Multi-Output Device with your headphones + BlackHole.
          </>
        )}
      </p>

      <main className="console">
        <section className="panel devices">
          <h2>Route audio</h2>
          <p className="panel__hint">
            Mic + music mix goes to your Mac sound output. With a Multi-Output Device that includes
            BlackHole, WhatsApp (Sound → Input = BlackHole) hears the mix.
          </p>

          <label className="check">
            <input
              type="checkbox"
              checked={systemOutputMode}
              disabled={state.running}
              onChange={(e) => setSystemOutputMode(e.target.checked)}
            />
            <span>Mac Multi-Output mode (recommended — fixes “nothing in the call”)</span>
          </label>

          {systemOutputMode && (
            <p className="ok">
              1) Spotlight → Audio MIDI Setup → + → Create Multi-Output Device → tick Headphones and
              BlackHole 2ch. 2) Sound → Output = that Multi-Output. 3) Sound → Input = BlackHole. 4)
              Quit/reopen WhatsApp. Use headphones to avoid feedback.
            </p>
          )}

          <label className="field">
            <span>Your microphone (real mic only)</span>
            <select
              value={micId}
              onChange={(e) => setMicId(e.target.value)}
              disabled={state.running}
            >
              {realMics.length === 0 && <option value="">No real microphones found</option>}
              {realMics.map((d) => (
                <option key={d.deviceId} value={d.deviceId}>
                  {d.label}
                </option>
              ))}
              {virtualMics.map((d) => (
                <option key={d.deviceId} value={d.deviceId} disabled>
                  {d.label} · do not use as mic
                </option>
              ))}
            </select>
          </label>

          {micIsVirtual && (
            <p className="warn">
              Stop — microphone is still BlackHole. Change it to MacBook Pro Microphone, End
              session, then Start session again. Mute and music will not work on WhatsApp until you
              fix this.
            </p>
          )}

          {!systemOutputMode && (
            <>
              <label className="field">
                <span>Call output (BlackHole)</span>
                <select value={outId} onChange={(e) => void onOutputChange(e.target.value)}>
                  {outputs.length === 0 && <option value="">No outputs found</option>}
                  {outputs.map((d) => (
                    <option key={d.deviceId} value={d.deviceId}>
                      {d.label}
                      {looksLikeBlackHole(d.label)
                        ? ' · use this'
                        : looksLikeVirtualCable(d.label)
                          ? ' · virtual'
                          : ''}
                    </option>
                  ))}
                </select>
              </label>

              {blackHoleSelected ? (
                <p className="ok">
                  Direct BlackHole output selected. If the call stays silent, switch back to Mac
                  Multi-Output mode.
                </p>
              ) : outputs.length > 0 ? (
                <p className="warn">
                  {blackHoleFound
                    ? 'Select BlackHole 2ch, or use Mac Multi-Output mode instead.'
                    : 'BlackHole not found. Install BlackHole 2ch, then Refresh devices.'}
                </p>
              ) : null}

              <div className="device-actions">
                <button
                  type="button"
                  className="btn btn--secondary btn--small"
                  onClick={() => void allowBlackHoleOutput()}
                >
                  Allow BlackHole output
                </button>
                <button
                  type="button"
                  className="btn btn--ghost btn--small"
                  disabled={!state.running || busy}
                  onClick={() => void testBlackHole()}
                >
                  Test BlackHole
                </button>
              </div>

              <label className="check">
                <input
                  type="checkbox"
                  checked={monitor}
                  onChange={(e) => setMonitor(e.target.checked)}
                />
                <span>Monitor mix (headphones only — speakers cause feedback)</span>
              </label>

              {monitor && (
                <p className="warn">
                  Monitor is on. Use headphones. Laptop speakers + open mic causes feedback when the
                  call ends.
                </p>
              )}
            </>
          )}

          <div className="device-actions">
            <button type="button" className="btn btn--ghost btn--small" onClick={() => void refreshDevices()}>
              Refresh devices
            </button>
          </div>
        </section>

        <section className="panel transport">
          <h2>Meeting audio</h2>

          <div className="file-row">
            <button
              type="button"
              className="btn btn--secondary"
              onClick={() => fileRef.current?.click()}
            >
              {state.musicName ? 'Change file' : 'Load audio file'}
            </button>
            <input
              ref={fileRef}
              type="file"
              accept="audio/*,.mp3,.wav,.m4a,.ogg,.aac,.flac"
              hidden
              onChange={(e) => void onFile(e.target.files?.[0])}
            />
            <p className="file-name">{state.musicName ?? 'No file loaded yet'}</p>
          </div>

          <div className="transport__controls">
            <button
              type="button"
              className="btn btn--primary"
              disabled={!state.running || !state.musicName}
              onClick={() => void togglePlay()}
            >
              {state.musicPlaying ? 'Pause' : 'Play into call'}
            </button>
            <button
              type="button"
              className="btn btn--ghost"
              disabled={!state.musicName}
              onClick={() => engineRef.current?.stopMusic()}
            >
              Stop
            </button>
            <button
              type="button"
              className={`btn mic-btn ${state.micMuted ? 'mic-btn--muted' : ''}`}
              disabled={!state.running}
              onClick={() => engineRef.current?.setMicMuted(!state.micMuted)}
            >
              {state.micMuted ? 'Mic muted — music still on' : 'Mute my mic'}
            </button>
          </div>

          <label className="seek">
            <span>
              {formatTime(state.position)} / {formatTime(state.duration)}
            </span>
            <input
              type="range"
              min={0}
              max={state.duration || 0}
              step={0.1}
              value={state.position}
              disabled={!state.musicName}
              onChange={(e) => engineRef.current?.seekMusic(Number(e.target.value))}
            />
          </label>

          <div className="volumes">
            <label className="field">
              <span>Music level</span>
              <input
                type="range"
                min={0}
                max={1}
                step={0.01}
                value={musicVol}
                onChange={(e) => setMusicVol(Number(e.target.value))}
              />
            </label>
            <label className="field">
              <span>Master to call</span>
              <input
                type="range"
                min={0}
                max={1.5}
                step={0.01}
                value={masterVol}
                onChange={(e) => setMasterVol(Number(e.target.value))}
              />
            </label>
          </div>

          <div className="meters">
            <LevelMeter label="Mic" level={state.micLevel} muted={state.micMuted} />
            <LevelMeter label="Music" level={state.musicLevel} />
            <LevelMeter label="To call" level={state.outLevel} />
          </div>

          {state.running && (
            <p className="status status--live">
              Session live
              {state.micMuted
                ? ' · your mic is muted in CallPatch'
                : state.micTrackLive
                  ? ` · mic open (${state.micTrackLabel || 'microphone'})`
                  : ' · mic track not live'}
              {state.musicPlaying ? ' · music playing to call' : ''}
            </p>
          )}
          {state.running && state.micMuted && (
            <p className="warn">
              Mic is muted in CallPatch (MIC meter can still move when you talk). Click the mute
              button again to unmute before expecting your voice on the call.
            </p>
          )}
          {state.running && !state.micMuted && !state.musicPlaying && state.micLevel < 0.04 && (
            <p className="warn">
              Mic looks silent while you’re not playing music. Talk closer to the MacBook mic, or raise
              Input volume under Sound → Input → MacBook Pro Microphone (then switch Input back to
              BlackHole).
            </p>
          )}
          {state.running && state.musicPlaying && (
            <p className="ok">
              If Sound → Input (BlackHole) is moving but WhatsApp is still silent: fully quit WhatsApp
              (WhatsApp → Quit), reopen it, start a new call, and in the call window open mic/device
              settings if shown. WhatsApp Desktop often ignores BlackHole until relaunched. WhatsApp
              Web can also pick BlackHole as the mic in the call.
            </p>
          )}
          {info && <p className="status status--live">{info}</p>}
          {error && <p className="status status--error">{error}</p>}
        </section>
      </main>

      <footer className="foot">
        <p>
          Mute in CallPatch, not in WhatsApp, when you want silence from yourself while the track
          keeps going.
        </p>
      </footer>

      <SetupGuide
        open={guideOpen}
        onClose={() => setGuideOpen(false)}
        blackHoleFound={blackHoleFound}
      />
    </div>
  )
}
