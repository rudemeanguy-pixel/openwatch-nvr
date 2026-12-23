import { demoApi } from './demo/api'
import { getSavedServer, isDemoMode, isRemoteMode } from './runtime'

const TOKEN_KEY = 'openwatch.session.token'

export function getAuthToken(): string {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function setAuthToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export function apiBase(): string {
  if (isRemoteMode()) return getSavedServer()
  return ''
}

export function apiUrl(path: string): string {
  if (path.startsWith('demo:') || path.startsWith('blob:') || path.startsWith('data:')) return path
  if (/^https?:\/\//i.test(path)) return path
  return `${apiBase()}${path}`
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  const token = getAuthToken()
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  const response = await fetch(apiUrl(path), { ...init, headers, credentials: 'include' })
  if (!response.ok) {
    let detail = response.statusText
    try {
      const body = (await response.json()) as { detail?: string }
      if (body.detail) detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
    } catch {
      /* ignore */
    }
    throw new Error(detail)
  }
  if (response.status === 204) return undefined as T
  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    return (await response.json()) as T
  }
  return undefined as T
}

const serverApi = {
  setupStatus: () => request<{ setup_complete: boolean }>('/api/setup/status'),
  setup: async (body: Record<string, unknown>) => {
    const result = await request<{ user: import('./types').User; token?: string }>('/api/setup/complete', { method: 'POST', body: JSON.stringify(body) })
    if (result.token) setAuthToken(result.token)
    return result
  },
  login: async (username: string, password: string) => {
    const result = await request<{ user: import('./types').User; token?: string }>('/api/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) })
    if (result.token) setAuthToken(result.token)
    return result
  },
  logout: async () => {
    try {
      await request('/api/auth/logout', { method: 'POST' })
    } finally {
      setAuthToken(null)
    }
  },
  me: () => request<import('./types').User>('/api/auth/me'),
  session: () => request<{ user: import('./types').User | null }>('/api/auth/session'),
  cameras: (includeDisabled = false) => request<import('./types').Camera[]>(`/api/cameras${includeDisabled ? '?include_disabled=true' : ''}`),
  updateCamera: (id: number, body: Record<string, unknown>) =>
    request<import('./types').Camera>(`/api/cameras/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  ptz: (id: number, action: string) => request(`/api/cameras/${id}/ptz`, { method: 'POST', body: JSON.stringify({ action, speed: 0.7 }) }),
  record: (id: number) => request<import('./types').EventItem>(`/api/cameras/${id}/record`, { method: 'POST' }),
  events: (params: Record<string, string>) => {
    const query = new URLSearchParams(params)
    return request<import('./types').EventItem[]>(`/api/events?${query.toString()}`)
  },
  arm: () => request<{ mode: import('./types').ArmMode }>('/api/system/arm'),
  setArm: (mode: import('./types').ArmMode) => request('/api/system/arm', { method: 'POST', body: JSON.stringify({ mode }) }),
  settings: () => request<import('./types').Settings>('/api/settings'),
  updateSettings: (body: Record<string, unknown>) => request('/api/settings', { method: 'PATCH', body: JSON.stringify(body) }),
  users: () => request<import('./types').User[]>('/api/users'),
  createUser: (body: Record<string, unknown>) => request('/api/users', { method: 'POST', body: JSON.stringify(body) }),
  deleteUser: (id: number) => request(`/api/users/${id}`, { method: 'DELETE' }),
  arloDirect: () => request<{ enabled: boolean; state: string; message: string; cameras: Array<{ serial: string; model: string; state: string }> }>('/api/bridges/arlo-direct/status'),
  arloConnect: (body: Record<string, unknown>) => request<Record<string, unknown>>('/api/bridges/arlo/connect', { method: 'POST', body: JSON.stringify(body) }),
  arlo2fa: (code: string) => request<Record<string, unknown>>('/api/bridges/arlo/2fa', { method: 'POST', body: JSON.stringify({ code }) }),
  ringConnect: (body: Record<string, unknown>) => request<Record<string, unknown>>('/api/bridges/ring/connect', { method: 'POST', body: JSON.stringify(body) }),
  ring2fa: (code: string) => request<Record<string, unknown>>('/api/bridges/ring/2fa', { method: 'POST', body: JSON.stringify({ code }) }),
  rtspConnect: (body: Record<string, unknown>) => request<Record<string, unknown>>('/api/bridges/rtsp/connect', { method: 'POST', body: JSON.stringify(body) }),
  demoToggle: (enabled: boolean) => request('/api/demo/toggle', { method: 'POST', body: JSON.stringify({ enabled }) }),
  demoTrigger: (scenario: string) => request('/api/demo/trigger', { method: 'POST', body: JSON.stringify({ scenario }) }),
  remote: () => request<{ public_url: string; local_url: string; family_share_link: string; cloudflared_hint: string; ntfy: { enabled: boolean; server: string; topic: string } }>('/api/remote/status'),
  testNtfy: () => request('/api/notifications/test', { method: 'POST' }),
  prune: () => request('/api/settings/prune', { method: 'POST' }),
}

export const api = new Proxy(serverApi, {
  get(target, prop, receiver) {
    if (isDemoMode() && prop in demoApi) {
      return Reflect.get(demoApi, prop)
    }
    return Reflect.get(target, prop, receiver)
  },
}) as typeof serverApi

export async function fetchMediaBlob(path: string): Promise<Blob> {
  const headers = new Headers()
  const token = getAuthToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const response = await fetch(apiUrl(path), { headers, credentials: 'include' })
  if (!response.ok) throw new Error('Unable to load media')
  return response.blob()
}
