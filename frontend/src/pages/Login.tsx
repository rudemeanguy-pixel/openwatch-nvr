import { useState, type FormEvent } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { getSavedServer } from '../runtime'

export function Login() {
  const { refresh, mode, leaveViewer } = useAuth()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      await api.login(String(form.get('username') || ''), String(form.get('password') || ''))
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign in failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid min-h-screen place-items-center bg-[#090b0e] px-4">
      <form onSubmit={onSubmit} className="w-full max-w-sm rounded-xl border border-[#262e38] bg-[#12161c] p-6">
        <div className="text-xs uppercase tracking-[0.18em] text-[#3d9cf0]">OpenWatch NVR</div>
        <h1 className="mt-1 text-2xl font-semibold">Sign in</h1>
        <p className="mt-2 text-sm text-[#8b97a6]">Use the admin or family viewer account created on this recorder.</p>
        {mode === 'remote' && (
          <p className="mt-2 text-xs text-[#8b97a6]">Connecting to {getSavedServer()}</p>
        )}
        <label className="mt-5 block text-xs text-[#8b97a6]">Username</label>
        <input name="username" required className="mt-1 w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
        <label className="mt-3 block text-xs text-[#8b97a6]">Password</label>
        <input name="password" type="password" required className="mt-1 w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
        {error && <div className="mt-3 text-sm text-[#e24b4b]">{error}</div>}
        <button disabled={busy} className="mt-5 w-full rounded-md bg-[#3d9cf0] px-4 py-2 font-medium text-black">
          {busy ? 'Signing in…' : 'Sign in'}
        </button>
        {mode === 'remote' && (
          <button type="button" className="mt-3 w-full text-sm text-[#8b97a6]" onClick={leaveViewer}>
            Choose a different recorder
          </button>
        )}
      </form>
    </div>
  )
}
