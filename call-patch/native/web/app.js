const $ = (id) => document.getElementById(id)
const STORE = 'callpatch.devices.v2'

const micEl = $('mic')
const outEl = $('out')
const monitorEl = $('monitor')
const sessionBtn = $('sessionBtn')
const monitorBtn = $('monitorBtn')
const refreshBtn = $('refreshBtn')
const quitBtn = $('quitBtn')
const fileEl = $('file')
const fileName = $('fileName')
const clock = $('clock')
const seek = $('seek')
const playBtn = $('playBtn')
const stopBtn = $('stopBtn')
const muteBtn = $('muteBtn')
const musicVol = $('musicVol')
const micVol = $('micVol')
const micMeter = $('micMeter')
const statusEl = $('status')
const muteHint = $('muteHint')

let seeking = false
let wantMonitor = true

function fmt(sec) {
  const s = Math.max(0, Math.floor(sec || 0))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

async function api(path, opts = {}) {
  const res = await fetch(path, opts)
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.error || res.statusText)
  return data
}

function loadPrefs() {
  try {
    return JSON.parse(localStorage.getItem(STORE) || '{}')
  } catch {
    return {}
  }
}

function savePrefs() {
  localStorage.setItem(
    STORE,
    JSON.stringify({
      micName: micEl.selectedOptions[0]?.textContent || '',
      outName: outEl.selectedOptions[0]?.textContent || '',
      monitorName: monitorEl.selectedOptions[0]?.textContent || '',
      wantMonitor,
      micGain: Number(micVol.value),
      musicGain: Number(musicVol.value),
    }),
  )
}

function isBluetoothName(name) {
  const l = (name || '').toLowerCase()
  return (
    l.includes('airpod') ||
    l.includes('bluetooth') ||
    l.includes('hands-free') ||
    l.includes('handsfree') ||
    l.includes('hfp') ||
    l.includes('headset') ||
    l.includes('wh-') ||
    l.includes('wf-') ||
    l.includes('buds') ||
    l.includes('bose') ||
    l.includes('sony') ||
    l.includes('jabra') ||
    l.includes('beats') ||
    l.includes('powerbeats') ||
    l.includes('galaxy') ||
    l.includes('headphones') ||
    l.includes('earphone')
  )
}

function pickByName(devices, name) {
  if (!name) return null
  const exact = devices.find((d) => d.name === name)
  if (exact) return exact.id
  const soft = devices.find((d) => d.name.toLowerCase().includes(name.toLowerCase()))
  return soft?.id ?? null
}

function pickMic(devices, prefs) {
  const bt = devices.find((d) => isBluetoothName(d.name) && !d.name.toLowerCase().includes('blackhole'))
  // When earphones are connected, use them as the mic (user request)
  if (bt) return bt.id
  const saved = pickByName(devices, prefs.micName)
  if (saved != null) return saved
  const scored = devices.map((d) => {
    const l = d.name.toLowerCase()
    let score = 0
    if (l.includes('blackhole') || l.includes('multi-output')) score -= 100
    if (l.includes('macbook') || l.includes('built-in')) score += 12
    if (l.includes('usb')) score += 7
    if (l.includes('microphone') && !l.includes('macbook')) score += 4
    return { d, score }
  })
  scored.sort((a, b) => b.score - a.score)
  return scored[0]?.d?.id
}

function pickOut(devices, prefs) {
  const saved = pickByName(devices, prefs.outName)
  if (saved != null && String(devices.find((d) => d.id === saved)?.name || '')
    .toLowerCase()
    .includes('blackhole')) {
    return saved
  }
  const bh = devices.find((d) => d.name.toLowerCase().includes('blackhole'))
  if (bh) return bh.id
  const multi = devices.find((d) => d.name.toLowerCase().includes('multi'))
  return multi?.id ?? devices[0]?.id
}

