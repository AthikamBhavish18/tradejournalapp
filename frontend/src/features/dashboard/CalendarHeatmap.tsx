import * as React from 'react'
import { useNavigate } from 'react-router-dom'
import type { DailyStat } from '@/features/analytics/api'
import { formatMoney, formatR } from '@/lib/formatters'
import { cn } from '@/lib/cn'

// PRD §5.1 calendar heatmap: month grid shaded by daily net R, click to
// drill into that session's trades. Diverging encoding (win hue / loss hue
// + neutral gray for no-trade days), intensity scaled by magnitude relative
// to the month's largest day — never a single sequential ramp, since the
// data is fundamentally about polarity (profit vs. loss), not pure
// magnitude (dataviz skill: "diverging = two hues + a neutral gray
// midpoint").
const WEEKDAY_LABELS = ['S', 'M', 'T', 'W', 'T', 'F', 'S']

function monthGrid(year: number, month: number): (Date | null)[] {
  const first = new Date(year, month - 1, 1)
  const daysInMonth = new Date(year, month, 0).getDate()
  const leadingBlanks = first.getDay()
  const cells: (Date | null)[] = Array(leadingBlanks).fill(null)
  for (let d = 1; d <= daysInMonth; d++) cells.push(new Date(year, month - 1, d))
  return cells
}

function toDateKey(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

export function CalendarHeatmap({
  year,
  month,
  days,
  useR,
}: {
  year: number
  month: number
  days: DailyStat[]
  useR: boolean
}) {
  const navigate = useNavigate()
  const byDate = React.useMemo(() => new Map(days.map((d) => [d.session_date, d])), [days])
  const maxAbs = React.useMemo(() => {
    const values = days.map((d) => Math.abs(Number(useR ? (d.net_r ?? 0) : d.net_pnl)))
    return Math.max(1, ...values)
  }, [days, useR])

  const cells = monthGrid(year, month)

  return (
    <div className="rounded-lg border border-hairline bg-surface p-4">
      <div className="mb-3 grid grid-cols-7 gap-1 text-center text-xs text-ink-muted">
        {WEEKDAY_LABELS.map((w, i) => (
          <span key={i}>{w}</span>
        ))}
      </div>
      <div className="grid grid-cols-7 gap-1">
        {cells.map((date, i) => {
          if (!date) return <div key={i} />
          const key = toDateKey(date)
          const stat = byDate.get(key)
          const value = stat ? Number(useR ? (stat.net_r ?? 0) : stat.net_pnl) : 0
          const intensity = stat ? Math.min(1, Math.abs(value) / maxAbs) : 0
          const tone = value > 0 ? 'win' : value < 0 ? 'loss' : 'neutral'

          return (
            <button
              key={key}
              disabled={!stat}
              onClick={() => navigate(`/trades?date=${key}`)}
              title={stat ? `${key}: ${useR ? formatR(stat.net_r) : formatMoney(stat.net_pnl)} · ${stat.trade_count} trades` : key}
              className={cn(
                'flex aspect-square flex-col items-center justify-center rounded-md text-[10px] tabular-nums transition-colors',
                'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                stat ? 'cursor-pointer hover:ring-1 hover:ring-hairline-strong' : 'cursor-default text-ink-muted',
              )}
              style={{
                backgroundColor:
                  tone === 'win'
                    ? `rgba(74, 222, 128, ${0.12 + intensity * 0.5})`
                    : tone === 'loss'
                      ? `rgba(248, 113, 113, ${0.12 + intensity * 0.5})`
                      : 'var(--bg-elevated)',
              }}
            >
              <span className={cn(stat ? 'text-ink' : 'text-ink-muted')}>{date.getDate()}</span>
            </button>
          )
        })}
      </div>
      <div className="mt-3 flex items-center gap-2 text-xs text-ink-muted">
        <span className="h-3 w-3 rounded-sm" style={{ backgroundColor: 'rgba(248, 113, 113, 0.5)' }} />
        Loss
        <span className="ml-3 h-3 w-3 rounded-sm bg-elevated" />
        No trades
        <span className="ml-3 h-3 w-3 rounded-sm" style={{ backgroundColor: 'rgba(74, 222, 128, 0.5)' }} />
        Win
      </div>
    </div>
  )
}
