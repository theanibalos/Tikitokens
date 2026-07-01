import { useSearchParams } from 'react-router-dom'
import { useCallback } from 'react'
import { useProjects } from '../hooks/useProjects'
import { useSummary } from '../hooks/useSummary'
import { ProjectsTable } from '../components/ProjectsTable'
import { FilterBar } from '../components/FilterBar'

const LIMIT = 20

export function ProjectsPage() {
  const [params, setParams] = useSearchParams()

  const month     = params.get('month')       ?? undefined
  const from_date = params.get('from_date')   ?? undefined
  const to_date   = params.get('to_date')     ?? undefined
  const provider  = params.get('agent_id') ?? ''
  const sortBy    = params.get('sort_by')     ?? 'cost'
  const offset    = Number(params.get('offset') ?? 0)

  const { data: summary } = useSummary({ month, from_date, to_date })
  const { data, loading, error, refresh } = useProjects({
    month, from_date, to_date,
    agent_id: provider || undefined,
    sort_by: sortBy,
    limit: LIMIT,
    offset,
  })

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
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <h1 className="text-lg font-semibold text-text-primary">Proyectos</h1>
          {data && (
            <span className="text-sm text-text-muted">({data.total.toLocaleString()})</span>
          )}
        </div>
        <FilterBar
          filters={{ month, from_date, to_date }}
          availableMonths={summary?.available_months ?? []}
          onChange={f => update({ month: f.month, from_date: f.from_date, to_date: f.to_date, offset: '0' })}
        />
      </div>

      <div className="flex flex-wrap gap-2">
        <button
          onClick={() => update({ agent_id: undefined, offset: '0' })}
          className={`px-3 py-1 text-sm rounded border transition-colors ${
            provider === ''
              ? 'border-accent bg-accent/20 text-accent'
              : 'border-border bg-bg-surface text-text-secondary hover:text-text-primary'
          }`}
        >
          Todos
        </button>
        {Object.keys(summary?.by_agent ?? {}).map(agentId => (
          <button
            key={agentId}
            onClick={() => update({ agent_id: agentId, offset: '0' })}
            className={`px-3 py-1 text-sm rounded border transition-colors ${
              provider === agentId
                ? 'border-accent bg-accent/20 text-accent'
                : 'border-border bg-bg-surface text-text-secondary hover:text-text-primary'
            }`}
          >
            {agentId}
          </button>
        ))}
      </div>

      <ProjectsTable
        projects={data?.projects ?? []}
        total={data?.total ?? 0}
        limit={LIMIT}
        offset={offset}
        sortBy={sortBy}
        loading={loading}
        error={error}
        onRetry={refresh}
        onSort={s => update({ sort_by: s, offset: '0' })}
        onPageChange={o => update({ offset: String(o) })}
      />
    </div>
  )
}
