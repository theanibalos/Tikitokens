import { useSearchParams, useNavigate } from 'react-router-dom'
import { useCallback } from 'react'
import { useSessions } from '../hooks/useSessions'
import { useSummary } from '../hooks/useSummary'
import { FilterBar } from '../components/FilterBar'
import { Pagination } from '../components/Pagination'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import { ErrorState } from '../components/ErrorState'
import { ProviderBadge } from '../components/ProviderBadge'

const LIMIT = 50

function fmt(n: number) { return n.toLocaleString() }
function parseDate(d: string) { return d.replace('T', ' ').slice(0, 16) }

export function SessionsPage() {
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()

  const month     = params.get('month')       ?? undefined
  const from_date = params.get('from_date')   ?? undefined
  const to_date   = params.get('to_date')     ?? undefined
  const provider  = params.get('agent_id') ?? ''
  const offset    = Number(params.get('offset') ?? 0)

  const { data: summary } = useSummary({ month, from_date, to_date })
  const { data, loading, error, refresh } = useSessions({
    agent_id: provider || undefined,
    month, from_date, to_date,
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
          <h1 className="text-lg font-semibold text-text-primary">Sesiones</h1>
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

      {loading && <LoadingSkeleton rows={10} />}
      {error && <ErrorState message={error} onRetry={refresh} />}

      {!loading && !error && data && (
        <>
          <div className="overflow-x-auto rounded-lg border border-border">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border bg-bg-elevated">
                  <th className="px-3 py-2 text-left text-xs text-text-muted">Fecha</th>
                  <th className="px-3 py-2 text-left text-xs text-text-muted">Proyecto</th>
                  <th className="px-3 py-2 text-left text-xs text-text-muted">Agente</th>
                  <th className="px-3 py-2 text-left text-xs text-text-muted">Modelo</th>
                  <th className="px-3 py-2 text-right text-xs text-text-muted">Msgs</th>
                  <th className="px-3 py-2 text-right text-xs text-text-muted">Input</th>
                  <th className="px-3 py-2 text-right text-xs text-text-muted">Output</th>
                  <th className="px-3 py-2 text-right text-xs text-text-muted">Cache</th>
                  <th className="px-3 py-2 text-right text-xs text-text-muted">Costo</th>
                </tr>
              </thead>
              <tbody>
                {data.sessions.map((s, i) => (
                  <tr
                    key={s.uuid}
                    onClick={() => navigate(`/sessions/detail?uuid=${s.uuid}`)}
                    className={`cursor-pointer border-b border-border last:border-0 hover:bg-bg-elevated transition-colors ${i % 2 !== 0 ? 'bg-bg-surface/30' : ''}`}
                  >
                    <td className="px-3 py-2 font-mono text-xs text-text-secondary">{parseDate(s.date)}</td>
                    <td className="px-3 py-2 text-text-primary truncate max-w-[150px]" title={s.project_name}>
                      {s.project_name}
                    </td>
                    <td className="px-3 py-2"><ProviderBadge providerId={s.agent_id} /></td>
                    <td className="px-3 py-2 text-text-secondary text-xs">{s.model_id}</td>
                    <td className="px-3 py-2 text-right text-text-secondary">{s.user_messages + s.ai_messages}</td>
                    <td className="px-3 py-2 text-right text-text-secondary">{fmt(s.input_tokens)}</td>
                    <td className="px-3 py-2 text-right text-text-secondary">{fmt(s.output_tokens)}</td>
                    <td className="px-3 py-2 text-right text-text-secondary">{fmt(s.cache_write_tokens + s.cache_read_tokens)}</td>
                    <td className="px-3 py-2 text-right font-mono text-text-primary">${s.total_cost.toFixed(4)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination total={data.total} limit={data.limit} offset={data.offset} onChange={o => update({ offset: String(o) })} />
        </>
      )}
    </div>
  )
}
