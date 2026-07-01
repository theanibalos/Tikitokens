import { useState, useEffect, useCallback } from 'react'
import { api } from '../api/client'
import type { SessionDetail } from '../api/types'

export function useSession(uuid: string) {
  const [data, setData] = useState<SessionDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetch = useCallback(async () => {
    if (!uuid) return
    setLoading(true)
    setError(null)
    try {
      const result = await api.getSession(uuid)
      setData(result)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error desconocido')
    } finally {
      setLoading(false)
    }
  }, [uuid])

  useEffect(() => { fetch() }, [fetch])

  return { data, loading, error, refresh: fetch }
}
