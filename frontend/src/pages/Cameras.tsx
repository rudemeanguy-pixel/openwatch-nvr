import { useEffect, useState, type FormEvent } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import type { Camera, Settings } from '../types'

type Wizard = 'arlo' | 'arlo-direct' | 'ring' | 'rtsp' | 'demo' | null

export function Cameras() {
  const { user } = useAuth()
  const [cameras, setCameras] = useState<Camera[]>([])
  const [settings, setSettings] = useState<Settings | null>(null)
  const [wizard, setWizard] = useState<Wizard>(null)
  const [message, setMessage] = useState('')
  const [needs2fa, setNeeds2fa] = useState<'arlo' | 'ring' | null>(null)
  const [direct, setDirect] = useState<{ enabled: boolean; state: string; message: string; cameras: Array<{ serial: string; model: string; state: string }> } | null>(null)

  const load = async () => {
    setCameras(await api.cameras(true))
    setSettings(await api.settings())
    try {
      setDirect(await api.arloDirect())
    } catch {
      setDirect(null)
    }
  }

  useEffect(() => {
    void load()
  }, [])

  if (user?.role !== 'admin') {
    return <div className="text-sm text-[#8b97a6]">Camera setup is limited to the admin account.</div>
  }

  const submitArlo = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    try {
      const result = await api.arloConnect({
        username: form.get('username'),
        password: form.get('password'),
        tfa_type: form.get('tfa_type') || 'email',
      })
      setMessage(String(result.message || ''))
      if (result.needs_2fa) setNeeds2fa('arlo')
      else {
        setNeeds2fa(null)
        if (result.ok) await load()
      }
    } catch (err) {
      setMessage(err instanceof Error ? err.message : 'Arlo sign-in failed')
    }
  }

  const submitRing = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const result = await api.ringConnect({
      username: form.get('username'),
      password: form.get('password'),
    })
    setMessage(String(result.message || ''))
    if (result.needs_2fa) setNeeds2fa('ring')
    else await load()
  }

  const submitRtsp = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    try {
      const result = await api.rtspConnect({
        name: form.get('name'),
        rtsp_url: form.get('rtsp_url'),
        location: form.get('location'),
        onvif_url: form.get('onvif_url'),
        ptz_capable: form.get('ptz_capable') === 'on',
      })
      setMessage(String(result.message || 'RTSP camera added'))
      await load()
    } catch (err) {
      setMessage(err instanceof Error ? err.message : 'RTSP setup failed')
    }
  }

  const submit2fa = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const code = String(new FormData(event.currentTarget).get('code') || '')
    try {
      const result = needs2fa === 'arlo' ? await api.arlo2fa(code) : await api.ring2fa(code)
      setMessage(String(result.message || ''))
      if (result.ok) {
        setNeeds2fa(null)
        await load()
      } else if (!result.needs_2fa) {
        setNeeds2fa(null)
      }
    } catch (err) {
      setMessage(err instanceof Error ? err.message : '2FA submission failed')
    }
  }

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Cameras and bridges</h1>
          <p className="text-sm text-[#8b97a6]">Connect Arlo, Ring, or any RTSP/ONVIF camera. Demo feeds stay available for testing.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button className="rounded-md bg-[#18222c] px-3 py-2 text-sm" onClick={() => setWizard('arlo-direct')}>Arlo direct</button>
          <button className="rounded-md bg-[#18222c] px-3 py-2 text-sm" onClick={() => setWizard('arlo')}>Arlo login</button>
          <button className="rounded-md bg-[#18222c] px-3 py-2 text-sm" onClick={() => setWizard('ring')}>Add Ring</button>
          <button className="rounded-md bg-[#18222c] px-3 py-2 text-sm" onClick={() => setWizard('rtsp')}>Add RTSP</button>
          <button className="rounded-md bg-[#18222c] px-3 py-2 text-sm" onClick={() => setWizard('demo')}>Demo cameras</button>
        </div>
      </div>

      {wizard && (
        <div className="mb-5 rounded-lg border border-[#262e38] bg-[#12161c] p-4">
          {wizard === 'arlo-direct' && (
            <div className="space-y-3">
              <h2 className="font-medium">Arlo direct (no Arlo login)</h2>
              <p className="text-sm text-[#8b97a6]">Experimental and off by default. The recorder pretends to be an Arlo base station on the camera Wi-Fi. No Arlo account or subscription is used.</p>
              <p className="text-sm">Status: <span className="capitalize text-[#3d9cf0]">{direct?.state || 'off'}</span></p>
              <p className="text-xs text-[#e0a100]">{direct?.message}</p>
              <ul className="list-disc space-y-1 pl-5 text-xs text-[#8b97a6]">
                <li>Waiting — listener is on, no camera has registered yet.</li>
                <li>Registered — a camera checked in.</li>
                <li>Streaming — live view is open.</li>
                <li>Unsupported — this model is not known to pair as a base-station camera. VMC3083 is in this group.</li>
              </ul>
              {(direct?.cameras || []).map((camera) => (
                <div key={camera.serial} className="rounded bg-[#0d1116] px-3 py-2 text-sm">{camera.model} · {camera.state}</div>
              ))}
            </div>
          )}
          {wizard === 'arlo' && (
            <form onSubmit={submitArlo} className="space-y-3">
              <h2 className="font-medium">Connect my Arlo</h2>
              <ol className="list-decimal space-y-1 pl-5 text-sm text-[#8b97a6]">
                <li>Create a second free Arlo account. Do not use the owner’s primary login.</li>
                <li>In the official Arlo app, invite that account as a Friend and grant camera access.</li>
                <li>Turn on email or SMS 2FA for the Friend account. OpenWatch will ask for that code here.</li>
                <li>Enter the Friend account below. After the code is accepted, OpenWatch finishes the same sign-in.</li>
                <li>If the password is rejected, wait and try again yourself. If 2FA fails or times out, start a new sign-in to get a new code.</li>
              </ol>
              <p className="text-sm text-[#8b97a6]">{settings?.bridges.arlo.tip}</p>
              <p className="text-xs text-[#e0a100]">{settings?.bridges.arlo.dependency_message}</p>
              <p className="text-xs text-[#8b97a6]">Arlo support uses the unofficial pyaarlo library. Pro 6 (VMC4070) is listed by that library. VMC3083 pan/tilt is not available through pyaarlo 0.8.0.27. Real cameras have not been verified in this project.</p>
              <input name="username" required placeholder="Friend account email" className="w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
              <input name="password" type="password" required placeholder="Password" className="w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
              <select name="tfa_type" className="w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2">
                <option value="email">Send 2FA code by email</option>
                <option value="sms">Send 2FA code by SMS</option>
              </select>
              <button className="rounded-md bg-[#3d9cf0] px-4 py-2 text-sm font-medium text-black">Connect Arlo</button>
            </form>
          )}
          {wizard === 'ring' && (
            <form onSubmit={submitRing} className="space-y-3">
              <h2 className="font-medium">Ring account</h2>
              <p className="text-sm text-[#8b97a6]">Sign in with Ring, then enter the 2FA code from text or email. A saved token is stored locally after the first successful login.</p>
              <p className="text-xs text-[#e0a100]">{settings?.bridges.ring.dependency_message}</p>
              <input name="username" required placeholder="Ring email" className="w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
              <input name="password" type="password" required placeholder="Password" className="w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
              <button className="rounded-md bg-[#3d9cf0] px-4 py-2 text-sm font-medium text-black">Connect Ring</button>
            </form>
          )}
          {wizard === 'rtsp' && (
            <form onSubmit={submitRtsp} className="space-y-3">
              <h2 className="font-medium">RTSP / ONVIF camera</h2>
              <p className="text-sm text-[#8b97a6]">Works with Reolink, Amcrest, Tapo, Wyze RTSP, and other standard streams. OpenWatch checks the stream before saving it. Example: rtsp://user:pass@192.168.1.40:554/stream1</p>
              <input name="name" required placeholder="Camera name" className="w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
              <input name="rtsp_url" required placeholder="rtsp://..." className="w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
              <input name="onvif_url" placeholder="Optional ONVIF device URL" className="w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
              <input name="location" placeholder="Location" className="w-full rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
              <label className="flex items-center gap-2 text-sm"><input name="ptz_capable" type="checkbox" /> This camera supports pan/tilt</label>
              <button className="rounded-md bg-[#3d9cf0] px-4 py-2 text-sm font-medium text-black">Add RTSP camera</button>
            </form>
          )}
          {wizard === 'demo' && (
            <div className="space-y-3">
              <h2 className="font-medium">Simulated demo cameras</h2>
              <p className="text-sm text-[#8b97a6]">Farm Gate (Arlo Pro 6 / VMC4070), Barn Eave PTZ (VMC3083), and Driveway RTSP. Use these to test live view, PTZ, clips, and alerts with no credentials.</p>
              <div className="flex gap-2">
                <button className="rounded-md bg-[#3d9cf0] px-4 py-2 text-sm font-medium text-black" onClick={async () => { await api.demoToggle(true); await load(); setMessage('Demo cameras enabled') }}>Enable demo</button>
                <button className="rounded-md bg-[#18222c] px-4 py-2 text-sm" onClick={async () => { await api.demoToggle(false); await load(); setMessage('Demo cameras hidden') }}>Disable demo</button>
                <button className="rounded-md bg-[#18222c] px-4 py-2 text-sm" onClick={async () => { await api.demoTrigger('person'); setMessage('Demo person event recorded') }}>Simulate person event</button>
              </div>
            </div>
          )}
          {needs2fa && (
            <form onSubmit={submit2fa} className="mt-4 flex gap-2">
              <input name="code" required placeholder="2FA code" className="flex-1 rounded-md border border-[#2c3642] bg-[#0d1116] px-3 py-2" />
              <button className="rounded-md bg-[#3d9cf0] px-4 py-2 text-sm font-medium text-black">Submit code</button>
            </form>
          )}
          {message && <div className="mt-3 text-sm text-[#c5ced6]">{message}</div>}
        </div>
      )}

      <div className="space-y-2">
        {cameras.map((camera) => (
          <div key={camera.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#262e38] bg-[#12161c] px-4 py-3">
            <div>
              <div className="font-medium">{camera.name}</div>
              <div className="text-xs text-[#8b97a6]">{camera.adapter_type} · {camera.model} · {camera.location || 'No location'} · {camera.enabled ? 'Enabled' : 'Disabled'}</div>
            </div>
            <div className="flex gap-2 text-xs">
              <button
                className="rounded bg-[#18222c] px-2 py-1"
                onClick={async () => {
                  await api.updateCamera(camera.id, { motion_enabled: !camera.motion_enabled })
                  await load()
                }}
              >
                Motion {camera.motion_enabled ? 'on' : 'off'}
              </button>
              <button
                className="rounded bg-[#18222c] px-2 py-1"
                onClick={async () => {
                  await api.updateCamera(camera.id, { alerts_enabled: !camera.alerts_enabled })
                  await load()
                }}
              >
                Alerts {camera.alerts_enabled ? 'on' : 'off'}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
