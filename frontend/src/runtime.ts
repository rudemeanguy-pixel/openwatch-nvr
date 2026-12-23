export type ViewerMode = 'selfhosted' | 'demo' | 'remote' | 'choose'

const MODE_KEY = 'openwatch.viewer.mode'
const SERVER_KEY = 'openwatch.viewer.server'

export const isStaticViewer = import.meta.env.VITE_VIEWER === 'static'

export function assetUrl(path: string): string {
  const clean = path.replace(/^\//, '')
  return `${import.meta.env.BASE_URL}${clean}`
}

export function getSavedMode(): ViewerMode | null {
  const value = localStorage.getItem(MODE_KEY)
  if (value === 'demo' || value === 'remote' || value === 'selfhosted') return value
  return null
}

export function getSavedServer(): string {
  return localStorage.getItem(SERVER_KEY) || ''
}

export function saveDemoMode(): void {
  localStorage.setItem(MODE_KEY, 'demo')
}

export function saveRemoteMode(server: string): void {
  localStorage.setItem(MODE_KEY, 'remote')
  localStorage.setItem(SERVER_KEY, server.replace(/\/+$/, ''))
}

export function clearViewerChoice(): void {
  localStorage.removeItem(MODE_KEY)
  localStorage.removeItem(SERVER_KEY)
}

export function isDemoMode(): boolean {
  return getSavedMode() === 'demo'
}

export function isRemoteMode(): boolean {
  return getSavedMode() === 'remote'
}

export async function probeSelfHostedApi(): Promise<boolean> {
  try {
    const controller = new AbortController()
    const timer = window.setTimeout(() => controller.abort(), 2500)
    const response = await fetch('/api/health', { credentials: 'include', signal: controller.signal })
    window.clearTimeout(timer)
    if (!response.ok) return false
    const body = (await response.json()) as { ok?: boolean; name?: string }
    return Boolean(body.ok && body.name)
  } catch {
    return false
  }
}
