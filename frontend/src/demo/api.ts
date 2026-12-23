import type { ArmMode } from '../types'
import {
  createDemoUser,
  deleteDemoUser,
  getDemoArm,
  getDemoSettings,
  getDemoUser,
  listDemoCameras,
  listDemoEvents,
  listDemoUsers,
  ptzDemo,
  recordDemoEvent,
  setDemoArm,
  setDemoEnabled,
  updateDemoCamera,
  updateDemoSettings,
} from './store'

function wait<T>(value: T): Promise<T> {
  return Promise.resolve(value)
}

export const demoApi = {
  setupStatus: () => wait({ setup_complete: true }),
  setup: async () => wait({ user: getDemoUser() }),
  login: async () => wait({ user: getDemoUser() }),
  logout: async () => wait(undefined),
  me: () => wait(getDemoUser()),
  session: () => wait({ user: getDemoUser() }),
  cameras: (includeDisabled = false) => wait(listDemoCameras(includeDisabled)),
  updateCamera: (id: number, body: Record<string, unknown>) => wait(updateDemoCamera(id, body)),
  ptz: (id: number, action: string) => wait(ptzDemo(id, action)),
  record: (id: number) => wait(recordDemoEvent(id, 'person', 'manual')),
  events: (params: Record<string, string>) => wait(listDemoEvents(params)),
  arm: () => wait({ mode: getDemoArm() }),
  setArm: (mode: ArmMode) => wait(setDemoArm(mode)).then(() => undefined),
  settings: () => wait(getDemoSettings()),
  updateSettings: (body: Record<string, unknown>) => wait(updateDemoSettings(body)),
  users: () => wait(listDemoUsers()),
  createUser: (body: Record<string, unknown>) => wait(createDemoUser(body)),
  deleteUser: (id: number) => wait(deleteDemoUser(id)).then(() => undefined),
  arloDirect: async () => ({
    enabled: false,
    state: 'off',
    message: 'Arlo direct is not part of the browser demo.',
    cameras: [],
  }),
  arloConnect: async () =>
    wait({
      ok: false,
      needs_2fa: false,
      message: 'This browser demo cannot reach Arlo. Run the OpenWatch recorder on a computer that can see your cameras.',
    }),
  arlo2fa: async () => wait({ ok: false, needs_2fa: false, message: 'Arlo is unavailable in the browser demo.' }),
  ringConnect: async () =>
    wait({
      ok: false,
      needs_2fa: false,
      message: 'This browser demo cannot reach Ring. Run the OpenWatch recorder on a computer that can see your cameras.',
    }),
  ring2fa: async () => wait({ ok: false, needs_2fa: false, message: 'Ring is unavailable in the browser demo.' }),
  rtspConnect: async () => {
    throw new Error('RTSP cameras need the OpenWatch recorder running on your network.')
  },
  demoToggle: (enabled: boolean) => wait({ ok: true, enabled, cameras: setDemoEnabled(enabled) }),
  demoTrigger: (scenario: string) => {
    const cameras = listDemoCameras()
    const camera = cameras[0]
    if (!camera) throw new Error('No demo camera available')
    return wait(recordDemoEvent(camera.id, scenario, 'demo'))
  },
  remote: () =>
    wait({
      public_url: '',
      local_url: window.location.origin,
      family_share_link: window.location.href,
      cloudflared_hint: 'cloudflared tunnel --url http://127.0.0.1:8787',
      ntfy: { enabled: false, server: 'https://ntfy.sh', topic: '' },
    }),
  testNtfy: async () => ({ ok: true, demo: true, message: 'Demo mode does not send phone alerts.' }),
  prune: () => wait({ deleted: 0, kept: listDemoEvents({}).length }),
}

export type DemoApi = typeof demoApi
