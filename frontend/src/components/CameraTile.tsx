import { Camera, Circle, Maximize2, Radio } from 'lucide-react'
import { useState } from 'react'
import { api, apiUrl } from '../api'
import { snapshotDataUrl } from '../demo/store'
import type { Camera as CameraType } from '../types'
import { isDemoMedia, LiveView } from './AuthMedia'
import { PtzPad } from './PtzPad'

export function CameraTile({ camera, onChanged }: { camera: CameraType; onChanged?: () => void }) {
  const [full, setFull] = useState(false)
  const [busy, setBusy] = useState(false)
  const [streamKey, setStreamKey] = useState(0)

  const snapshot = () => {
    if (isDemoMedia(camera.snapshot_url)) {
      const win = window.open()
      if (win) win.document.write(`<img src="${snapshotDataUrl(camera.id)}" alt="snapshot" style="width:100%;background:#000" />`)
      return
    }
    window.open(`${apiUrl(camera.snapshot_url)}?t=${Date.now()}`, '_blank')
  }

  const record = async () => {
    setBusy(true)
    try {
      await api.record(camera.id)
      onChanged?.()
    } finally {
      setBusy(false)
    }
  }

  const body = (
    <div className={`relative overflow-hidden rounded-lg border border-[#262e38] bg-black ${full ? 'h-full' : ''}`}>
      <div key={streamKey} className="relative">
        <LiveView
          cameraId={camera.id}
          streamUrl={isDemoMedia(camera.stream_url) ? camera.stream_url : apiUrl(camera.stream_url)}
          snapshotUrl={isDemoMedia(camera.snapshot_url) ? camera.snapshot_url : apiUrl(camera.snapshot_url)}
          name={camera.name}
          onError={() => setTimeout(() => setStreamKey((n) => n + 1), 1500)}
        />
      </div>
      <div className="absolute left-2 top-2 flex flex-wrap gap-1">
        <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${camera.online ? 'bg-[#143325] text-[#3ecf8e]' : 'bg-[#3a1717] text-[#e24b4b]'}`}>
          {camera.online ? 'Online' : 'Offline'}
        </span>
        {camera.battery_percent != null && (
          <span className="rounded bg-black/70 px-1.5 py-0.5 text-[10px] text-white">Battery {camera.battery_percent}%</span>
        )}
        {camera.signal_percent != null && (
          <span className="rounded bg-black/70 px-1.5 py-0.5 text-[10px] text-white">Signal {camera.signal_percent}%</span>
        )}
        <span className="rounded bg-black/70 px-1.5 py-0.5 text-[10px] text-white">{camera.model}</span>
        {camera.adapter_type === 'demo' && (
          <span className="rounded bg-[#2a2110] px-1.5 py-0.5 text-[10px] text-[#e0a100]">Simulated</span>
        )}
      </div>
      <div className="absolute bottom-0 left-0 right-0 flex items-end justify-between bg-gradient-to-t from-black/80 to-transparent p-3">
        <div>
          <div className="text-sm font-medium">{camera.name}</div>
          <div className="text-[11px] text-[#c5ced6]">{camera.location}</div>
        </div>
        <div className="flex items-center gap-1">
          <button className="rounded bg-black/60 p-1.5" onClick={snapshot} title="Snapshot"><Camera size={14} /></button>
          <button className="rounded bg-black/60 p-1.5" onClick={() => void record()} title="Record" disabled={busy}><Circle size={14} /></button>
          <button className="rounded bg-black/60 p-1.5" onClick={() => setFull(true)} title="Fullscreen"><Maximize2 size={14} /></button>
        </div>
      </div>
      {camera.ptz_capable && (
        <div className="absolute right-2 top-10">
          <PtzPad cameraId={camera.id} />
        </div>
      )}
      {!camera.online && (
        <div className="absolute inset-0 grid place-items-center bg-black/50 text-sm text-[#8b97a6]">
          <Radio size={16} /> Waiting for camera
        </div>
      )}
    </div>
  )

  if (!full) return body
  return (
    <div className="fixed inset-0 z-40 bg-black p-3">
      <button className="absolute right-4 top-4 z-50 rounded bg-white/10 px-3 py-1 text-sm" onClick={() => setFull(false)}>Close</button>
      <div className="h-full">{body}</div>
    </div>
  )
}
