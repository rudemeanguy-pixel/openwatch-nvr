import type { ArmMode, Camera, EventItem, Settings, User } from '../types'
import { renderJpegDataUrl, type DemoScene } from './render'

const STORAGE_KEY = 'openwatch.demo.state.v1'

export type DemoCamera = Camera & { scene: DemoScene; pan: number; tilt: number }

type DemoState = {
  cameras: DemoCamera[]
  events: EventItem[]
  settings: Settings
  users: User[]
  nextEventId: number
}

const DEMO_USER: User = { id: 1, username: 'demo', role: 'admin', display_name: 'Demo visitor' }

function cameraUrls(id: number): Pick<Camera, 'snapshot_url' | 'stream_url'> {
  return { snapshot_url: `demo:snapshot/${id}`, stream_url: `demo:stream/${id}` }
}

function eventUrls(id: number): Pick<EventItem, 'thumbnail_url' | 'clip_url' | 'download_url'> {
  return {
    thumbnail_url: `demo:thumb/${id}`,
    clip_url: `demo:clip/${id}`,
    download_url: `demo:download/${id}`,
  }
}

function defaultCameras(): DemoCamera[] {
  return [
    {
      id: 1,
      name: 'Farm Gate — Arlo Pro 6',
      adapter_type: 'demo',
      model: 'VMC4070',
      location: 'North pasture gate',
      enabled: true,
      motion_enabled: true,
      alerts_enabled: true,
      ptz_capable: false,
      battery_powered: true,
      online: true,
      battery_percent: 78,
      signal_percent: 86,
      scene: 'farm_gate',
      pan: 0,
      tilt: 0,
      ...cameraUrls(1),
    },
    {
      id: 2,
      name: 'Barn Eave PTZ — Arlo VMC3083',
      adapter_type: 'demo',
      model: 'VMC3083',
      location: 'Barn eave, south wall',
      enabled: true,
      motion_enabled: true,
      alerts_enabled: true,
      ptz_capable: true,
      battery_powered: false,
      online: true,
      battery_percent: null,
      signal_percent: 94,
      scene: 'barn_ptz',
      pan: 0,
      tilt: 0,
      ...cameraUrls(2),
    },
    {
      id: 3,
      name: 'Driveway — RTSP',
      adapter_type: 'demo',
      model: 'RTSP',
      location: 'Main driveway',
      enabled: true,
      motion_enabled: true,
      alerts_enabled: true,
      ptz_capable: false,
      battery_powered: false,
      online: true,
      battery_percent: null,
      signal_percent: 99,
      scene: 'driveway',
      pan: 0,
      tilt: 0,
      ...cameraUrls(3),
    },
  ]
}

function defaultSettings(): Settings {
  return {
    setup_complete: true,
    demo_enabled: true,
    arm_mode: 'away',
    retention_days: 14,
    max_storage_gb: 20,
    ntfy_enabled: false,
    ntfy_server: 'https://ntfy.sh',
    ntfy_topic: '',
    public_url: '',
    schedule_enabled: false,
    detector: 'browser-demo',
    storage: { total_gb: 0.04, total_bytes: 42_000_000 },
    bridges: {
      arlo: {
        connected: false,
        message: 'Demo mode uses simulated cameras. Connect a real recorder to add Arlo.',
        dependency_available: false,
        dependency_message: 'Arlo support uses the unofficial pyaarlo library and is not part of this browser demo.',
        tip: 'On a real recorder, use a Friend account rather than the primary Arlo login.',
      },
      ring: {
        connected: false,
        message: 'Demo mode uses simulated cameras. Connect a real recorder to add Ring.',
        dependency_available: false,
        dependency_message: 'Ring support uses the unofficial ring-doorbell library and is not part of this browser demo.',
      },
    },
  }
}

