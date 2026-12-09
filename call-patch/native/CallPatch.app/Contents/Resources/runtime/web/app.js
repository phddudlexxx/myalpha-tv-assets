const $ = (id) => document.getElementById(id)

const micEl = $('mic')
const outEl = $('out')
const monitorEl = $('monitor')
const sessionBtn = $('sessionBtn')
const monitorBtn = $('monitorBtn')
const fileEl = $('file')
const fileName = $('fileName')
const clock = $('clock')
const seek = $('seek')
const playBtn = $('playBtn')
const stopBtn = $('stopBtn')
const muteBtn = $('muteBtn')
const musicVol = $('musicVol')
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

function pickMic(devices) {
  const scored = devices.map((d) => {
    const l = d.name.toLowerCase()
    let score = 0
    if (l.includes('blackhole')) score -= 100
    if (l.includes('macbook') || l.includes('built-in')) score += 5
    if (l.includes('microphone') || l.includes('headset') || l.includes('usb')) score += 3
    return { d, score }
  })
  scored.sort((a, b) => b.score - a.score)
  return scored[0]?.d?.id
}

function pickOut(devices) {
  // Prefer BlackHole so WhatsApp gets a clean virtual mic; headphones are the monitor.
  const bh = devices.find((d) => d.name.toLowerCase().includes('blackhole'))
  if (bh) return bh.id
  const multi = devices.find((d) => d.name.toLowerCase().includes('multi'))
  return multi?.id ?? devices[0]?.id
}

function pickMonitor(devices, outId) {
  const scored = devices
    .filter((d) => d.id !== outId)
    .map((d) => {
      const l = d.name.toLowerCase()
      let score = 0
      if (l.includes('blackhole') || l.includes('multi-output') || l.includes('aggregate')) score -= 100
      if (l.includes('headphone') || l.includes('airpod') || l.includes('headset')) score += 8
      if (l.includes('macbook') || l.includes('speakers') || l.includes('built-in')) score += 4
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
  fillSelect(micEl, data.inputs, pickMic(data.inputs))
  fillSelect(outEl, data.outputs, outId)
  fillSelect(monitorEl, data.outputs, pickMonitor(data.outputs, outId))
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
  if (s.running) wantMonitor = !!s.monitor_enabled
  monitorBtn.textContent = s.monitor_enabled
    ? 'Hearing call mix — on'
    : 'Hear what they hear'
  monitorBtn.classList.toggle('live', !!s.monitor_enabled)
  micEl.disabled = s.running
  outEl.disabled = s.running
  monitorEl.disabled = s.running
}

async function poll() {
  try {
    applyStatus(await api('/api/status'))
  } catch (e) {
    statusEl.textContent = `Disconnected: ${e.message}`
  }
}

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

outEl.addEventListener('change', () => {
  // Re-pick headphones when call output changes (before session starts).
  if (sessionBtn.textContent.includes('End')) return
  const outId = Number(outEl.value)
  const opts = [...monitorEl.options].map((o) => ({ id: Number(o.value), name: o.textContent }))
  const pick = pickMonitor(opts, outId)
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
