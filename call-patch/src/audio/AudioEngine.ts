export type DeviceInfo = {
  deviceId: string
  label: string
}

export type EngineState = {
  running: boolean
  micMuted: boolean
  musicPlaying: boolean
  musicEnded: boolean
  musicName: string | null
  micLevel: number
  musicLevel: number
  outLevel: number
  position: number
  duration: number
  micTrackLabel: string | null
  micTrackLive: boolean
}

type Listener = (state: EngineState) => void

/**
 * Mixes microphone + music into one stream, then plays that mix to a chosen
 * output device (typically a virtual cable). WhatsApp should use the matching
 * virtual microphone so listeners hear the mix. Muting here only silences the
 * real mic — music keeps flowing to the call.
 */
export class AudioEngine {
  private ctx: AudioContext | null = null
  private micStream: MediaStream | null = null
  private micSource: MediaStreamAudioSourceNode | null = null
  private micGain: GainNode | null = null
  private musicGain: GainNode | null = null
  private masterGain: GainNode | null = null
  private monitorGain: GainNode | null = null
  private musicEl: HTMLAudioElement | null = null
  private musicSource: MediaElementAudioSourceNode | null = null
  private callDest: MediaStreamAudioDestinationNode | null = null
  private callAudio: HTMLAudioElement | null = null
  private micAnalyser: AnalyserNode | null = null
  private musicAnalyser: AnalyserNode | null = null
  private outAnalyser: AnalyserNode | null = null
  private raf = 0
  private listeners = new Set<Listener>()
  private musicObjectUrl: string | null = null

