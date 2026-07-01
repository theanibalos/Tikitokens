import { useState, useEffect, useCallback } from 'react'
import { api } from '../api/client'
import type { ModelOut, ModelFilters } from '../api/types'

export function useModels(filters: ModelFilters) {
  const [data, setData] = useState<ModelOut[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetch = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const params: Record<string, string | undefined> = {}
      if (filters.provider_id) params.provider_id = filters.provider_id
      if (filters.month) params.month = filters.month
      if (filters.from_date) params.from_date = filters.from_date
      if (filters.to_date) params.to_date = filters.to_date
      const result = await api.getModels(params)
      setData(result.models)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error desconocido')
    } finally {
      setLoading(false)
    }
  }, [filters.provider_id, filters.month, filters.from_date, filters.to_date])

  useEffect(() => { fetch() }, [fetch])

  return { data, loading, error, refresh: fetch }
}
