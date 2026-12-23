import { Shield } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { saveDemoMode, saveRemoteMode } from '../runtime'

export function Welcome({ onDemo, onRemote }: { onDemo: () => void; onRemote: (server: string) => void }) {
  const [server, setServer] = useState('')
  const [error, setError] = useState('')
  const httpsPage = window.location.protocol === 'https:'

  const startDemo = () => {
    saveDemoMode()
    onDemo()
  }

  const connect = (event: FormEvent) => {
    event.preventDefault()
    const value = server.trim().replace(/\/+$/, '')
    if (!/^https?:\/\//i.test(value)) {
      setError('Enter the full address, including http:// or https://')
      return
    }
    if (httpsPage && value.startsWith('http://')) {
      setError('This page is served over HTTPS, so the browser will block a plain http:// recorder. Use an https:// address such as a Cloudflare Tunnel URL.')
      return
    }
    saveRemoteMode(value)
    onRemote(value)
  }

  return (
    <div className="grid min-h-screen place-items-center bg-[#090b0e] px-4 py-8 text-[#e8edf2]">
      <div className="w-full max-w-lg rounded-xl border border-[#262e38] bg-[#12161c] p-6">
        <div className="flex items-center gap-3">
          <div className="grid h-11 w-11 place-items-center rounded-md bg-[#18222c] text-[#3d9cf0]">
            <Shield size={22} />
          </div>
          <div>
            <div className="text-xs uppercase tracking-[0.18em] text-[#3d9cf0]">OpenWatch</div>
            <h1 className="text-2xl font-semibold">Watch cameras from this phone or browser</h1>
          </div>
        </div>
        <p className="mt-3 text-sm text-[#8b97a6]">
          Try a simulated farm with no account, or connect to an OpenWatch recorder that is already running on your own computer.
        </p>

        <button onClick={startDemo} className="mt-6 w-full rounded-lg bg-[#3d9cf0] px-4 py-3 text-left text-black">
          <div className="font-semibold">Try the demo</div>
          <div className="text-sm opacity-80">Simulated farm cameras, events, and clips. No login or server needed.</div>
        </button>

        <form onSubmit={connect} className="mt-5 rounded-lg border border-[#262e38] bg-[#0d1116] p-4">
          <div className="font-medium">Connect to my OpenWatch</div>
          <p className="mt-1 text-xs text-[#8b97a6]">
            Enter the address of your recorder. On a home network this can be http://192.168.x.x:8787 in the Android app. A browser page opened over HTTPS needs an https:// tunnel address.
          </p>
          {httpsPage && (
            <p className="mt-2 rounded-md bg-[#2a2110] px-3 py-2 text-xs text-[#e0a100]">
              This page is HTTPS. Browsers block HTTPS pages from calling a plain HTTP address. Use the Cloudflare Tunnel URL from the recorder README, for example https://….trycloudflare.com.
            </p>
          )}
          <input
            value={server}
            onChange={(event) => setServer(event.target.value)}
            placeholder="https://your-tunnel.trycloudflare.com"
            className="mt-3 w-full rounded-md border border-[#2c3642] bg-[#12161c] px-3 py-3"
            inputMode="url"
            autoCapitalize="off"
            autoCorrect="off"
          />
          {error && <div className="mt-2 text-sm text-[#e24b4b]">{error}</div>}
          <button className="mt-3 w-full rounded-md bg-[#18222c] px-4 py-3 text-sm">Connect</button>
        </form>
      </div>
    </div>
  )
}
