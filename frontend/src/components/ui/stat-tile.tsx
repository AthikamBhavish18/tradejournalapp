import type { LucideIcon } from 'lucide-react'
import { cn } from '@/lib/cn'

export function StatTile({
  label,
  value,
  tone,
  icon: Icon,
  iconColor,
}: {
  label: string
  value: string
  tone?: 'win' | 'loss' | 'neutral'
  /** Identity icon for stats with no win/loss polarity (dataviz skill: a
   * categorical mark, not a magnitude/status cue) — omit for tiles where
   * `tone` already carries meaning. */
  icon?: LucideIcon
  iconColor?: string
}) {
  return (
    <div className="flex flex-col gap-1 rounded-lg border border-hairline bg-surface p-3">
      <span className="flex items-center gap-1.5 text-xs text-ink-muted">
        {Icon && <Icon className={cn('h-3 w-3 shrink-0', iconColor)} />}
        {label}
      </span>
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
