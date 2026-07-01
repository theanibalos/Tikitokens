import { useSearchParams, Link } from 'react-router-dom'
import { useSession } from '../hooks/useSession'
import { TokenBar } from '../components/TokenBar'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import { ErrorState } from '../components/ErrorState'
import { ProviderBadge } from '../components/ProviderBadge'

function fmt(n: number) { return n.toLocaleString() }
function parseDate(d: string) { return d.replace('T', ' ').slice(0, 16) }

export function SessionPage() {
  const [params] = useSearchParams()
  const uuid = params.get('uuid') ?? ''

  const { data, loading, error, refresh } = useSession(uuid)

  return (
    <div className="space-y-6">
      <Link to="/sessions" className="text-sm text-text-muted hover:text-text-secondary transition-colors">
        ← Volver a sesiones
      </Link>

      {loading && <LoadingSkeleton rows={4} />}
      {error && <ErrorState message={error} onRetry={refresh} />}

      {data && (
        <>
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <h1 className="text-lg font-semibold text-text-primary font-mono">{data.uuid}</h1>
              <p className="text-sm text-text-muted mt-0.5">
                <Link
                  to={`/projects/detail?id=${data.project_id}`}
                  className="hover:text-text-secondary transition-colors"
                >
                  {data.project_name}
                </Link>
                <span className="mx-2">·</span>
                {parseDate(data.date)}
              </p>
            </div>
            <ProviderBadge providerId={data.agent_id} />
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {[
              { label: 'Costo total', value: `$${data.total_cost.toFixed(6)}` },
              { label: 'Modelo', value: data.model_id },
              { label: 'Mensajes usuario', value: fmt(data.user_messages) },
              { label: 'Mensajes IA', value: fmt(data.ai_messages) },
            ].map(({ label, value }) => (
              <div key={label} className="bg-bg-surface border border-border rounded-lg p-3">
                <p className="text-xs text-text-muted mb-1">{label}</p>
                <p className="text-sm font-semibold text-text-primary font-mono">{value}</p>
              </div>
            ))}
          </div>

          <section>
            <h2 className="text-sm font-medium text-text-secondary mb-3">Distribución de tokens</h2>
            <div className="bg-bg-surface border border-border rounded-lg p-4">
              <TokenBar data={data} />
            </div>
          </section>

          <section>
            <h2 className="text-sm font-medium text-text-secondary mb-3">Detalle de tokens</h2>
            <div className="overflow-x-auto rounded-lg border border-border">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border bg-bg-elevated">
                    <th className="px-3 py-2 text-left text-xs text-text-muted">Tipo</th>
                    <th className="px-3 py-2 text-right text-xs text-text-muted">Tokens</th>
                  </tr>
                </thead>
                <tbody>
                  {[
                    { label: 'Input', value: data.input_tokens },
                    { label: 'Output', value: data.output_tokens },
                    { label: 'Cache write', value: data.cache_write_tokens },
                    { label: 'Cache read', value: data.cache_read_tokens },
                    { label: 'Thoughts', value: data.thoughts_tokens },
                    { label: 'Tool', value: data.tool_tokens },
                  ].map(({ label, value }, i) => (
                    <tr key={label} className={`border-b border-border last:border-0 ${i % 2 !== 0 ? 'bg-bg-surface/30' : ''}`}>
                      <td className="px-3 py-2 text-text-secondary">{label}</td>
                      <td className="px-3 py-2 text-right font-mono text-text-primary">{fmt(value)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <p className="text-xs text-text-muted">Procesado: {parseDate(data.parsed_at)}</p>
        </>
      )}
    </div>
  )
}
