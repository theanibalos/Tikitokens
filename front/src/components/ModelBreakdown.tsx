import type { ModelStats } from '../api/types'
import { ProviderBadge } from './ProviderBadge'

interface Props {
  models: ModelStats[]
}

function fmt(n: number) { return n.toLocaleString() }

export function ModelBreakdown({ models }: Props) {
  if (models.length === 0) {
    return <p className="text-text-muted text-sm">Sin datos de modelos.</p>
  }

  const hasCacheWrite = models.some(m => m.cache_write_tokens > 0)
  const hasCacheRead  = models.some(m => m.cache_read_tokens > 0)
  const hasThoughts   = models.some(m => m.thoughts_tokens > 0)
  const hasTool       = models.some(m => m.tool_tokens > 0)

  return (
    <div className="overflow-x-auto rounded-lg border border-border">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border bg-bg-elevated">
            <th className="px-3 py-2 text-left text-xs text-text-muted">Modelo</th>
            <th className="px-3 py-2 text-left text-xs text-text-muted">Agente</th>
            <th className="px-3 py-2 text-right text-xs text-text-muted">Sesiones</th>
            <th className="px-3 py-2 text-right text-xs text-text-muted">Mensajes</th>
            <th className="px-3 py-2 text-right text-xs text-text-muted">Input</th>
            <th className="px-3 py-2 text-right text-xs text-text-muted">Output</th>
            {hasCacheWrite && <th className="px-3 py-2 text-right text-xs text-text-muted">Cache W</th>}
            {hasCacheRead  && <th className="px-3 py-2 text-right text-xs text-text-muted">Cache R</th>}
            {hasThoughts   && <th className="px-3 py-2 text-right text-xs text-text-muted">Thoughts</th>}
            {hasTool       && <th className="px-3 py-2 text-right text-xs text-text-muted">Tool</th>}
            <th className="px-3 py-2 text-right text-xs text-text-muted">Costo</th>
          </tr>
        </thead>
        <tbody>
          {models.map(m => (
            <tr key={m.model_id} className="border-b border-border last:border-0 hover:bg-bg-elevated transition-colors">
              <td className="px-3 py-2.5 text-text-primary font-medium">{m.model_id}</td>
              <td className="px-3 py-2.5"><ProviderBadge providerId={m.agent_id} /></td>
              <td className="px-3 py-2.5 text-right text-text-secondary">{fmt(m.sessions)}</td>
              <td className="px-3 py-2.5 text-right text-text-secondary">{fmt(m.messages)}</td>
              <td className="px-3 py-2.5 text-right text-text-secondary">{fmt(m.input_tokens)}</td>
              <td className="px-3 py-2.5 text-right text-text-secondary">{fmt(m.output_tokens)}</td>
              {hasCacheWrite && <td className="px-3 py-2.5 text-right text-text-secondary">{fmt(m.cache_write_tokens)}</td>}
              {hasCacheRead  && <td className="px-3 py-2.5 text-right text-text-secondary">{fmt(m.cache_read_tokens)}</td>}
              {hasThoughts   && <td className="px-3 py-2.5 text-right text-text-secondary">{fmt(m.thoughts_tokens)}</td>}
              {hasTool       && <td className="px-3 py-2.5 text-right text-text-secondary">{fmt(m.tool_tokens)}</td>}
              <td className="px-3 py-2.5 text-right font-mono text-text-primary">${m.total_cost.toFixed(4)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
