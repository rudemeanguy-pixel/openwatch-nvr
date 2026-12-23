import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api } from './api'
import { resetDemoState } from './demo/store'
import { clearViewerChoice, isDemoMode, isRemoteMode, isStaticViewer, probeSelfHostedApi, saveDemoMode } from './runtime'
import type { User } from './types'

type AuthState = {
  ready: boolean
  setupComplete: boolean
  user: User | null
  mode: 'selfhosted' | 'demo' | 'remote' | 'choose'
  refresh: () => Promise<void>
  setUser: (user: User | null) => void
  enterDemo: () => Promise<void>
  enterRemote: (server: string) => Promise<void>
  leaveViewer: () => void
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false)
  const [setupComplete, setSetupComplete] = useState(false)
  const [user, setUser] = useState<User | null>(null)
  const [mode, setMode] = useState<AuthState['mode']>('selfhosted')

  const refresh = async () => {
    if (isStaticViewer) {
      if (isDemoMode()) {
        setMode('demo')
        setSetupComplete(true)
        setUser((await api.session()).user)
        setReady(true)
        return
      }
      if (isRemoteMode()) {
        setMode('remote')
        try {
          const status = await api.setupStatus()
          setSetupComplete(status.setup_complete)
          if (!status.setup_complete) {
            setUser(null)
            setReady(true)
            return
          }
          const session = await api.session()
          setUser(session.user)
        } catch {
          setSetupComplete(true)
          setUser(null)
        }
        setReady(true)
        return
      }
      const hosted = await probeSelfHostedApi()
      if (hosted) {
        setMode('selfhosted')
      } else {
        setMode('choose')
        setSetupComplete(true)
        setUser(null)
        setReady(true)
        return
      }
    } else {
      setMode('selfhosted')
    }

    const status = await api.setupStatus()
    setSetupComplete(status.setup_complete)
    if (!status.setup_complete) {
      setUser(null)
      setReady(true)
      return
    }
    const session = await api.session()
    setUser(session.user)
    setReady(true)
  }

  useEffect(() => {
    void refresh()
  }, [])

  const enterDemo = async () => {
    saveDemoMode()
    resetDemoState()
    setReady(false)
    await refresh()
  }

  const enterRemote = async (server: string) => {
    setReady(false)
    try {
      const response = await fetch(`${server.replace(/\/+$/, '')}/api/health`)
      if (!response.ok) throw new Error('Recorder did not respond')
    } catch {
      clearViewerChoice()
      setMode('choose')
      setReady(true)
      window.alert(
        'Could not reach that OpenWatch recorder. If this page is HTTPS, the recorder address must also be HTTPS. The recorder must list this viewer origin in OPENWATCH_CORS_ORIGINS.',
      )
      return
    }
    await refresh()
  }

  const leaveViewer = () => {
    clearViewerChoice()
    setUser(null)
    setMode('choose')
    setReady(true)
  }

  const value = useMemo(
    () => ({ ready, setupComplete, user, mode, refresh, setUser, enterDemo, enterRemote, leaveViewer }),
    [ready, setupComplete, user, mode],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('AuthProvider missing')
  return ctx
}