  private state: EngineState = {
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

  subscribe(fn: Listener): () => void {
    this.listeners.add(fn)
    fn(this.state)
    return () => this.listeners.delete(fn)
  }

  getState(): EngineState {
    return this.state
  }

  private emit(patch: Partial<EngineState>) {
    this.state = { ...this.state, ...patch }
    for (const fn of this.listeners) fn(this.state)
  }

  static async listInputs(): Promise<DeviceInfo[]> {
    const devices = await navigator.mediaDevices.enumerateDevices()
    return devices
      .filter((d) => d.kind === 'audioinput')
      .map((d) => ({
        deviceId: d.deviceId,
        label: d.label || `Microphone (${d.deviceId.slice(0, 6)})`,
      }))
  }

  static async listOutputs(): Promise<DeviceInfo[]> {
    const devices = await navigator.mediaDevices.enumerateDevices()
    return devices
      .filter((d) => d.kind === 'audiooutput')
      .map((d) => ({
        deviceId: d.deviceId,
        label: d.label || `Speaker (${d.deviceId.slice(0, 6)})`,
      }))
  }

  /** macOS/Safari often require this before setSinkId may target BlackHole. */
  static async pickOutputDevice(): Promise<DeviceInfo> {
    const mediaDevices = navigator.mediaDevices as MediaDevices & {
      selectAudioOutput?: () => Promise<MediaDeviceInfo>
    }
    if (typeof mediaDevices.selectAudioOutput !== 'function') {
      throw new Error(
        'This browser cannot pick a call output device. Use Safari 18.4+, Chrome, Edge, or Firefox.',
      )
    }
    const device = await mediaDevices.selectAudioOutput()
    return {
      deviceId: device.deviceId,
      label: device.label || `Speaker (${device.deviceId.slice(0, 6)})`,
    }
  }

  private async applyCallOutput(deviceId: string): Promise<void> {
    if (!this.callAudio) return
    if (!('setSinkId' in this.callAudio)) {
      throw new Error(
        'This browser cannot send CallPatch audio to BlackHole. Use Safari 18.4+, Chrome, Edge, or Firefox.',
      )
    }
    const audio = this.callAudio as HTMLAudioElement & {
      setSinkId: (id: string) => Promise<void>
      sinkId: string
    }
    await audio.setSinkId(deviceId)
    if (audio.sinkId && audio.sinkId !== deviceId) {
      throw new Error(
        'Could not lock output to BlackHole. Click “Allow BlackHole output”, choose BlackHole 2ch, then Start session again.',
      )
    }
  }

  async start(opts: {
    micDeviceId?: string
    /** When true, play mix to Mac system output (use with Multi-Output Device). */
    systemOutputMode: boolean
    callOutputId?: string
    monitor: boolean
  }): Promise<void> {
    await this.stop()

    if (!opts.systemOutputMode && !opts.callOutputId) {
      throw new Error('Choose BlackHole 2ch as call output, or enable Mac Multi-Output mode.')
    }

    const ctx = new AudioContext()
    this.ctx = ctx
    if (ctx.state === 'suspended') {
      await ctx.resume()
    }

    // Chromium/Arc: route the whole graph to a device when supported.
    const ctxWithSink = ctx as AudioContext & {
      setSinkId?: (id: string) => Promise<void>
      sinkId?: string
    }
    if (
      !opts.systemOutputMode &&
      opts.callOutputId &&
      typeof ctxWithSink.setSinkId === 'function'
    ) {
      try {
        await ctxWithSink.setSinkId(opts.callOutputId)
      } catch {
        /* fall through to HTMLAudioElement sink */
      }
    }

    // Prefer the chosen real mic. Fall back to ideal if exact fails on some Macs.
    const tryMic = async (deviceId?: string, exact = true) => {
      const audio: MediaTrackConstraints = {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
        channelCount: 1,
      }
      if (deviceId) {
        audio.deviceId = exact ? { exact: deviceId } : { ideal: deviceId }
      }
      return navigator.mediaDevices.getUserMedia({ audio, video: false })
    }

    try {
      this.micStream = await tryMic(opts.micDeviceId, true)
    } catch {
      this.micStream = await tryMic(opts.micDeviceId, false)
    }

    const micTrack = this.micStream.getAudioTracks()[0]
    if (micTrack) {
      micTrack.enabled = true
      try {
        await micTrack.applyConstraints({
          echoCancellation: true,
          autoGainControl: true,
        })
      } catch {
        /* some browsers reject late constraints */
      }
    }

    this.micSource = ctx.createMediaStreamSource(this.micStream)
    // Meter before mute so talking still moves MIC while muted.
    this.micAnalyser = ctx.createAnalyser()
    this.micGain = ctx.createGain()
    this.micGain.gain.value = this.state.micMuted ? 0 : 2.2

    this.musicGain = ctx.createGain()
    this.musicGain.gain.value = 0.85
    this.masterGain = ctx.createGain()
    this.masterGain.gain.value = 1
    this.monitorGain = ctx.createGain()
    this.monitorGain.gain.value = opts.monitor ? 0.35 : 0

    this.musicAnalyser = ctx.createAnalyser()
    this.outAnalyser = ctx.createAnalyser()
    for (const a of [this.micAnalyser, this.musicAnalyser, this.outAnalyser]) {
      a.fftSize = 1024
      a.smoothingTimeConstant = 0.5
    }

    // Graph: mic -> micAnalyser (meter) -> micGain (mute/boost) -> master
    //        music -> musicGain -> musicAnalyser -> master
    //        master -> outAnalyser -> system output and/or BlackHole via setSinkId
    this.micSource.connect(this.micAnalyser)
    this.micAnalyser.connect(this.micGain)
    this.micGain.connect(this.masterGain)

    this.musicGain.connect(this.musicAnalyser)
    this.musicAnalyser.connect(this.masterGain)

    this.masterGain.connect(this.outAnalyser)

    if (opts.systemOutputMode) {
      // Reliable Mac path: Mac Sound Output = Multi-Output (Headphones + BlackHole).
      // CallPatch plays to system output; BlackHole feeds WhatsApp.
      this.outAnalyser.connect(ctx.destination)
    } else {
      this.callDest = ctx.createMediaStreamDestination()
      this.callAudio = new Audio()
      this.callAudio.autoplay = true
      this.callAudio.muted = false
      this.callAudio.volume = 1
      this.callAudio.setAttribute('playsinline', 'true')
      this.callAudio.style.display = 'none'
      document.body.appendChild(this.callAudio)
      this.callAudio.srcObject = this.callDest.stream

      try {
        await this.applyCallOutput(opts.callOutputId!)
      } catch (err) {
        await this.stop()
        throw err instanceof Error
          ? err
          : new Error(
              'Could not send audio to BlackHole. Use Mac Multi-Output mode instead (recommended).',
            )
      }

      try {
        await this.callAudio.play()
      } catch {
        /* autoplay may need a gesture; start is already a gesture */
      }

      this.outAnalyser.connect(this.callDest)
      this.outAnalyser.connect(this.monitorGain)
      this.monitorGain.connect(ctx.destination)
    }

    if (this.musicEl && !this.musicSource) {
      this.attachMusicElement(this.musicEl)
    }

    const track = this.micStream.getAudioTracks()[0]
    this.emit({
      running: true,
      micTrackLabel: track?.label || null,
      micTrackLive: Boolean(track && track.readyState === 'live' && track.enabled),
    })
    this.tick()
  }

  private attachMusicElement(el: HTMLAudioElement) {
    if (!this.ctx || !this.musicGain) return
    if (this.musicSource) {
      try {
        this.musicSource.disconnect()
      } catch {
        /* already disconnected */
      }
    }
    this.musicSource = this.ctx.createMediaElementSource(el)
    this.musicSource.connect(this.musicGain)
  }

  async loadMusic(file: File): Promise<void> {
    if (this.musicObjectUrl) URL.revokeObjectURL(this.musicObjectUrl)
    this.musicObjectUrl = URL.createObjectURL(file)

    const el = new Audio()
    el.preload = 'auto'
    el.crossOrigin = 'anonymous'
    el.src = this.musicObjectUrl
    el.loop = false

    await new Promise<void>((resolve, reject) => {
      el.onloadedmetadata = () => resolve()
      el.onerror = () => reject(new Error('Could not load that audio file'))
    })

    el.onended = () => {
      this.emit({ musicPlaying: false, musicEnded: true, position: el.duration || 0 })
    }
    el.ontimeupdate = () => {
      this.emit({ position: el.currentTime, duration: el.duration || 0 })
    }

    // MediaElementSource can only be created once per element; rebuild if needed
    if (this.musicSource) {
      try {
        this.musicSource.disconnect()
      } catch {
        /* ignore */
      }
      this.musicSource = null
    }
    this.musicEl = el
    if (this.ctx && this.musicGain) {
      this.attachMusicElement(el)
    }

    this.emit({
      musicName: file.name,
      musicPlaying: false,
      musicEnded: false,
      position: 0,
      duration: el.duration || 0,
    })
  }

  async playMusic(): Promise<void> {
    if (!this.musicEl) throw new Error('Load an audio file first')
    if (!this.state.running) throw new Error('Start the patch session first')
    if (this.ctx?.state === 'suspended') await this.ctx.resume()
    if (this.state.musicEnded || this.musicEl.ended) {
      this.musicEl.currentTime = 0
    }
    await this.musicEl.play()
    this.emit({ musicPlaying: true, musicEnded: false })
  }

  pauseMusic(): void {
    this.musicEl?.pause()
    this.emit({ musicPlaying: false })
  }

  stopMusic(): void {
    if (!this.musicEl) return
    this.musicEl.pause()
    this.musicEl.currentTime = 0
    this.emit({ musicPlaying: false, musicEnded: false, position: 0 })
  }

  seekMusic(seconds: number): void {
    if (!this.musicEl || !Number.isFinite(seconds)) return
    this.musicEl.currentTime = Math.max(0, Math.min(seconds, this.musicEl.duration || seconds))
    this.emit({ position: this.musicEl.currentTime })
  }

  setMicMuted(muted: boolean): void {
    // Unmuted boost helps quiet MacBook mics reach WhatsApp via BlackHole.
    if (this.micGain && this.ctx) {
      this.micGain.gain.setTargetAtTime(muted ? 0 : 2.2, this.ctx.currentTime, 0.02)
    }
    this.emit({ micMuted: muted })
  }

  /**
   * Plays a short tone into the call mix and listens on BlackHole input.
   * Proves whether Safari/Chrome is actually reaching BlackHole (WhatsApp's path).
   */
  async testBlackHolePath(): Promise<{ ok: boolean; level: number; detail: string }> {
    if (!this.ctx || !this.musicGain || !this.state.running) {
      throw new Error('Start a session first, then run the BlackHole test.')
    }
    if (this.ctx.state === 'suspended') await this.ctx.resume()

    const inputs = await AudioEngine.listInputs()
    const blackHoleIn = inputs.find((d) => {
      const l = d.label.toLowerCase()
      return l.includes('blackhole') || l.includes('black hole')
    })
    if (!blackHoleIn) {
      return {
        ok: false,
        level: 0,
        detail: 'BlackHole not found as an input device. Reinstall BlackHole 2ch.',
      }
    }

    const osc = this.ctx.createOscillator()
    const gain = this.ctx.createGain()
    osc.frequency.value = 880
    gain.gain.value = 0.35
    osc.connect(gain)
    gain.connect(this.musicGain)
    osc.start()

    let probe: MediaStream | null = null
    try {
      probe = await navigator.mediaDevices.getUserMedia({
        audio: {
          deviceId: { exact: blackHoleIn.deviceId },
          echoCancellation: false,
          noiseSuppression: false,
          autoGainControl: false,
        },
        video: false,
      })
      const probeCtx = new AudioContext()
      await probeCtx.resume()
      const src = probeCtx.createMediaStreamSource(probe)
      const analyser = probeCtx.createAnalyser()
      analyser.fftSize = 1024
      src.connect(analyser)
      await new Promise((r) => setTimeout(r, 350))
      const data = new Uint8Array(analyser.fftSize)
      analyser.getByteTimeDomainData(data)
      let sum = 0
      for (let i = 0; i < data.length; i++) {
        const v = (data[i]! - 128) / 128
        sum += v * v
      }
      const level = Math.min(1, Math.sqrt(sum / data.length) * 8)
      src.disconnect()
      await probeCtx.close()

      if (level < 0.05) {
        return {
          ok: false,
          level,
          detail:
            'Tone did not reach BlackHole. Click Allow BlackHole output, choose BlackHole 2ch, End session, Start session, test again.',
        }
      }
      return {
        ok: true,
        level,
        detail: `BlackHole is receiving CallPatch audio (${Math.round(level * 100)}%). WhatsApp can hear this path.`,
      }
    } finally {
      try {
        osc.stop()
        osc.disconnect()
        gain.disconnect()
      } catch {
        /* ignore */
      }
      probe?.getTracks().forEach((t) => t.stop())
    }
  }

  setMusicVolume(value: number): void {
    const v = Math.max(0, Math.min(1, value))
    if (this.musicGain && this.ctx) {
      this.musicGain.gain.setTargetAtTime(v, this.ctx.currentTime, 0.02)
    }
  }

  setMasterVolume(value: number): void {
    const v = Math.max(0, Math.min(1.5, value))
    if (this.masterGain && this.ctx) {
      this.masterGain.gain.setTargetAtTime(v, this.ctx.currentTime, 0.02)
    }
  }

  setMonitor(enabled: boolean): void {
    if (this.monitorGain && this.ctx) {
      this.monitorGain.gain.setTargetAtTime(enabled ? 0.35 : 0, this.ctx.currentTime, 0.02)
    }
  }

  async setCallOutput(deviceId: string): Promise<void> {
    await this.applyCallOutput(deviceId)
  }

  private levelFrom(analyser: AnalyserNode | null): number {
    if (!analyser) return 0
    const data = new Uint8Array(analyser.fftSize)
    analyser.getByteTimeDomainData(data)
    let sum = 0
    for (let i = 0; i < data.length; i++) {
      const v = (data[i]! - 128) / 128
      sum += v * v
    }
    // Slightly more sensitive so quiet MacBook mics still move the meter.
    return Math.min(1, Math.sqrt(sum / data.length) * 6)
  }

  private tick = () => {
    if (this.ctx?.state === 'suspended') {
      void this.ctx.resume()
    }
    const track = this.micStream?.getAudioTracks()[0]
    this.emit({
      micLevel: this.levelFrom(this.micAnalyser),
      musicLevel: this.levelFrom(this.musicAnalyser),
      outLevel: this.levelFrom(this.outAnalyser),
      micTrackLabel: track?.label || this.state.micTrackLabel,
      micTrackLive: Boolean(track && track.readyState === 'live' && track.enabled && !this.state.micMuted),
    })
    this.raf = requestAnimationFrame(this.tick)
  }

  async stop(): Promise<void> {
    cancelAnimationFrame(this.raf)
    this.musicEl?.pause()
    this.callAudio?.pause()
    if (this.callAudio) {
      this.callAudio.srcObject = null
      this.callAudio.remove()
    }

    this.micStream?.getTracks().forEach((t) => t.stop())
    this.micStream = null

    try {
      this.micSource?.disconnect()
      this.micGain?.disconnect()
      this.musicSource?.disconnect()
      this.musicGain?.disconnect()
      this.masterGain?.disconnect()
      this.monitorGain?.disconnect()
      this.micAnalyser?.disconnect()
      this.musicAnalyser?.disconnect()
      this.outAnalyser?.disconnect()
      this.callDest?.disconnect()
    } catch {
      /* ignore */
    }

    this.micSource = null
    this.micGain = null
    this.musicSource = null
    this.musicGain = null
    this.masterGain = null
    this.monitorGain = null
    this.micAnalyser = null
    this.musicAnalyser = null
    this.outAnalyser = null
    this.callDest = null
    this.callAudio = null

    // Keep musicEl so reload isn't required after stop/start, but MediaElementSource
    // cannot be recreated on the same element — drop it so a new session can attach.
    if (this.musicEl && this.musicObjectUrl) {
      const src = this.musicObjectUrl
      const name = this.state.musicName
      const pos = this.musicEl.currentTime
      const dur = this.musicEl.duration || 0
      this.musicEl = new Audio()
      this.musicEl.preload = 'auto'
      this.musicEl.src = src
      this.musicEl.currentTime = pos
      this.musicEl.onended = () => {
        this.emit({ musicPlaying: false, musicEnded: true, position: this.musicEl?.duration || 0 })
      }
      this.musicEl.ontimeupdate = () => {
        if (!this.musicEl) return
        this.emit({ position: this.musicEl.currentTime, duration: this.musicEl.duration || 0 })
      }
      this.emit({ musicName: name, position: pos, duration: dur, musicPlaying: false })
    }

    await this.ctx?.close().catch(() => undefined)
    this.ctx = null
    this.emit({
      running: false,
      musicPlaying: false,
      micLevel: 0,
      musicLevel: 0,
      outLevel: 0,
      micTrackLabel: null,
      micTrackLive: false,
    })
  }

  dispose(): void {
    void this.stop()
    if (this.musicObjectUrl) URL.revokeObjectURL(this.musicObjectUrl)
    this.musicObjectUrl = null
    this.musicEl = null
    this.listeners.clear()
  }
}
