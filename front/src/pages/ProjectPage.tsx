import { useSearchParams, Link } from 'react-router-dom'
import { useCallback } from 'react'
import { useProject } from '../hooks/useProject'
import { ProjectHeader } from '../components/ProjectHeader'
import { FilterBar } from '../components/FilterBar'
import { ModelBreakdown } from '../components/ModelBreakdown'
import { TokenBar } from '../components/TokenBar'
import { SessionsTable } from '../components/SessionsTable'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import { ErrorState } from '../components/ErrorState'

const LIMIT = 20

export function ProjectPage() {
  const [params, setParams] = useSearchParams()
  const id = Number(params.get('id') ?? 0)

  const month     = params.get('month')     ?? undefined
  const from_date = params.get('from_date') ?? undefined
  const to_date   = params.get('to_date')   ?? undefined
  const offset    = Number(params.get('offset') ?? 0)

  const { data, loading, error, refresh } = useProject(id, { month, from_date, to_date, limit: LIMIT, offset })

  const updateParams = useCallback((updates: Record<string, string | undefined>) => {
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
      <Link to="/" className="text-sm text-text-muted hover:text-text-secondary transition-colors">
        ← Volver al dashboard
      </Link>

      {loading && <LoadingSkeleton rows={3} />}
      {error && <ErrorState message={error} onRetry={refresh} />}

      {data && (
        <>
          <ProjectHeader data={data} />

          <FilterBar
            filters={{ month, from_date, to_date }}
            availableMonths={data.available_months}
            onChange={f => updateParams({
              month:     f.month,
              from_date: f.from_date,
              to_date:   f.to_date,
              offset:    '0',
            })}
          />

          <section>
            <h2 className="text-sm font-medium text-text-secondary mb-3">Distribución de tokens</h2>
            <div className="bg-bg-surface border border-border rounded-lg p-4">
              <TokenBar data={data} />
            </div>
          </section>

          <section>
            <h2 className="text-sm font-medium text-text-secondary mb-3">Por modelo</h2>
            <ModelBreakdown models={data.by_model} />
          </section>

          <section>
            <h2 className="text-sm font-medium text-text-secondary mb-3">
              Sesiones ({data.sessions_total.toLocaleString()})
            </h2>
            <SessionsTable
              sessions={data.sessions}
              total={data.sessions_total}
              limit={data.sessions_limit}
              offset={data.sessions_offset}
              onPageChange={o => updateParams({ offset: String(o) })}
            />
          </section>
        </>
      )}
    </div>
  )
}
