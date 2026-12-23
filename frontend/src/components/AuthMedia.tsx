import { useEffect, useRef, useState } from 'react'
import { apiUrl, fetchMediaBlob, getAuthToken } from '../api'
import { eventThumbDataUrl, snapshotDataUrl } from '../demo/store'
import { isRemoteMode } from '../runtime'
import { DemoFeed } from './DemoFeed'

export function isDemoMedia(url: string): boolean {
  return url.startsWith('demo:')
}

export function demoMediaSrc(url: string): string {
  const [kind, idRaw] = url.replace('demo:', '').split('/')
  const id = Number(idRaw)
  if (kind === 'thumb') return eventThumbDataUrl(id)
  if (kind === 'snapshot' || kind === 'stream') return snapshotDataUrl(id)
  return ''
}

function needsAuthFetch(src: string): boolean {
  if (isDemoMedia(src) || src.startsWith('blob:') || src.startsWith('data:')) return false
  return isRemoteMode()
}

export function MediaImage({ src, alt, className }: { src: string; alt: string; className?: string }) {
  const [resolved, setResolved] = useState(isDemoMedia(src) ? demoMediaSrc(src) : needsAuthFetch(src) ? '' : src)

  useEffect(() => {
    let objectUrl = ''
    if (isDemoMedia(src)) {
      setResolved(demoMediaSrc(src))
      return
    }
    if (!needsAuthFetch(src)) {
      setResolved(src)
      return
    }
    let cancelled = false
    void fetchMediaBlob(src)
      .then((blob) => {
        if (cancelled) return
        objectUrl = URL.createObjectURL(blob)
        setResolved(objectUrl)
      })
      .catch(() => {
        if (!cancelled) setResolved('')
      })
    return () => {
      cancelled = true
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [src])

  return <img src={resolved} alt={alt} className={className} />
}

function MjpegPlayer({ src, name, onError }: { src: string; name: string; onError?: () => void }) {
  const imgRef = useRef<HTMLImageElement>(null)

  useEffect(() => {
    const img = imgRef.current
    if (!img) return
    if (!needsAuthFetch(src)) {
      img.src = src
      img.onerror = () => onError?.()
      return
    }
    const controller = new AbortController()
    let objectUrl = ''
    const headers = new Headers()
    const token = getAuthToken()
    if (token) headers.set('Authorization', `Bearer ${token}`)

    const run = async () => {
      try {
        const response = await fetch(apiUrl(src), { headers, credentials: 'include', signal: controller.signal })
        if (!response.ok || !response.body) throw new Error('stream failed')
        const reader = response.body.getReader()
        let buffer = new Uint8Array()
        while (true) {
          const { done, value } = await reader.read()
          if (done) break
          if (!value) continue
          const next = new Uint8Array(buffer.length + value.length)
          next.set(buffer)
          next.set(value, buffer.length)
          buffer = next
          let start = -1
          for (let i = 0; i < buffer.length - 1; i += 1) {
            if (buffer[i] === 0xff && buffer[i + 1] === 0xd8) {
              start = i
              break
            }
          }
          if (start < 0) continue
          let end = -1
          for (let i = start + 2; i < buffer.length - 1; i += 1) {
            if (buffer[i] === 0xff && buffer[i + 1] === 0xd9) {
              end = i + 2
              break
            }
          }
          if (end < 0) continue
          const frame = buffer.slice(start, end)
          buffer = buffer.slice(end)
          const blob = new Blob([frame], { type: 'image/jpeg' })
          const nextUrl = URL.createObjectURL(blob)
          img.src = nextUrl
          if (objectUrl) URL.revokeObjectURL(objectUrl)
          objectUrl = nextUrl
        }
      } catch {
        if (!controller.signal.aborted) onError?.()
      }
    }
    void run()
    return () => {
      controller.abort()
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [src, onError])

  return <img ref={imgRef} alt={name} className="relative aspect-video w-full bg-transparent object-cover" />
}

export function LiveView({
  cameraId,
  streamUrl,
  snapshotUrl,
  name,
  onError,
}: {
  cameraId: number
  streamUrl: string
  snapshotUrl: string
  name: string
  onError?: () => void
}) {
  if (isDemoMedia(streamUrl)) {
    return <DemoFeed cameraId={cameraId} />
  }
  return (
    <>
      <MediaImage src={`${snapshotUrl}?poster=1`} alt="" className="absolute inset-0 h-full w-full object-cover" />
      <MjpegPlayer src={streamUrl} name={name} onError={onError} />
    </>
  )
}