function pickMonitor(devices, outId, prefs, micName) {
  const saved = pickByName(
    devices.filter((d) => d.id !== outId),
    prefs.monitorName,
  )
  const bt = devices.find(
    (d) => d.id !== outId && isBluetoothName(d.name) && !d.name.toLowerCase().includes('blackhole'),
  )
  // Prefer live Bluetooth earphones for listen whenever they are connected
  if (bt) return bt.id
  if (saved != null) return saved
  const scored = devices
    .filter((d) => d.id !== outId)
    .map((d) => {
      const l = d.name.toLowerCase()
      let score = 0
      if (l.includes('blackhole') || l.includes('multi-output') || l.includes('aggregate')) score -= 100
      if (micName && isBluetoothName(micName) && d.name === micName) score += 25
      if (isBluetoothName(d.name)) score += 16
      if (l.includes('headphone') || l.includes('airpod') || l.includes('headset')) score += 12
      if (l.includes('macbook') || l.includes('speakers') || l.includes('built-in')) score += 3
      return { d, score }
    })
  scored.sort((a, b) => b.score - a.score)
  return scored[0]?.d?.id
}

function fillSelect(select, devices, selectedId) {
  select.innerHTML = ''
  for (const d of devices) {
    const opt = document.createElement('option')
    opt.value = String(d.id)
    opt.textContent = d.name
    select.appendChild(opt)
  }
  if (selectedId != null) select.value = String(selectedId)
}

async function refreshDevices({ rescan = false } = {}) {
  const prefs = loadPrefs()
  const data = await api(rescan ? '/api/devices?refresh=1' : '/api/devices')
  const outId = pickOut(data.outputs, prefs)
  const micId = pickMic(data.inputs, prefs)
  fillSelect(micEl, data.inputs, micId)
  fillSelect(outEl, data.outputs, outId)
  const micName = data.inputs.find((d) => d.id === Number(micEl.value))?.name
  fillSelect(monitorEl, data.outputs, pickMonitor(data.outputs, Number(outEl.value), prefs, micName))
  if (typeof prefs.micGain === 'number') micVol.value = String(prefs.micGain)
  if (typeof prefs.musicGain === 'number') musicVol.value = String(prefs.musicGain)
  if (typeof prefs.wantMonitor === 'boolean') wantMonitor = prefs.wantMonitor
  else wantMonitor = true
  savePrefs()
  return data
}

function applyStatus(s) {
  statusEl.textContent = s.status_text
  clock.textContent = `${fmt(s.position)} / ${fmt(s.duration)}`
  if (!seeking) {
    seek.max = String(s.duration || 0)
    seek.value = String(s.position || 0)
  }
  fileName.textContent = s.file_name || 'No file loaded'
  sessionBtn.textContent = s.running ? 'End session' : 'Start session'
  sessionBtn.classList.toggle('danger', s.running)
  sessionBtn.classList.toggle('primary', !s.running)
  playBtn.disabled = !s.running
  stopBtn.disabled = !s.running
  muteBtn.disabled = !s.running
  monitorBtn.disabled = !s.running
  playBtn.textContent = s.playing ? 'Pause' : 'Play into call'
  muteBtn.textContent = s.mic_muted ? 'Mic muted — music still on' : 'Mute my mic'
  muteBtn.classList.toggle('danger', !!s.mic_muted)
  muteBtn.classList.toggle('live', !s.mic_muted)
  if (muteHint) {
    muteHint.hidden = !(s.running && s.mic_muted)
  }
  if (s.running) wantMonitor = !!s.monitor_enabled
  monitorBtn.textContent = s.monitor_enabled ? 'Listening on earphones — on' : 'Listen on earphones'
  monitorBtn.classList.toggle('live', !!s.monitor_enabled)
  micEl.disabled = s.running
  outEl.disabled = s.running
  monitorEl.disabled = s.running
  const level = Math.max(0, Math.min(1, Number(s.mic_level) || 0))
  micMeter.style.width = `${Math.round(level * 100)}%`
  if (typeof s.mic_gain === 'number' && document.activeElement !== micVol) {
    micVol.value = String(s.mic_gain)
  }
}

async function poll() {
  try {
    applyStatus(await api('/api/status'))
  } catch (e) {
    statusEl.textContent = `Disconnected: ${e.message}`
  }
}

