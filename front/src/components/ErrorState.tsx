interface Props {
  message: string
  onRetry?: () => void
}

export function ErrorState({ message, onRetry }: Props) {
  return (
    <div className="flex flex-col items-center justify-center py-12 gap-3 text-center">
      <span className="text-red text-4xl">⚠</span>
      <p className="text-text-secondary text-sm max-w-sm">{message}</p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="mt-1 px-4 py-1.5 text-sm bg-bg-elevated border border-border rounded hover:bg-border transition-colors text-text-primary"
        >
          Reintentar
        </button>
      )}
    </div>
  )
}
