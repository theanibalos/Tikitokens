import { useSearchParams } from 'react-router-dom'
import { useCallback } from 'react'
import { useModels } from '../hooks/useModels'
import { ProviderBadge } from '../components/ProviderBadge'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import { ErrorState } from '../components/ErrorState'

const PROVIDERS = ['', 'claude', 'gemini'] as const
const PROVIDER_LABELS: Record<string, string> = { '': 'Todos', claude: 'Claude', gemini: 'Gemini' }

function fmt(n: number) { return n.toLocaleString() }
function price(n: number) { return `$${n.toFixed(4)}` }

export function ModelsPage() {
  const [params, setParams] = useSearchParams()
  const provider = params.get('provider_id') ?? ''

  const { data, loading, error, refresh } = useModels({ provider_id: provider || undefined })

  const setProvider = useCallback((p: string) => {
    setParams(prev => {
      const next = new URLSearchParams(prev)
      if (p) next.set('provider_id', p)
      else next.delete('provider_id')
      return next
    })
  }, [setParams])

  const hasCacheWrite = data.some(m => m.cache_write_tokens > 0)
  const hasCacheRead  = data.some(m => m.cache_read_tokens > 0)
  const hasThoughts   = data.some(m => m.thoughts_tokens > 0)
  const hasTool       = data.some(m => m.tool_tokens > 0)

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <h1 className="text-lg font-semibold text-text-primary">Modelos</h1>
        <div className="flex gap-2">
          {PROVIDERS.map(p => (
            <button
              key={p}
              onClick={() => setProvider(p)}
              className={`px-3 py-1 text-sm rounded border transition-colors ${
                provider === p
                  ? 'border-accent bg-accent/20 text-accent'
                  : 'border-border bg-bg-surface text-text-secondary hover:text-text-primary'
              }`}
            >
              {PROVIDER_LABELS[p]}
            </button>
          ))}
        </div>
      </div>

      {loading && <LoadingSkeleton rows={6} />}
      {error && <ErrorState message={error} onRetry={refresh} />}

      {!loading && !error && (
        <div className="overflow-x-auto rounded-lg border border-border">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border bg-bg-elevated">
                <th className="px-3 py-2 text-left text-xs text-text-muted">Modelo</th>
                <th className="px-3 py-2 text-left text-xs text-text-muted">Provider</th>
                <th className="px-3 py-2 text-right text-xs text-text-muted">P. Input/M</th>
                <th className="px-3 py-2 text-right text-xs text-text-muted">P. Output/M</th>
                <th className="px-3 py-2 text-right text-xs text-text-muted">P. Cache/M</th>
                <th className="px-3 py-2 text-right text-xs text-text-muted">Sesiones</th>
                <th className="px-3 py-2 text-right text-xs text-text-muted">Proyectos</th>
                <th className="px-3 py-2 text-right text-xs text-text-muted">Input</th>
                <th className="px-3 py-2 text-right text-xs text-text-muted">Output</th>
                {hasCacheWrite && <th className="px-3 py-2 text-right text-xs text-text-muted">Cache W</th>}
                {hasCacheRead  && <th className="px-3 py-2 text-right text-xs text-text-muted">Cache R</th>}
                {hasThoughts   && <th className="px-3 py-2 text-right text-xs text-text-muted">Thoughts</th>}
                {hasTool       && <th className="px-3 py-2 text-right text-xs text-text-muted">Tool</th>}
                <th className="px-3 py-2 text-right text-xs text-text-muted">Costo total</th>
              </tr>
            </thead>
            <tbody>
              {data.map((m, i) => (
                <tr key={m.id} className={`border-b border-border last:border-0 hover:bg-bg-elevated transition-colors ${i % 2 !== 0 ? 'bg-bg-surface/30' : ''}`}>
                  <td className="px-3 py-2.5 text-text-primary font-medium">{m.id}</td>
                  <td className="px-3 py-2.5"><ProviderBadge providerId={m.provider_id} /></td>
                  <td className="px-3 py-2.5 text-right font-mono text-text-secondary">{price(m.input_price)}</td>
                  <td className="px-3 py-2.5 text-right font-mono text-text-secondary">{price(m.output_price)}</td>
                  <td className="px-3 py-2.5 text-right font-mono text-text-secondary">{price(m.cache_read_price)}</td>
                  <td className="px-3 py-2.5 text-right text-text-secondary">{fmt(m.session_count)}</td>
                  <td className="px-3 py-2.5 text-right text-text-secondary">{fmt(m.project_count)}</td>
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
      )}
    </div>
  )
}
