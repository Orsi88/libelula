import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router'
import { get, type Me } from './api'

type Session = { me: Me | null; loading: boolean; reload: () => Promise<void> }
const Ctx = createContext<Session>({ me: null, loading: true, reload: async () => undefined })

export function SessionProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null)
  const [loading, setLoading] = useState(true)
  const reload = useCallback(async () => {
    setLoading(true)
    setMe(await get<Me>('/auth/me').catch(() => null))
    setLoading(false)
  }, [])
  useEffect(() => {
    void reload()
  }, [reload])
  return <Ctx.Provider value={{ me, loading, reload }}>{children}</Ctx.Provider>
}

export const useSession = () => useContext(Ctx)

/** Signed in, and with the temporary password already changed (RN-AUTH-02). */
export function RequireSession({ children }: { children: ReactNode }) {
  const { me, loading } = useSession()
  const location = useLocation()
  if (loading) return <p className="loading" role="status" style={{ padding: 32 }}>Carregando…</p>
  if (!me) return <Navigate to="/entrar" replace />
  if (me.must_change_password && location.pathname !== '/trocar-senha') return <Navigate to="/trocar-senha" replace />
  return children
}

/** Admin area. The API checks it too; this only avoids showing screens that would answer 403. */
export function RequireAdmin() {
  const { me } = useSession()
  return me?.is_admin ? <Outlet /> : <p className="error-text">Esta área é só para Admin.</p>
}
