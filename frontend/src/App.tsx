import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth'
import { Layout } from './components/Layout'
import { Cameras } from './pages/Cameras'
import { Events } from './pages/Events'
import { Live } from './pages/Live'
import { Login } from './pages/Login'
import { Onboarding } from './pages/Onboarding'
import { Settings } from './pages/Settings'
import { Welcome } from './pages/Welcome'

export default function App() {
  const { ready, setupComplete, user, mode, enterDemo, enterRemote } = useAuth()
  if (!ready) {
    return <div className="grid min-h-screen place-items-center bg-[#090b0e] text-sm text-[#8b97a6]">Starting OpenWatch…</div>
  }
  if (mode === 'choose') {
    return <Welcome onDemo={() => void enterDemo()} onRemote={(server) => void enterRemote(server)} />
  }
  if (!setupComplete) return <Onboarding />
  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    )
  }
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Live />} />
        <Route path="/events" element={<Events />} />
        <Route path="/cameras" element={<Cameras />} />
        <Route path="/settings" element={<Settings />} />
      </Route>
      <Route path="/login" element={<Navigate to="/" replace />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
