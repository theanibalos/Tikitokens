interface Props {
  rows?: number
  className?: string
}

export function LoadingSkeleton({ rows = 5, className = '' }: Props) {
  return (
    <div className={`space-y-3 ${className}`}>
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-10 bg-bg-elevated rounded animate-pulse" />
      ))}
    </div>
  )
}

export function CardSkeleton() {
  return (
    <div className="bg-bg-surface border border-border rounded-lg p-4 space-y-2 animate-pulse">
      <div className="h-4 w-24 bg-bg-elevated rounded" />
      <div className="h-8 w-32 bg-bg-elevated rounded" />
    </div>
  )
}
