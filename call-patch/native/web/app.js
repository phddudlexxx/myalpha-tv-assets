const $ = (id) => document.getElementById(id)

const micEl = $('mic')
const outEl = $('out')
const monitorEl = $('monitor')
const sessionBtn = $('sessionBtn')
const monitorBtn = $('monitorBtn')
const refreshBtn = $('refreshBtn')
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
    l.includes('galaxy') ||
    l.includes('headphones')
  )
}

function pickMic(devices) {
  const scored = devices.map((d) => {
    const l = d.name.toLowerCase()
    let score = 0
    if (l.includes('blackhole') || l.includes('multi-output')) score -= 100
    // Prefer Bluetooth / headset mics over the MacBook mic
    if (isBluetoothName(d.name)) score += 25
    if (l.includes('usb')) score += 10
    if (l.includes('microphone') && !l.includes('macbook') && !l.includes('built-in')) score += 6
    if (l.includes('macbook') || l.includes('built-in')) score += 2
    return { d, score }
  })
  scored.sort((a, b) => b.score - a.score)
  return scored[0]?.d?.id
}

function pickOut(devices) {
  const bh = devices.find((d) => d.name.toLowerCase().includes('blackhole'))
  if (bh) return bh.id
  const multi = devices.find((d) => d.name.toLowerCase().includes('multi'))
  return multi?.id ?? devices[0]?.id
}

function pickMonitor(devices, outId, micName) {
  const scored = devices
    .filter((d) => d.id !== outId)
    .map((d) => {
      const l = d.name.toLowerCase()
      let score = 0
      if (l.includes('blackhole') || l.includes('multi-output') || l.includes('aggregate')) score -= 100
      if (micName && isBluetoothName(micName) && d.name === micName) score += 30
      if (isBluetoothName(d.name)) score += 18
      if (l.includes('headphone') || l.includes('airpod') || l.includes('headset')) score += 10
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

async function refreshDevices() {
  const data = await api('/api/devices')
  const outId = pickOut(data.outputs)
  const micId = pickMic(data.inputs)
  fillSelect(micEl, data.inputs, micId)
  fillSelect(outEl, data.outputs, outId)
  const micName = data.inputs.find((d) => d.id === micId)?.name
  fillSelect(monitorEl, data.outputs, pickMonitor(data.outputs, outId, micName))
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
  refreshBtn.disabled = s.running
  playBtn.textContent = s.playing ? 'Pause' : 'Play into call'
  muteBtn.textContent = s.mic_muted ? 'Mic muted — music still on' : 'Mute my mic'
  if (s.running) wantMonitor = !!s.monitor_enabled
  monitorBtn.textContent = s.monitor_enabled
    ? 'Hearing call mix — on'
    : 'Hear what they hear'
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
    await refreshDevices()
    statusEl.textContent = 'Devices refreshed — pick your Bluetooth mic if needed'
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
      applyStatus(
        await api('/api/session/start', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            mic_id: Number(micEl.value),
            out_id: Number(outEl.value),
            monitor_id: Number(monitorEl.value),
            monitor_enabled: wantMonitor,
          }),
        }),
      )
      // Apply UI mic gain immediately
      await api('/api/mic-gain', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ value: Number(micVol.value) }),
      })
    }
  } catch (e) {
    alert(e.message)
  }
})

monitorBtn.addEventListener('click', async () => {
  try {
    applyStatus(await api('/api/monitor/toggle', { method: 'POST' }))
  } catch (e) {
    alert(e.message)
  }
})

micEl.addEventListener('change', () => {
  if (sessionBtn.textContent.includes('End')) return
  const micName = micEl.selectedOptions[0]?.textContent || ''
  const outId = Number(outEl.value)
  const opts = [...monitorEl.options].map((o) => ({ id: Number(o.value), name: o.textContent }))
  const pick = pickMonitor(opts, outId, micName)
  if (pick != null) monitorEl.value = String(pick)
  if (isBluetoothName(micName)) micVol.value = '4'
})

outEl.addEventListener('change', () => {
  if (sessionBtn.textContent.includes('End')) return
  const outId = Number(outEl.value)
  const micName = micEl.selectedOptions[0]?.textContent || ''
  const opts = [...monitorEl.options].map((o) => ({ id: Number(o.value), name: o.textContent }))
  const pick = pickMonitor(opts, outId, micName)
  if (pick != null) monitorEl.value = String(pick)
})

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
  applyStatus(await api('/api/mic/toggle', { method: 'POST' }))
})

musicVol.addEventListener('input', async () => {
  await api('/api/music-gain', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ value: Number(musicVol.value) }),
  })
})

micVol.addEventListener('input', async () => {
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

refreshDevices().then(poll)
setInterval(poll, 250)
