import type { ProjectDetail } from '../api/types'
import { ProviderBadge } from './ProviderBadge'

interface Props {
  data: ProjectDetail
}

export function ProjectHeader({ data }: Props) {
  return (
    <div className="flex flex-wrap items-start gap-4 justify-between">
      <div>
        <div className="flex items-center gap-3 mb-1">
          <h1 className="text-xl font-semibold text-text-primary">{data.name}</h1>
          <ProviderBadge providerId={data.agent_id} />
        </div>
        <div className="flex gap-6 text-sm text-text-secondary">
          <span>{data.session_count.toLocaleString()} sesiones</span>
          {data.last_active && <span>Último uso: {data.last_active.slice(0, 10)}</span>}
        </div>
      </div>
      <div className="text-right">
        <div className="text-xs text-text-muted">Costo total</div>
        <div className="text-2xl font-semibold font-mono text-text-primary">
          ${data.total_cost.toFixed(4)}
        </div>
      </div>
    </div>
  )
}
