interface TokenData {
  input_tokens: number
  output_tokens: number
  cache_write_tokens: number
  cache_read_tokens: number
  thoughts_tokens: number
  tool_tokens: number
}

const segments = [
  { key: 'input_tokens' as const,       label: 'Input',       color: 'bg-accent' },
  { key: 'output_tokens' as const,      label: 'Output',      color: 'bg-green' },
  { key: 'cache_write_tokens' as const, label: 'Cache W',     color: 'bg-yellow' },
  { key: 'cache_read_tokens' as const,  label: 'Cache R',     color: 'bg-yellow/50' },
  { key: 'thoughts_tokens' as const,    label: 'Thoughts',    color: 'bg-red/70' },
  { key: 'tool_tokens' as const,        label: 'Tool',        color: 'bg-text-muted' },
]

function fmt(n: number) {
  return n.toLocaleString('es-ES')
}

export function TokenBar({ data }: { data: TokenData }) {
  const total = segments.reduce((s, seg) => s + data[seg.key], 0)
  if (total === 0) return <div className="text-xs text-text-muted">Sin tokens</div>

  return (
    <div className="space-y-2">
      <div className="flex h-3 rounded overflow-hidden gap-px">
        {segments.map(seg => {
          const pct = (data[seg.key] / total) * 100
          if (pct < 0.5) return null
          return (
            <div
              key={seg.key}
              className={`${seg.color} transition-all`}
              style={{ width: `${pct}%` }}
              title={`${seg.label}: ${fmt(data[seg.key])}`}
            />
          )
        })}
      </div>
      <div className="flex flex-wrap gap-x-4 gap-y-1">
        {segments.map(seg => {
          if (!data[seg.key]) return null
          return (
            <span key={seg.key} className="flex items-center gap-1 text-xs text-text-secondary">
              <span className={`w-2 h-2 rounded-sm inline-block ${seg.color}`} />
              {seg.label}: {fmt(data[seg.key])}
            </span>
          )
        })}
      </div>
    </div>
  )
}
