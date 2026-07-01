interface Filters {
  month?: string
  from_date?: string
  to_date?: string
}

interface Props {
  filters: Filters
  availableMonths: string[]
  onChange: (f: Partial<Filters>) => void
}

export function FilterBar({ filters, availableMonths, onChange }: Props) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      <div className="flex items-center gap-2">
        <label className="text-xs text-text-muted">Mes</label>
        <select
          value={filters.month ?? ''}
          onChange={e => onChange({ month: e.target.value || undefined, from_date: undefined, to_date: undefined })}
          className="bg-bg-surface border border-border rounded px-2 py-1 text-sm text-text-primary focus:outline-none focus:border-accent"
        >
          <option value="">Todos</option>
          {availableMonths.map(m => (
            <option key={m} value={m}>{m}</option>
          ))}
        </select>
      </div>
      <div className="flex items-center gap-2">
        <label className="text-xs text-text-muted">Desde</label>
        <input
          type="date"
          value={filters.from_date ?? ''}
          onChange={e => onChange({ from_date: e.target.value || undefined, month: undefined })}
          className="bg-bg-surface border border-border rounded px-2 py-1 text-sm text-text-primary focus:outline-none focus:border-accent"
        />
      </div>
      <div className="flex items-center gap-2">
        <label className="text-xs text-text-muted">Hasta</label>
        <input
          type="date"
          value={filters.to_date ?? ''}
          onChange={e => onChange({ to_date: e.target.value || undefined, month: undefined })}
          className="bg-bg-surface border border-border rounded px-2 py-1 text-sm text-text-primary focus:outline-none focus:border-accent"
        />
      </div>
      {(filters.month || filters.from_date || filters.to_date) && (
        <button
          onClick={() => onChange({ month: undefined, from_date: undefined, to_date: undefined })}
          className="text-xs text-text-muted hover:text-text-secondary transition-colors"
        >
          Limpiar
        </button>
      )}
    </div>
  )
}
