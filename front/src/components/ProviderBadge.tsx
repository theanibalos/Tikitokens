interface Props {
  providerId: string
}

const config: Record<string, { label: string; cls: string }> = {
  'claude-code': { label: 'Claude Code', cls: 'bg-accent/20 text-accent' },
  'gemini-cli':  { label: 'Gemini CLI',  cls: 'bg-green/20 text-green' },
  'multiple':    { label: 'Multi',       cls: 'bg-yellow/20 text-yellow' },
  // dashboard_models.provider_id (AI provider, used in /api/models)
  'claude':  { label: 'Claude',  cls: 'bg-accent/20 text-accent' },
  'gemini':  { label: 'Gemini',  cls: 'bg-green/20 text-green' },
}

export function ProviderBadge({ providerId }: Props) {
  const c = config[providerId] ?? { label: providerId, cls: 'bg-bg-elevated text-text-secondary' }
  return (
    <span className={`inline-block px-2 py-0.5 rounded text-xs font-medium ${c.cls}`}>
      {c.label}
    </span>
  )
}