refreshBtn.addEventListener('click', async () => {
  try {
    statusEl.textContent = 'Rescanning audio devices (Bluetooth)…'
    const data = await refreshDevices({ rescan: true })
    applyStatus(await api('/api/status'))
    if (data.ended_session) {
      statusEl.textContent =
        'Session ended so devices could rescan. Pick Powerbeats for mic + listen, keep BlackHole as call output, then Start session'
    } else {
      statusEl.textContent =
        'Devices refreshed — pick Powerbeats for mic + listen, keep BlackHole as call output, then Start session'
    }
  } catch (e) {
    alert(e.message)
  }
})

sessionBtn.addEventListener('click', async () => {
  try {
    const s = await api('/api/status')
    if (s.running) {
      applyStatus(await api('/api/session/stop', { method: 'POST' }))
    } else {
      savePrefs()
      wantMonitor = true
      applyStatus(
        await api('/api/session/start', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            mic_id: Number(micEl.value),
            out_id: Number(outEl.value),
            monitor_id: Number(monitorEl.value),
            monitor_enabled: true,
            mic_gain: Number(micVol.value),
            music_gain: Number(musicVol.value),
          }),
        }),
      )
    }
  } catch (e) {
    alert(e.message)
  }
})

monitorBtn.addEventListener('click', async () => {
  try {
    const s = await api('/api/monitor/toggle', { method: 'POST' })
    wantMonitor = !!s.monitor_enabled
    savePrefs()
    applyStatus(s)
  } catch (e) {
    alert(e.message)
  }
})

quitBtn?.addEventListener('click', async () => {
  if (!confirm('Quit CallPatch completely? You can start it again from the Dock or Install.')) return
  try {
    statusEl.textContent = 'Quitting…'
    await api('/api/shutdown', { method: 'POST' })
  } catch {
    // Server may die before responding
  }
  statusEl.textContent = 'CallPatch quit. Close this tab.'
})

function syncMonitorPick() {
  if (sessionBtn.textContent.includes('End')) return
  const prefs = loadPrefs()
  const outId = Number(outEl.value)
  const micName = micEl.selectedOptions[0]?.textContent || ''
  const opts = [...monitorEl.options].map((o) => ({ id: Number(o.value), name: o.textContent }))
  const pick = pickMonitor(opts, outId, prefs, micName)
  if (pick != null) monitorEl.value = String(pick)
  savePrefs()
}

micEl.addEventListener('change', () => {
  // If user picks BT mic, also aim listen at the same earphones when possible
  syncMonitorPick()
  savePrefs()
})
outEl.addEventListener('change', syncMonitorPick)
monitorEl.addEventListener('change', savePrefs)

fileEl.addEventListener('change', async () => {
  const file = fileEl.files?.[0]
  if (!file) return
  const body = new FormData()
  body.append('file', file)
  try {
    statusEl.textContent = 'Loading file…'
    applyStatus(await api('/api/file', { method: 'POST', body }))
  } catch (e) {
    alert(e.message)
  } finally {
    fileEl.value = ''
  }
})

playBtn.addEventListener('click', async () => {
  try {
    applyStatus(await api('/api/play/toggle', { method: 'POST' }))
  } catch (e) {
    alert(e.message)
  }
})

stopBtn.addEventListener('click', async () => {
  applyStatus(await api('/api/play/stop', { method: 'POST' }))
})

muteBtn.addEventListener('click', async () => {
  try {
    applyStatus(await api('/api/mic/toggle', { method: 'POST' }))
  } catch (e) {
    alert(e.message)
  }
})

musicVol.addEventListener('input', async () => {
  savePrefs()
  await api('/api/music-gain', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ value: Number(musicVol.value) }),
  })
})

micVol.addEventListener('input', async () => {
  savePrefs()
  await api('/api/mic-gain', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ value: Number(micVol.value) }),
  })
})

seek.addEventListener('pointerdown', () => {
  seeking = true
})
seek.addEventListener('pointerup', async () => {
  seeking = false
  applyStatus(
    await api('/api/seek', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ seconds: Number(seek.value) }),
    }),
  )
})

refreshDevices({ rescan: true }).then(poll)
setInterval(poll, 250)
