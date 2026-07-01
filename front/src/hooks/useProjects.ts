import { useState, useEffect, useCallback } from 'react'
import { api } from '../api/client'
import type { ListProjectsData, ProjectFilters } from '../api/types'
import { useSSERefresh } from './useSSE'

export function useProjects(filters: ProjectFilters) {
  const [data, setData] = useState<ListProjectsData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetchData = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const params: Record<string, string | number | undefined> = {}
      if (filters.month) params.month = filters.month
      if (filters.from_date) params.from_date = filters.from_date
      if (filters.to_date) params.to_date = filters.to_date
      if (filters.agent_id) params.agent_id = filters.agent_id
      if (filters.sort_by) params.sort_by = filters.sort_by
      if (filters.limit !== undefined) params.limit = filters.limit
      if (filters.offset !== undefined) params.offset = filters.offset
      const result = await api.getProjects(params)
      setData(result)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error desconocido')
    } finally {
      setLoading(false)
    }
  }, [
    filters.month, filters.from_date, filters.to_date,
    filters.agent_id, filters.sort_by, filters.limit, filters.offset,
  ])

  useEffect(() => { fetchData() }, [fetchData])
  useSSERefresh(fetchData)

  return { data, loading, error, refresh: fetchData }
}
