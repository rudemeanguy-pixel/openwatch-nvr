import { Download } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, apiUrl, fetchMediaBlob } from '../api'
import { isDemoMedia, MediaImage } from '../components/AuthMedia'
import { DemoFeed } from '../components/DemoFeed'
import { eventThumbDataUrl, getDemoEvent } from '../demo/store'
import type { Camera, EventItem } from '../types'

const TAGS = ['all', 'person', 'vehicle', 'animal', 'package', 'motion']

export function Events() {
  const [params, setParams] = useSearchParams()
  const [events, setEvents] = useState<EventItem[]>([])
  const [cameras, setCameras] = useState<Camera[]>([])
  const [selected, setSelected] = useState<EventItem | null>(null)
  const [clipSrc, setClipSrc] = useState('')
  const tag = params.get('tag') || 'all'
  const cameraId = params.get('camera_id') || ''
  const date = params.get('date') || ''
  const q = params.get('q') || ''
  const focusId = params.get('id')

  const query = useMemo(() => {
    const next: Record<string, string> = {}
    if (tag && tag !== 'all') next.tag = tag
    if (cameraId) next.camera_id = cameraId
    if (date) next.date = date
    if (q) next.q = q
    return next
  }, [tag, cameraId, date, q])

  useEffect(() => {
    void api.cameras().then(setCameras).catch(() => undefined)
  }, [])

  useEffect(() => {
    void api.events(query).then((rows) => {
      setEvents(rows)
      if (focusId) {
        const match = rows.find((row) => String(row.id) === focusId)
        if (match) setSelected(match)
      }
    })
  }, [query, focusId])

  useEffect(() => {
    let objectUrl = ''
    setClipSrc('')
    if (!selected) return
    if (isDemoMedia(selected.clip_url)) return
    void fetchMediaBlob(selected.clip_url)
      .then((blob) => {
        objectUrl = URL.createObjectURL(blob)
        setClipSrc(objectUrl)
      })
      .catch(() => setClipSrc(''))
    return () => {
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [selected])

  const setFilter = (key: string, value: string) => {
    const next = new URLSearchParams(params)
    if (!value || value === 'all') next.delete(key)
    else next.set(key, value)
    setParams(next)
  }

  const downloadClip = async () => {
    if (!selected) return
    if (isDemoMedia(selected.download_url)) {
      const link = document.createElement('a')
      link.href = eventThumbDataUrl(selected.id)
      link.download = `openwatch-demo-event-${selected.id}.jpg`
      link.click()
      return
    }
    const blob = await fetchMediaBlob(selected.download_url)
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `openwatch-event-${selected.id}.mp4`
    link.click()
    URL.revokeObjectURL(url)
  }

  const demoEvent = selected && isDemoMedia(selected.clip_url) ? getDemoEvent(selected.id) : null

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_360px]">
      <div>
        <h1 className="text-xl font-semibold">Event timeline</h1>
        <p className="mb-4 text-sm text-[#8b97a6]">Local AI tags clips as person, vehicle, animal, package, or motion.</p>
        <div className="mb-3 flex flex-wrap gap-2">
          {TAGS.map((item) => (
            <button
              key={item}
              onClick={() => setFilter('tag', item)}
              className={`rounded-full px-3 py-1 text-xs capitalize ${tag === item ? 'bg-[#3d9cf0] text-black' : 'bg-[#18222c] text-[#c5ced6]'}`}
            >
              {item}
            </button>
          ))}
        </div>
        <div className="mb-4 grid gap-2 md:grid-cols-3">
          <select value={cameraId} onChange={(e) => setFilter('camera_id', e.target.value)} className="rounded-md border border-[#2c3642] bg-[#12161c] px-3 py-2 text-sm">
            <option value="">All cameras</option>
            {cameras.map((camera) => (
              <option key={camera.id} value={camera.id}>{camera.name}</option>
            ))}
          </select>
          <input type="date" value={date} onChange={(e) => setFilter('date', e.target.value)} className="rounded-md border border-[#2c3642] bg-[#12161c] px-3 py-2 text-sm" />
          <input value={q} onChange={(e) => setFilter('q', e.target.value)} placeholder="Search camera or tag" className="rounded-md border border-[#2c3642] bg-[#12161c] px-3 py-2 text-sm" />
        </div>
        <div className="space-y-2">
          {events.map((event) => (
            <button
              key={event.id}
              onClick={() => setSelected(event)}
              className={`flex w-full items-center gap-3 rounded-lg border px-3 py-2 text-left ${selected?.id === event.id ? 'border-[#3d9cf0] bg-[#141c24]' : 'border-[#262e38] bg-[#12161c]'}`}
            >
              <MediaImage src={isDemoMedia(event.thumbnail_url) ? event.thumbnail_url : apiUrl(event.thumbnail_url)} alt="" className="h-16 w-28 rounded object-cover" />
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <span className="rounded bg-[#18222c] px-2 py-0.5 text-[11px] uppercase tracking-wide text-[#3d9cf0]">{event.tag}</span>
                  <span className="truncate text-sm">{event.camera_name}</span>
                </div>
                <div className="mt-1 text-xs text-[#8b97a6]">
                  {new Date(event.started_at).toLocaleString()} · {Math.round(event.confidence * 100)}% · {(event.duration_ms / 1000).toFixed(1)}s
                </div>
              </div>
            </button>
          ))}
          {events.length === 0 && <div className="rounded-lg border border-dashed border-[#2c3642] p-8 text-center text-sm text-[#8b97a6]">No clips match these filters yet.</div>}
        </div>
      </div>
      <aside className="rounded-lg border border-[#262e38] bg-[#12161c] p-4">
        {selected ? (
          <div>
            <div className="mb-2 text-sm font-medium">{selected.camera_name}</div>
            {demoEvent ? (
              <DemoFeed cameraId={demoEvent.camera_id} scenario={demoEvent.tag} />
            ) : (
              <>
                <video key={selected.id} src={clipSrc || undefined} controls playsInline preload="metadata" className="w-full rounded bg-black" />
                {!clipSrc && <div className="mt-2 text-xs text-[#8b97a6]">Loading clip…</div>}
              </>
            )}
            <div className="mt-3 text-xs text-[#8b97a6]">
              {selected.tag} · {Math.round(selected.confidence * 100)}% · {selected.source}
            </div>
            <button onClick={() => void downloadClip()} className="mt-3 inline-flex items-center gap-2 rounded-md bg-[#18222c] px-3 py-2 text-sm">
              <Download size={14} /> Download clip
            </button>
          </div>
        ) : (
          <div className="text-sm text-[#8b97a6]">Select a clip to play it here.</div>
        )}
      </aside>
    </div>
  )
}
