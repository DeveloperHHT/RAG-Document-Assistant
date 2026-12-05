import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, type Status } from './api'

interface StatusValue { status: Status | null; offline: boolean; refresh: () => Promise<void> }

const StatusContext = createContext<StatusValue | null>(null)

export function StatusProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status | null>(null)
  const [offline, setOffline] = useState(false)

  const refresh = useCallback(async () => {
    try {
      setStatus(await api.status())
      setOffline(false)
    } catch {
      setOffline(true)
    }
  }, [])

  useEffect(() => { void refresh() }, [refresh])
  const value = useMemo(() => ({ status, offline, refresh }), [status, offline, refresh])
  return <StatusContext.Provider value={value}>{children}</StatusContext.Provider>
}

export function useStatus(): StatusValue {
  const value = useContext(StatusContext)
  if (!value) throw new Error('useStatus needs a StatusProvider')
  return value
}
