import { useNavigate } from 'react-router-dom'
import type { ProjectOut } from '../api/types'
import { ProviderBadge } from './ProviderBadge'
import { LoadingSkeleton } from './LoadingSkeleton'
import { ErrorState } from './ErrorState'
import { Pagination } from './Pagination'

type SortBy = 'cost' | 'sessions' | 'last_active' | 'tokens' | 'output_tokens'

interface Props {
  projects: ProjectOut[]
  total: number
  limit: number
  offset: number
  sortBy: string
  loading: boolean
  error: string | null
  onRetry: () => void
  onSort: (s: SortBy) => void
  onPageChange: (offset: number) => void
}

function fmt(n: number) { return n.toLocaleString() }

export function ProjectsTable({ projects, total, limit, offset, sortBy, loading, error, onRetry, onSort, onPageChange }: Props) {
  const navigate = useNavigate()

  if (loading) return <LoadingSkeleton rows={8} />
  if (error) return <ErrorState message={error} onRetry={onRetry} />

  const SortTh = ({ col, label }: { col: SortBy; label: string }) => (
    <th
      onClick={() => onSort(col)}
      className="px-3 py-2 text-right text-xs text-text-muted cursor-pointer hover:text-text-secondary select-none"
    >
      {label}{sortBy === col && <span className="ml-1 text-accent">↓</span>}
    </th>
  )

  return (
    <div>
      <div className="overflow-x-auto rounded-lg border border-border">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border bg-bg-elevated">
              <th className="px-3 py-2 text-left text-xs text-text-muted">Proyecto</th>
              <th className="px-3 py-2 text-left text-xs text-text-muted">Agente</th>
              <SortTh col="sessions" label="Sesiones" />
              <SortTh col="tokens" label="Input" />
              <SortTh col="output_tokens" label="Output" />
              <th className="px-3 py-2 text-right text-xs text-text-muted">Cache</th>
              <SortTh col="last_active" label="Último uso" />
              <SortTh col="cost" label="Costo" />
            </tr>
          </thead>
          <tbody>
            {projects.map((p, i) => (
              <tr
                key={p.id}
                onClick={() => navigate(`/projects/detail?id=${p.id}`)}
                className={`cursor-pointer hover:bg-bg-elevated transition-colors border-b border-border last:border-0 ${i % 2 !== 0 ? 'bg-bg-surface/30' : ''}`}
              >
                <td className="px-3 py-2.5 text-text-primary font-medium truncate max-w-[180px]" title={p.name}>
                  {p.name}
                </td>
                <td className="px-3 py-2.5"><ProviderBadge providerId={p.agent_id} /></td>
                <td className="px-3 py-2.5 text-right text-text-secondary">{fmt(p.session_count)}</td>
                <td className="px-3 py-2.5 text-right text-text-secondary">{fmt(p.input_tokens)}</td>
                <td className="px-3 py-2.5 text-right text-text-secondary">{fmt(p.output_tokens)}</td>
                <td className="px-3 py-2.5 text-right text-text-secondary">{fmt(p.cache_write_tokens + p.cache_read_tokens)}</td>
                <td className="px-3 py-2.5 text-right text-text-secondary">
                  {p.last_active ? p.last_active.slice(0, 10) : '—'}
                </td>
                <td className="px-3 py-2.5 text-right font-mono text-text-primary">
                  ${p.total_cost.toFixed(4)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Pagination total={total} limit={limit} offset={offset} onChange={onPageChange} />
    </div>
  )
}
