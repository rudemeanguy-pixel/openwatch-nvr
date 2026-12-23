import { Bell, Camera, Clapperboard, LogOut, Radio, Settings, Shield } from 'lucide-react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import type { ArmMode } from '../types'
import { useEffect, useState } from 'react'

const links = [
  { to: '/', label: 'Live', icon: Radio },
  { to: '/events', label: 'Events', icon: Clapperboard },
  { to: '/cameras', label: 'Cameras', icon: Camera, admin: true },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export function Layout() {
  const { user, setUser, mode, leaveViewer } = useAuth()
  const navigate = useNavigate()
  const [arm, setArm] = useState<ArmMode>('away')

  useEffect(() => {
    void api.arm().then((data) => setArm(data.mode)).catch(() => undefined)
  }, [])

  const armLabel = arm === 'away' ? 'Armed Away' : arm === 'home' ? 'Armed Home' : 'Disarmed'
  const armColor = arm === 'disarmed' ? 'text-[#8b97a6]' : arm === 'home' ? 'text-[#e0a100]' : 'text-[#e24b4b]'

  return (
    <div className="min-h-screen bg-[#090b0e] text-[#e8edf2] md:grid md:grid-cols-[220px_1fr]">
      <aside className="hidden border-r border-[#262e38] bg-[#0d1116] md:flex md:flex-col">
        <div className="flex items-center gap-3 px-5 py-5">
          <div className="grid h-9 w-9 place-items-center rounded-md bg-[#18222c] text-[#3d9cf0]">
            <Shield size={18} />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-wide">OpenWatch</div>
            <div className="text-[11px] uppercase tracking-[0.16em] text-[#8b97a6]">NVR</div>
          </div>
        </div>
        <nav className="flex flex-1 flex-col gap-1 px-3">
          {links
            .filter((link) => !link.admin || user?.role === 'admin')
            .map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                end={link.to === '/'}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-md px-3 py-2 text-sm ${isActive ? 'bg-[#18222c] text-white' : 'text-[#8b97a6] hover:bg-[#141a21] hover:text-white'}`
                }
              >
                <link.icon size={16} />
                {link.label}
              </NavLink>
            ))}
        </nav>
        <div className="border-t border-[#262e38] px-4 py-4 text-xs text-[#8b97a6]">
          <div className={`mb-2 font-medium ${armColor}`}>{armLabel}</div>
          <div>{user?.display_name}</div>
          <div className="uppercase tracking-wide">{user?.role === 'admin' ? 'Admin' : 'Family viewer'}</div>
          <button
            className="mt-3 flex items-center gap-2 text-[#8b97a6] hover:text-white"
            onClick={async () => {
              await api.logout()
              setUser(null)
              if (mode === 'demo' || mode === 'remote') leaveViewer()
              else navigate('/login')
            }}
          >
            <LogOut size={14} /> {mode === 'demo' ? 'Leave demo' : 'Sign out'}
          </button>
        </div>
      </aside>

      <div className="flex min-h-screen flex-col pb-16 md:pb-0">
        {mode === 'demo' && (
          <div className="bg-[#2a2110] px-4 py-2 text-center text-xs text-[#e0a100]">
            Demo — simulated farm footage. Nothing here is a real camera.
          </div>
        )}
        <header className="flex items-center justify-between border-b border-[#262e38] bg-[#0d1116] px-4 py-3 md:px-6">
          <div className="md:hidden">
            <div className="text-sm font-semibold">OpenWatch</div>
            <div className={`text-[11px] ${armColor}`}>{armLabel}</div>
          </div>
          <div className="hidden text-sm text-[#8b97a6] md:block">
            {mode === 'demo' ? 'Simulated farm cameras · browser demo' : 'Farm cameras · local recording · no subscription'}
          </div>
          <div className="flex items-center gap-3 text-xs text-[#8b97a6]">
            <Bell size={14} />
            {user?.display_name}
            <button
              className="md:hidden"
              onClick={async () => {
                await api.logout()
                setUser(null)
                if (mode === 'demo' || mode === 'remote') leaveViewer()
                else navigate('/login')
              }}
            >
              {mode === 'demo' ? 'Leave' : 'Out'}
            </button>
          </div>
        </header>
        <main className="ow-scroll flex-1 overflow-auto p-4 md:p-6">
          <Outlet context={{ arm, setArm }} />
        </main>
      </div>

      <nav className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-4 border-t border-[#262e38] bg-[#0d1116] md:hidden">
        {links
          .filter((link) => !link.admin || user?.role === 'admin')
          .concat(user?.role === 'admin' ? [] : [{ to: '/events', label: 'Events', icon: Clapperboard }])
          .filter((link, index, arr) => arr.findIndex((item) => item.to === link.to) === index)
          .slice(0, 4)
          .map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.to === '/'}
              className={({ isActive }) => `flex flex-col items-center gap-1 py-2 text-[11px] ${isActive ? 'text-white' : 'text-[#8b97a6]'}`}
            >
              <link.icon size={16} />
              {link.label}
            </NavLink>
          ))}
      </nav>
    </div>
  )
}
