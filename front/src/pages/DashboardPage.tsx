import { useSearchParams, useNavigate } from 'react-router-dom'
import { useCallback } from 'react'
import { useSummary } from '../hooks/useSummary'
import { SummaryCards } from '../components/SummaryCards'
import { FilterBar } from '../components/FilterBar'
import { ProviderBadge } from '../components/ProviderBadge'

export function DashboardPage() {
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()

  const month     = params.get('month')     ?? undefined
  const from_date = params.get('from_date') ?? undefined
  const to_date   = params.get('to_date')   ?? undefined

  const { data, loading, error, refresh } = useSummary({ month, from_date, to_date })

  const update = useCallback((updates: Record<string, string | undefined>) => {
    setParams(prev => {
      const next = new URLSearchParams(prev)
      for (const [k, v] of Object.entries(updates)) {
        if (v === undefined) next.delete(k)
        else next.set(k, v)
      }
      return next
    })
  }, [setParams])

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-lg font-semibold text-text-primary">Resumen</h1>
        <FilterBar
          filters={{ month, from_date, to_date }}
          availableMonths={data?.available_months ?? []}
          onChange={f => update({ month: f.month, from_date: f.from_date, to_date: f.to_date })}
        />
      </div>

      <SummaryCards data={data} loading={loading} error={error} onRetry={refresh} />

      {data && data.by_agent && Object.keys(data.by_agent).length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {Object.entries(data.by_agent).map(([pid, ps]) => (
            <div key={pid} className="bg-bg-surface border border-border rounded-lg p-4 space-y-2">
              <div className="flex items-center gap-2">
                <ProviderBadge providerId={pid} />
                <span className="text-xs text-text-muted">{ps.projects} proyectos · {ps.sessions} sesiones</span>
              </div>
              <div className="text-xl font-semibold font-mono text-text-primary">${ps.cost.toFixed(4)}</div>
              <div className="flex gap-4 text-xs text-text-muted">
                <span>Input: {ps.tokens.input.toLocaleString()}</span>
                <span>Output: {ps.tokens.output.toLocaleString()}</span>
                <span>Cache: {(ps.tokens.cache_write + ps.tokens.cache_read).toLocaleString()}</span>
              </div>
            </div>
          ))}
        </div>
      )}

      {data && data.top_projects.length > 0 && (
        <div className="bg-bg-surface border border-border rounded-lg p-4">
          <h2 className="text-sm font-medium text-text-secondary mb-3">Top proyectos por costo</h2>
          <div className="space-y-2">
            {data.top_projects.map(p => {
              const maxCost = data.top_projects[0]?.cost ?? 1
              const pct = (p.cost / maxCost) * 100
              return (
                <div
                  key={p.id}
                  className="space-y-1 cursor-pointer"
                  onClick={() => navigate(`/projects/detail?id=${p.id}`)}
                >
                  <div className="flex justify-between text-xs">
                    <span className="flex items-center gap-2">
                      <ProviderBadge providerId={p.agent_id} />
                      <span className="text-text-secondary truncate max-w-[200px]">{p.name}</span>
                    </span>
                    <span className="text-text-primary font-mono">${p.cost.toFixed(4)}</span>
                  </div>
                  <div className="h-1.5 bg-bg-elevated rounded overflow-hidden">
                    <div className="h-full bg-accent rounded" style={{ width: `${pct}%` }} />
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}
