export type Role = 'admin' | 'viewer'

export type User = {
  id: number
  username: string
  role: Role
  display_name: string
}

export type Camera = {
  id: number
  name: string
  adapter_type: string
  model: string
  location: string
  enabled: boolean
  motion_enabled: boolean
  alerts_enabled: boolean
  ptz_capable: boolean
  battery_powered: boolean
  online: boolean
  battery_percent: number | null
  signal_percent: number | null
  snapshot_url: string
  stream_url: string
}

export type EventItem = {
  id: number
  camera_id: number
  camera_name: string
  started_at: string
  ended_at: string | null
  tag: string
  confidence: number
  duration_ms: number
  source: string
  notes: string
  thumbnail_url: string
  clip_url: string
  download_url: string
}

export type ArmMode = 'away' | 'home' | 'disarmed'

export type Settings = {
  setup_complete: boolean
  demo_enabled: boolean
  arm_mode: ArmMode
  retention_days: number
  max_storage_gb: number
  ntfy_enabled: boolean
  ntfy_server: string
  ntfy_topic: string
  public_url: string
  family_share_token?: string
  schedule_enabled: boolean
  detector: string
  storage: { total_gb: number; total_bytes: number }
  bridges: {
    arlo: { connected: boolean; message: string; dependency_available: boolean; dependency_message: string; tip: string }
    ring: { connected: boolean; message: string; dependency_available: boolean; dependency_message: string }
  }
}
