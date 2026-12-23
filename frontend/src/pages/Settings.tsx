import { useEffect, useState, type FormEvent } from 'react'
import { useOutletContext } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import type { ArmMode, Settings as SettingsType, User } from '../types'

export function Settings() {
  const { user } = useAuth()
  const { arm, setArm } = useOutletContext<{ arm: ArmMode; setArm: (mode: ArmMode) => void }>()
  const [settings, setSettings] = useState<SettingsType | null>(null)
  const [users, setUsers] = useState<User[]>([])
  const [remote, setRemote] = useState<{ family_share_link: string; cloudflared_hint: string; public_url: string } | null>(null)
  const [message, setMessage] = useState('')
  const admin = user?.role === 'admin'

  const load = async () => {
    setSettings(await api.settings())
    setRemote(await api.remote())
    if (admin) setUsers(await api.users())
  }

  useEffect(() => {
    void load()
  }, [admin])

  const changeArm = async (mode: ArmMode) => {
    await api.setArm(mode)
    setArm(mode)
  }

  const saveSettings = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    await api.updateSettings({
      retention_days: Number(form.get('retention_days')),
      max_storage_gb: Number(form.get('max_storage_gb')),
      ntfy_enabled: form.get('ntfy_enabled') === 'on',
      ntfy_server: form.get('ntfy_server'),
      ntfy_topic: form.get('ntfy_topic'),
      public_url: form.get('public_url'),
      schedule_enabled: form.get('schedule_enabled') === 'on',
    })
    setMessage('Settings saved')
    await load()
  }

  const addUser = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    await api.createUser({
      username: form.get('username'),
      password: form.get('password'),
      display_name: form.get('display_name'),
      role: form.get('role'),
    })
    event.currentTarget.reset()
    await load()
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold">Settings</h1>
        <p className="text-sm text-[#8b97a6]">Arm modes, retention, phone alerts, and family remote access.</p>
      </div>

      <section className="rounded-lg border border-[#262e38] bg-[#12161c] p-4">
        <h2 className="font-medium">Arm / disarm</h2>
        <p className="mt-1 text-sm text-[#8b97a6]">Armed Away records and alerts on every tag. Armed Home skips generic motion alerts. Disarmed keeps live view only.</p>
        <div className="mt-3 flex flex-wrap gap-2">
          {(['away', 'home', 'disarmed'] as ArmMode[]).map((mode) => (
            <button
              key={mode}
              disabled={!admin}
              onClick={() => void changeArm(mode)}
              className={`rounded-md px-3 py-2 text-sm capitalize ${arm === mode ? 'bg-[#3d9cf0] text-black' : 'bg-[#18222c]'}`}
            >
              {mode === 'away' ? 'Armed Away' : mode === 'home' ? 'Armed Home' : 'Disarmed'}
            </button>
          ))}
        </div>
        {!admin && <p className="mt-2 text-xs text-[#8b97a6]">Family viewers can watch cameras. Only the admin can change arm mode.</p>}
      </section>

      {admin && settings && (
        <form onSubmit={saveSettings} className="space-y-4 rounded-lg border border-[#262e38] bg-[#12161c] p-4">
          <h2 className="font-medium">Storage, alerts, and remote access</h2>
          <div className="grid gap-3 md:grid-cols-2">
            <label className="text-sm">Keep clips for days
              <input name="retention_days" type="number" defaultValue={settings.retention_days} className="mt-1 w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
            </label>
            <label className="text-sm">Max storage GB
              <input name="max_storage_gb" type="number" defaultValue={settings.max_storage_gb} className="mt-1 w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
            </label>
          </div>
          <div className="text-xs text-[#8b97a6]">Using {settings.storage.total_gb} GB · detector: {settings.detector}</div>
          <label className="flex items-center gap-2 text-sm"><input name="schedule_enabled" type="checkbox" defaultChecked={settings.schedule_enabled} /> Enable simple day/night arm schedule</label>
          <div className="border-t border-[#262e38] pt-4">
            <h3 className="text-sm font-medium">ntfy phone alerts</h3>
            <p className="mt-1 text-xs text-[#8b97a6]">Install the free ntfy app, subscribe to a private topic, then paste it here. Works with ntfy.sh or a self-hosted server.</p>
            <label className="mt-2 flex items-center gap-2 text-sm"><input name="ntfy_enabled" type="checkbox" defaultChecked={settings.ntfy_enabled} /> Send alerts</label>
            <input name="ntfy_server" defaultValue={settings.ntfy_server} className="mt-2 w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
            <input name="ntfy_topic" defaultValue={settings.ntfy_topic} placeholder="private-topic-name" className="mt-2 w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
          </div>
          <div className="border-t border-[#262e38] pt-4">
            <h3 className="text-sm font-medium">Cloudflare Tunnel</h3>
            <ol className="mt-2 list-decimal space-y-1 pl-5 text-xs text-[#8b97a6]">
              <li>Install cloudflared on this computer.</li>
              <li>Run <code className="text-[#c5ced6]">{remote?.cloudflared_hint}</code> or use the Docker Compose tunnel profile.</li>
              <li>Paste the https://….trycloudflare.com or your hostname below so alert links open the clip.</li>
            </ol>
            <input name="public_url" defaultValue={settings.public_url} placeholder="https://cameras.example.com" className="mt-2 w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
          </div>
          <div className="flex flex-wrap gap-2">
            <button className="rounded-md bg-[#3d9cf0] px-4 py-2 text-sm font-medium text-black">Save settings</button>
            <button type="button" className="rounded-md bg-[#18222c] px-4 py-2 text-sm" onClick={async () => { await api.testNtfy(); setMessage('Test alert sent') }}>Send test alert</button>
            <button type="button" className="rounded-md bg-[#18222c] px-4 py-2 text-sm" onClick={async () => { await api.prune(); setMessage('Old clips pruned') }}>Prune storage now</button>
            <button
              type="button"
              className="rounded-md bg-[#18222c] px-4 py-2 text-sm"
              onClick={async () => {
                if (!remote) return
                await navigator.clipboard.writeText(remote.family_share_link)
                setMessage('Family share link copied')
              }}
            >
              Copy Family Share Link
            </button>
          </div>
          {message && <div className="text-sm text-[#3ecf8e]">{message}</div>}
        </form>
      )}

      {admin && (
        <section className="rounded-lg border border-[#262e38] bg-[#12161c] p-4">
          <h2 className="font-medium">Users</h2>
          <div className="mt-3 space-y-2">
            {users.map((item) => (
              <div key={item.id} className="flex items-center justify-between rounded-md bg-[#0d1116] px-3 py-2 text-sm">
                <div>{item.display_name} · {item.username} · {item.role}</div>
                {item.id !== user?.id && (
                  <button className="text-xs text-[#e24b4b]" onClick={async () => { await api.deleteUser(item.id); await load() }}>Remove</button>
                )}
              </div>
            ))}
          </div>
          <form onSubmit={addUser} className="mt-4 grid gap-2 md:grid-cols-2">
            <input name="display_name" placeholder="Display name" className="rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
            <input name="username" required placeholder="Username" className="rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
            <input name="password" type="password" required minLength={8} placeholder="Password" className="rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
            <select name="role" className="rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2">
              <option value="viewer">Family viewer</option>
              <option value="admin">Admin</option>
            </select>
            <button className="rounded-md bg-[#18222c] px-4 py-2 text-sm md:col-span-2">Add user</button>
          </form>
        </section>
      )}
    </div>
  )
}
