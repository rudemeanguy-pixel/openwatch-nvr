import { useEffect, useState } from 'react'
import { api } from '../api'
import { CameraTile } from '../components/CameraTile'
import type { Camera } from '../types'

export function Live() {
  const [cameras, setCameras] = useState<Camera[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [offline, setOffline] = useState(!navigator.onLine)

  const load = async () => {
    try {
      setCameras(await api.cameras())
      setError('')
      setOffline(false)
    } catch (err) {
      setOffline(!navigator.onLine)
      setError(err instanceof Error ? err.message : 'Unable to load cameras')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void load()
    const timer = window.setInterval(() => void load(), 15000)
    return () => window.clearInterval(timer)
  }, [])

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div className="min-w-0 flex-1">
          <h1 className="text-xl font-semibold">Live view</h1>
          <p className="text-sm text-[#8b97a6]">On-demand streams. Battery cameras start only while this page is open. Demo feeds are simulated.</p>
        </div>
        <div className="shrink-0 whitespace-nowrap text-xs text-[#8b97a6]">{cameras.length} cameras</div>
      </div>
      {loading && <div className="mb-3 text-sm text-[#8b97a6]">Loading cameras…</div>}
      {offline && <div className="mb-3 rounded-md bg-[#2a2110] px-3 py-2 text-sm text-[#e0a100]">This device looks offline. Live view needs a network connection to the recorder, unless you are in the browser demo.</div>}
      {error && <div className="mb-3 text-sm text-[#e24b4b]">{error}</div>}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {cameras.map((camera) => (
          <CameraTile key={camera.id} camera={camera} onChanged={() => void load()} />
        ))}
      </div>
      {cameras.length === 0 && !error && (
        <div className="rounded-lg border border-dashed border-[#2c3642] p-8 text-center text-sm text-[#8b97a6]">
          No cameras yet. Add an Arlo, Ring, or RTSP camera, or turn demo cameras back on.
        </div>
      )}
    </div>
  )
}