function seedEvents(cameras: DemoCamera[]): EventItem[] {
  const now = Date.now()
  const samples: Array<{ camera: DemoCamera; tag: string; minutesAgo: number; scenario: string }> = [
    { camera: cameras[0], tag: 'person', minutesAgo: 12, scenario: 'person' },
    { camera: cameras[2], tag: 'vehicle', minutesAgo: 28, scenario: 'vehicle' },
    { camera: cameras[1], tag: 'animal', minutesAgo: 41, scenario: 'animal' },
    { camera: cameras[0], tag: 'package', minutesAgo: 67, scenario: 'package' },
    { camera: cameras[2], tag: 'motion', minutesAgo: 95, scenario: 'motion' },
  ]
  return samples.map((sample, index) => {
    const id = index + 1
    const started = new Date(now - sample.minutesAgo * 60_000)
    return {
      id,
      camera_id: sample.camera.id,
      camera_name: sample.camera.name,
      started_at: started.toISOString(),
      ended_at: new Date(started.getTime() + 4000).toISOString(),
      tag: sample.tag,
      confidence: 0.86,
      duration_ms: 4000,
      source: 'demo',
      notes: `Simulated ${sample.scenario} footage`,
      ...eventUrls(id),
    }
  })
}

function freshState(): DemoState {
  const cameras = defaultCameras()
  return {
    cameras,
    events: seedEvents(cameras),
    settings: defaultSettings(),
    users: [DEMO_USER],
    nextEventId: 6,
  }
}

function loadState(): DemoState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return freshState()
    const parsed = JSON.parse(raw) as DemoState
    if (!parsed.cameras?.length) return freshState()
    parsed.cameras = parsed.cameras.map((camera) => ({ ...camera, ...cameraUrls(camera.id) }))
    parsed.events = parsed.events.map((event) => ({ ...event, ...eventUrls(event.id) }))
    return parsed
  } catch {
    return freshState()
  }
}

let state = loadState()

function persist(): void {
  const serializable = {
    ...state,
    cameras: state.cameras.map(({ snapshot_url: _s, stream_url: _t, ...rest }) => rest),
    events: state.events.map(({ thumbnail_url: _a, clip_url: _b, download_url: _c, ...rest }) => rest),
  }
  localStorage.setItem(STORAGE_KEY, JSON.stringify(serializable))
}

export function resetDemoState(): void {
  state = freshState()
  persist()
}

export function getDemoUser(): User {
  return DEMO_USER
}

export function listDemoCameras(includeDisabled = false): Camera[] {
  return state.cameras.filter((camera) => includeDisabled || camera.enabled).map((camera) => ({ ...camera }))
}

export function getDemoCamera(id: number): DemoCamera | undefined {
  return state.cameras.find((camera) => camera.id === id)
}

export function updateDemoCamera(id: number, patch: Record<string, unknown>): Camera {
  const camera = state.cameras.find((item) => item.id === id)
  if (!camera) throw new Error('Camera not found')
  for (const key of ['name', 'location', 'enabled', 'motion_enabled', 'alerts_enabled'] as const) {
    if (patch[key] !== undefined) {
      ;(camera as Record<string, unknown>)[key] = patch[key]
    }
  }
  persist()
  return { ...camera }
}

export function setDemoEnabled(enabled: boolean): Camera[] {
  state.settings.demo_enabled = enabled
  state.cameras = enabled ? (state.cameras.length ? state.cameras : defaultCameras()) : state.cameras.map((camera) => ({ ...camera, enabled: false }))
  if (enabled) state.cameras = state.cameras.map((camera) => ({ ...camera, enabled: true }))
  persist()
  return listDemoCameras(true)
}

export function ptzDemo(id: number, action: string, speed = 0.7): { pan: number; tilt: number } {
  const camera = state.cameras.find((item) => item.id === id)
  if (!camera) throw new Error('Camera not found')
  if (!camera.ptz_capable) throw new Error('This camera does not support pan/tilt')
  const step = 12 * Math.max(0.2, Math.min(speed, 1))
  if (action === 'left') camera.pan = Math.max(-180, camera.pan - step)
  else if (action === 'right') camera.pan = Math.min(180, camera.pan + step)
  else if (action === 'up') camera.tilt = Math.min(90, camera.tilt + step)
  else if (action === 'down') camera.tilt = Math.max(-90, camera.tilt - step)
  else if (action === 'home') {
    camera.pan = 0
    camera.tilt = 0
  } else if (action !== 'stop') {
    throw new Error(`Unknown PTZ action: ${action}`)
  }
  persist()
  return { pan: camera.pan, tilt: camera.tilt }
}

