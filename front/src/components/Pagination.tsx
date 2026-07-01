interface Props {
  total: number
  limit: number
  offset: number
  onChange: (offset: number) => void
}

export function Pagination({ total, limit, offset, onChange }: Props) {
  const page = Math.floor(offset / limit)
  const totalPages = Math.ceil(total / limit)

  if (totalPages <= 1) return null

  const pages: number[] = []
  const start = Math.max(0, page - 2)
  const end = Math.min(totalPages - 1, page + 2)
  for (let i = start; i <= end; i++) pages.push(i)

  return (
    <div className="flex items-center gap-1 justify-end mt-4">
      <button
        disabled={page === 0}
        onClick={() => onChange((page - 1) * limit)}
        className="px-2 py-1 text-sm rounded border border-border bg-bg-surface text-text-secondary hover:text-text-primary disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
      >
        ‹
      </button>
      {start > 0 && (
        <>
          <PageBtn p={0} current={page} limit={limit} onChange={onChange} />
          {start > 1 && <span className="text-text-muted px-1">…</span>}
        </>
      )}
      {pages.map(p => (
        <PageBtn key={p} p={p} current={page} limit={limit} onChange={onChange} />
      ))}
      {end < totalPages - 1 && (
        <>
          {end < totalPages - 2 && <span className="text-text-muted px-1">…</span>}
          <PageBtn p={totalPages - 1} current={page} limit={limit} onChange={onChange} />
        </>
      )}
      <button
        disabled={page >= totalPages - 1}
        onClick={() => onChange((page + 1) * limit)}
        className="px-2 py-1 text-sm rounded border border-border bg-bg-surface text-text-secondary hover:text-text-primary disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
      >
        ›
      </button>
      <span className="ml-2 text-xs text-text-muted">
        {offset + 1}–{Math.min(offset + limit, total)} de {total}
      </span>
    </div>
  )
}

function PageBtn({ p, current, limit, onChange }: { p: number; current: number; limit: number; onChange: (o: number) => void }) {
  const active = p === current
  return (
    <button
      onClick={() => onChange(p * limit)}
      className={`px-2.5 py-1 text-sm rounded border transition-colors ${
        active
          ? 'border-accent bg-accent/20 text-accent'
          : 'border-border bg-bg-surface text-text-secondary hover:text-text-primary'
      }`}
    >
      {p + 1}
    </button>
  )
}
