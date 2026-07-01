import { useState, useEffect, useCallback } from 'react'
import { useSSERefresh } from './useSSE'

interface SessionListItem {
  uuid: string
  project_id: number
  project_name: string
  agent_id: string
  model_id: string
  date: string
  month: string
  user_messages: number
  ai_messages: number
  input_tokens: number
  output_tokens: number
  cache_write_tokens: number
  cache_read_tokens: number
  thoughts_tokens: number
  tool_tokens: number
  total_cost: number
}

interface SessionsData {
  sessions: SessionListItem[]
  total: number
  limit: number
  offset: number
}

interface Filters {
  agent_id?: string
  month?: string
  from_date?: string
  to_date?: string
  limit?: number
  offset?: number
}

const BASE_URL = 'http://localhost:5000'

export function useSessions(filters: Filters) {
  const [data, setData] = useState<SessionsData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetchData = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const url = new URL(`${BASE_URL}/api/sessions`)
      if (filters.agent_id) url.searchParams.set('agent_id', filters.agent_id)
      if (filters.month)       url.searchParams.set('month', filters.month)
      if (filters.from_date)   url.searchParams.set('from_date', filters.from_date)
      if (filters.to_date)     url.searchParams.set('to_date', filters.to_date)
      if (filters.limit  !== undefined) url.searchParams.set('limit',  String(filters.limit))
      if (filters.offset !== undefined) url.searchParams.set('offset', String(filters.offset))

      const res = await fetch(url.toString())
      const json = await res.json()
      if (!json.success) throw new Error(json.error ?? 'Error')
      setData(json.data)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error desconocido')
    } finally {
      setLoading(false)
    }
  }, [filters.agent_id, filters.month, filters.from_date, filters.to_date, filters.limit, filters.offset])

  useEffect(() => { fetchData() }, [fetchData])
  useSSERefresh(fetchData)

  return { data, loading, error, refresh: fetchData }
}

export type { SessionListItem }
