import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { SliceStat } from '@/features/analytics/api'
import { formatSessionLabel } from '@/lib/dates'
import { formatR } from '@/lib/formatters'

// PRD §5.1 session breakdown. Bars colored by sign (win/loss already carries
// the semantic load — PRD §6 — so this reuses that pair rather than
// assigning sessions arbitrary categorical hues) with a fixed left-to-right
// session order rather than sorting by value, so the reader can always find
// "NY AM" in the same place.
const SESSION_ORDER = ['asia', 'london', 'london_ny_overlap', 'ny_am', 'ny_pm']

function SessionTooltip({ active, payload }: any) {
  if (!active || !payload?.length) return null
  const slice: SliceStat = payload[0].payload
  return (
    <div className="rounded-md border border-hairline-strong bg-elevated px-3 py-2 text-xs shadow-none">
      <div className="mb-1 text-ink">{formatSessionLabel(slice.key)}</div>
      <div className="font-price tabular-nums text-ink-secondary">{formatR(slice.total_r)} total</div>
      <div className="text-ink-muted">{slice.trade_count} trades</div>
      {slice.low_confidence && <div className="mt-1 text-ink-muted">Low confidence — under 20 trades</div>}
    </div>
  )
}

export function SessionBreakdown({ slices }: { slices: SliceStat[] }) {
  const ordered = SESSION_ORDER.map((key) => slices.find((s) => s.key === key)).filter(
    (s): s is SliceStat => s !== undefined,
  )

  if (ordered.length === 0) {
    return (
      <div className="flex h-48 items-center justify-center rounded-lg border border-dashed border-hairline-strong text-sm text-ink-secondary">
        No closed trades yet.
      </div>
    )
  }

  const data = ordered.map((s) => ({ ...s, label: formatSessionLabel(s.key) }))

  return (
    <div className="rounded-lg border border-hairline bg-surface p-4">
      <span className="text-xs text-ink-muted">Net R by session</span>
      <ResponsiveContainer width="100%" height={200}>
        <BarChart data={data} margin={{ top: 16, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid stroke="var(--border)" strokeWidth={1} vertical={false} />
          <XAxis dataKey="label" stroke="var(--text-muted)" tick={{ fontSize: 11 }} />
          <YAxis stroke="var(--text-muted)" tick={{ fontSize: 11 }} width={48} />
          <Tooltip content={<SessionTooltip />} cursor={{ fill: 'var(--bg-elevated)' }} isAnimationActive={false} />
          <Bar dataKey="total_r" radius={[4, 4, 0, 0]} maxBarSize={48} isAnimationActive={false}>
            {data.map((d) => (
              <Cell
                key={d.key}
                fill={d.total_r === null || d.total_r === 0 ? 'var(--text-muted)' : d.total_r > 0 ? 'var(--win)' : 'var(--loss)'}
                fillOpacity={d.low_confidence ? 0.5 : 1}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
