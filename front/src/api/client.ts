import type { ApiResponse } from './types'

const BASE_URL = 'http://localhost:5000'

async function request<T>(path: string, params?: Record<string, string | number | undefined>): Promise<T> {
  const url = new URL(BASE_URL + path)
  if (params) {
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== '') {
        url.searchParams.set(key, String(value))
      }
    }
  }

  const res = await fetch(url.toString())
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}: ${res.statusText}`)
  }

  const json: ApiResponse<T> = await res.json()
  if (!json.success || json.data === null) {
    throw new Error(json.error ?? 'Unknown error')
  }
  return json.data
}

export const api = {
  getSummary: (params?: Record<string, string | undefined>) =>
    request<import('./types').SummaryData>('/api/summary', params),

  getProjects: (params?: Record<string, string | number | undefined>) =>
    request<import('./types').ListProjectsData>('/api/projects', params),

  getProject: (id: number, params?: Record<string, string | number | undefined>) =>
    request<import('./types').ProjectDetail>('/api/projects/detail', { id, ...params }),

  getSession: (uuid: string) =>
    request<import('./types').SessionDetail>(`/api/sessions/${uuid}`),

  getModels: (params?: Record<string, string | undefined>) =>
    request<import('./types').ListModelsData>('/api/models', params),
}
