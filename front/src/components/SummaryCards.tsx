import type { SummaryData } from '../api/types'
import { CardSkeleton } from './LoadingSkeleton'
import { ErrorState } from './ErrorState'

interface Props {
  data: SummaryData | null
  loading: boolean
  error: string | null
  onRetry: () => void
}

function Card({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="bg-bg-surface border border-border rounded-lg p-4">
      <div className="text-xs text-text-muted mb-1">{label}</div>
      <div className="text-2xl font-semibold text-text-primary">{value}</div>
      {sub && <div className="text-xs text-text-muted mt-1">{sub}</div>}
    </div>
  )
}

export function SummaryCards({ data, loading, error, onRetry }: Props) {
  if (loading) {
    return (
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[0, 1, 2, 3].map(i => <CardSkeleton key={i} />)}
      </div>
    )
  }
  if (error) return <ErrorState message={error} onRetry={onRetry} />
  if (!data) return null

  const t = data.total.tokens
  const inputFmt  = t.input.toLocaleString()
  const outputFmt = t.output.toLocaleString()
  const cacheFmt  = (t.cache_write + t.cache_read).toLocaleString()

  return (
    <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
      <Card label="Proyectos"   value={data.total.projects.toLocaleString()} />
      <Card label="Sesiones"    value={data.total.sessions.toLocaleString()} />
      <Card
        label="Tokens (I / O / C)"
        value={`${inputFmt}`}
        sub={`Output: ${outputFmt} · Cache: ${cacheFmt}`}
      />
      <Card label="Costo total" value={`$${data.total.cost.toFixed(4)}`} />
    </div>
  )
}
