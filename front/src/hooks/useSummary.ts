import { useState, useEffect, useCallback } from 'react'
import { api } from '../api/client'
import type { SummaryData, SummaryFilters } from '../api/types'
import { useSSERefresh } from './useSSE'

export function useSummary(filters: SummaryFilters) {
  const [data, setData] = useState<SummaryData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetchData = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const params: Record<string, string | undefined> = {}
      if (filters.month) params.month = filters.month
      if (filters.from_date) params.from_date = filters.from_date
      if (filters.to_date) params.to_date = filters.to_date
      const result = await api.getSummary(params)
      setData(result)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error desconocido')
    } finally {
      setLoading(false)
    }
  }, [filters.month, filters.from_date, filters.to_date])

  useEffect(() => { fetchData() }, [fetchData])
  useSSERefresh(fetchData)

  return { data, loading, error, refresh: fetchData }
}
