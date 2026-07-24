import { cn } from '@/lib/cn'

export function StatTile({
  label,
  value,
  tone,
}: {
  label: string
  value: string
  tone?: 'win' | 'loss' | 'neutral'
}) {
  return (
    <div className="flex flex-col gap-1 rounded-lg border border-hairline bg-surface p-3">
      <span className="text-xs text-ink-muted">{label}</span>
      <span
        className={cn(
          'font-price text-lg tabular-nums',
          tone === 'win' && 'text-win',
          tone === 'loss' && 'text-loss',
          !tone && 'text-ink',
        )}
      >
        {value}
      </span>
    </div>
  )
}
