import { useNavigate } from 'react-router-dom'
import type { SessionOut } from '../api/types'
import { Pagination } from './Pagination'

interface Props {
  sessions: SessionOut[]
  total: number
  limit: number
  offset: number
  onPageChange: (offset: number) => void
}

function fmt(n: number) { return n.toLocaleString() }

function parseDate(d: string): string {
  return d.replace('T', ' ').slice(0, 16)
}

export function SessionsTable({ sessions, total, limit, offset, onPageChange }: Props) {
  const navigate = useNavigate()

  if (sessions.length === 0) {
    return <p className="text-text-muted text-sm">Sin sesiones.</p>
  }

  return (
    <div>
      <div className="overflow-x-auto rounded-lg border border-border">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border bg-bg-elevated">
              <th className="px-3 py-2 text-left text-xs text-text-muted">Fecha</th>
              <th className="px-3 py-2 text-left text-xs text-text-muted">Modelo</th>
              <th className="px-3 py-2 text-right text-xs text-text-muted">Msgs</th>
              <th className="px-3 py-2 text-right text-xs text-text-muted">Input</th>
              <th className="px-3 py-2 text-right text-xs text-text-muted">Output</th>
              <th className="px-3 py-2 text-right text-xs text-text-muted">Cache</th>
              <th className="px-3 py-2 text-right text-xs text-text-muted">Costo</th>
            </tr>
          </thead>
          <tbody>
            {sessions.map((s, i) => (
              <tr key={s.uuid} onClick={() => navigate(`/sessions/detail?uuid=${s.uuid}`)} className={`cursor-pointer border-b border-border last:border-0 hover:bg-bg-elevated transition-colors ${i % 2 !== 0 ? 'bg-bg-surface/30' : ''}`}>
                <td className="px-3 py-2 text-text-secondary font-mono text-xs">{parseDate(s.date)}</td>
                <td className="px-3 py-2 text-text-primary">{s.model_id}</td>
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
      <Pagination total={total} limit={limit} offset={offset} onChange={onPageChange} />
    </div>
  )
}
