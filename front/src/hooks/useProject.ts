import { useState, useEffect, useCallback } from 'react'
import { api } from '../api/client'
import type { ProjectDetail, ProjectDetailFilters } from '../api/types'

export function useProject(id: number, filters: ProjectDetailFilters) {
  const [data, setData] = useState<ProjectDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetch = useCallback(async () => {
    if (!id) return
    setLoading(true)
    setError(null)
    try {
      const params: Record<string, string | number | undefined> = {}
      if (filters.month) params.month = filters.month
      if (filters.from_date) params.from_date = filters.from_date
      if (filters.to_date) params.to_date = filters.to_date
      if (filters.limit !== undefined) params.limit = filters.limit
      if (filters.offset !== undefined) params.offset = filters.offset
      const result = await api.getProject(id, params)
      setData(result)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error desconocido')
    } finally {
      setLoading(false)
    }
  }, [id, filters.month, filters.from_date, filters.to_date, filters.limit, filters.offset])

  useEffect(() => { fetch() }, [fetch])

  return { data, loading, error, refresh: fetch }
}
