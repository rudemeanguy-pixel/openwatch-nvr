import { useState, type FormEvent } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'

export function Onboarding() {
  const { refresh } = useAuth()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      await api.setup({
        admin_username: String(form.get('admin_username') || ''),
        admin_password: String(form.get('admin_password') || ''),
        admin_display_name: String(form.get('admin_display_name') || 'Admin'),
        family_username: String(form.get('family_username') || '') || null,
        family_password: String(form.get('family_password') || '') || null,
        family_display_name: String(form.get('family_display_name') || 'Family'),
        enable_demo: form.get('enable_demo') === 'on',
      })
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Setup failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid min-h-screen place-items-center bg-[#090b0e] px-4">
      <form onSubmit={onSubmit} className="w-full max-w-lg rounded-xl border border-[#262e38] bg-[#12161c] p-6">
        <div className="mb-1 text-xs uppercase tracking-[0.18em] text-[#3d9cf0]">First run</div>
        <h1 className="text-2xl font-semibold">Set up OpenWatch NVR</h1>
        <p className="mt-2 text-sm text-[#8b97a6]">
          Create the admin password for this recorder. Nothing is hardcoded. Demo cameras let you try live view, PTZ, and clips before connecting Arlo or RTSP.
        </p>
        <label className="mt-5 block text-xs text-[#8b97a6]">Admin name</label>
        <input name="admin_display_name" defaultValue="Admin" className="mt-1 w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
        <label className="mt-3 block text-xs text-[#8b97a6]">Admin username</label>
        <input name="admin_username" required defaultValue="admin" className="mt-1 w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
        <label className="mt-3 block text-xs text-[#8b97a6]">Admin password (8+ characters)</label>
        <input name="admin_password" type="password" required minLength={8} className="mt-1 w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
        <div className="mt-5 border-t border-[#262e38] pt-4">
          <div className="text-sm font-medium">Optional family viewer</div>
          <p className="mt-1 text-xs text-[#8b97a6]">A safe login for someone far away: live cameras, clips, and alerts. No settings or arm controls.</p>
          <input name="family_display_name" placeholder="Display name" defaultValue="Family" className="mt-3 w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
          <input name="family_username" placeholder="Username" className="mt-2 w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
          <input name="family_password" type="password" placeholder="Password" className="mt-2 w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
        </div>
        <label className="mt-4 flex items-center gap-2 text-sm">
          <input name="enable_demo" type="checkbox" defaultChecked />
          Start with simulated farm demo cameras
        </label>
        {error && <div className="mt-3 text-sm text-[#e24b4b]">{error}</div>}
        <button disabled={busy} className="mt-5 w-full rounded-md bg-[#3d9cf0] px-4 py-2 font-medium text-black">
          {busy ? 'Saving…' : 'Create recorder'}
        </button>
      </form>
    </div>
  )
}