export function listDemoEvents(params: Record<string, string>): EventItem[] {
  return state.events
    .filter((event) => {
      if (params.tag && params.tag !== 'all' && event.tag !== params.tag) return false
      if (params.camera_id && String(event.camera_id) !== params.camera_id) return false
      if (params.date && !event.started_at.startsWith(params.date)) return false
      if (params.q) {
        const hay = `${event.camera_name} ${event.tag}`.toLowerCase()
        if (!hay.includes(params.q.toLowerCase())) return false
      }
      return true
    })
    .sort((a, b) => b.started_at.localeCompare(a.started_at))
}

export function getDemoEvent(id: number): EventItem | undefined {
  return state.events.find((event) => event.id === id)
}

export function recordDemoEvent(cameraId: number, scenario: string | null, source = 'manual'): EventItem {
  const camera = state.cameras.find((item) => item.id === cameraId && item.enabled)
  if (!camera) throw new Error('No demo camera available')
  const id = state.nextEventId
  state.nextEventId += 1
  const started = new Date()
  const event: EventItem = {
    id,
    camera_id: camera.id,
    camera_name: camera.name,
    started_at: started.toISOString(),
    ended_at: new Date(started.getTime() + 3500).toISOString(),
    tag: scenario && scenario !== 'motion' ? scenario : 'person',
    confidence: 0.9,
    duration_ms: 3500,
    source,
    notes: 'Simulated demo clip',
    ...eventUrls(id),
  }
  if (scenario === 'motion') event.tag = 'motion'
  state.events = [event, ...state.events]
  persist()
  return event
}

export function deleteDemoEvent(id: number): void {
  state.events = state.events.filter((event) => event.id !== id)
  persist()
}

export function getDemoSettings(): Settings {
  return { ...state.settings, storage: { ...state.settings.storage }, bridges: state.settings.bridges }
}

export function updateDemoSettings(patch: Record<string, unknown>): Settings {
  state.settings = { ...state.settings, ...patch } as Settings
  persist()
  return getDemoSettings()
}

export function getDemoArm(): ArmMode {
  return state.settings.arm_mode
}

export function setDemoArm(mode: ArmMode): ArmMode {
  state.settings.arm_mode = mode
  persist()
  return mode
}

export function listDemoUsers(): User[] {
  return [...state.users]
}

export function createDemoUser(body: Record<string, unknown>): User {
  const user: User = {
    id: Math.max(...state.users.map((item) => item.id), 0) + 1,
    username: String(body.username || 'viewer'),
    role: body.role === 'admin' ? 'admin' : 'viewer',
    display_name: String(body.display_name || body.username || 'Viewer'),
  }
  state.users.push(user)
  persist()
  return user
}

export function deleteDemoUser(id: number): void {
  state.users = state.users.filter((user) => user.id !== id || user.id === 1)
  persist()
}

export function snapshotDataUrl(cameraId: number, scenario?: string | null): string {
  const camera = getDemoCamera(cameraId)
  if (!camera) return ''
  return renderJpegDataUrl({
    scene: camera.scene,
    cameraName: camera.name,
    model: camera.model,
    pan: camera.pan,
    tilt: camera.tilt,
    scenario: scenario ?? null,
  })
}

export function eventThumbDataUrl(eventId: number): string {
  const event = getDemoEvent(eventId)
  if (!event) return ''
  const camera = getDemoCamera(event.camera_id)
  if (!camera) return ''
  return renderJpegDataUrl({
    scene: camera.scene,
    cameraName: camera.name,
    model: camera.model,
    pan: camera.pan,
    tilt: camera.tilt,
    scenario: event.tag,
    t: new Date(event.started_at).getTime() / 1000,
  })
}
