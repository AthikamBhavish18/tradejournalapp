import * as React from 'react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useWhatIf } from '@/features/analytics/api'
import type { WhatIfResponse } from '@/features/analytics/api'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { formatDateTime, formatSessionLabel } from '@/lib/dates'
import { formatMoney, formatR } from '@/lib/formatters'
import { cn } from '@/lib/cn'

const SESSIONS = ['asia', 'london', 'london_ny_overlap', 'ny_am', 'ny_pm']

// PRD §5.2 what-if simulator: "exclude a session, or exclude all
// rule-breaking trades, and see the resulting equity curve next to the real
// one." The simulated line is forward-filled onto the *actual* trade
// sequence (its own x-axis) rather than merged by date, so an excluded
// trade shows as a flat stretch and a kept trade as a step — the shape
// reads as "this pattern's contribution" without a second, misaligned axis.
function mergeCurves(data: WhatIfResponse | undefined, useR: boolean) {
  if (!data) return []
  const simByTrade = new Map(data.simulated.map((p) => [p.trade_id, p]))
  let lastSim = 0
  return data.actual.map((p) => {
    const sim = simByTrade.get(p.trade_id)
    if (sim) lastSim = useR ? sim.cumulative_r : sim.cumulative_pnl
    return {
      trade_id: p.trade_id,
      closed_at: p.closed_at,
      actual: useR ? p.cumulative_r : p.cumulative_pnl,
      simulated: lastSim,
    }
  })
}

function WhatIfTooltip({ active, payload, useR }: any) {
  if (!active || !payload?.length) return null
  const point = payload[0].payload
  const fmt = useR ? formatR : formatMoney
  return (
    <div className="rounded-md border border-hairline-strong bg-elevated px-3 py-2 text-xs shadow-none">
      <div className="mb-1 text-ink-muted">{formatDateTime(point.closed_at)}</div>
      <div className="font-price tabular-nums text-accent">Actual: {fmt(point.actual)}</div>
      <div className="font-price tabular-nums text-ink-secondary">Without: {fmt(point.simulated)}</div>
    </div>
  )
}

export function WhatIfSimulator({ accountId, useR }: { accountId: number | null; useR: boolean }) {
  const [excludeSession, setExcludeSession] = React.useState('none')
  const [excludeRuleBreaking, setExcludeRuleBreaking] = React.useState(false)
  const active = excludeSession !== 'none' || excludeRuleBreaking

  const { data, isFetching } = useWhatIf(accountId, {
    excludeSessions: excludeSession === 'none' ? undefined : [excludeSession],
    excludeRuleBreaking,
  })

  const chartData = mergeCurves(data, useR)
  const finalActual = chartData.at(-1)?.actual ?? 0
  const finalSimulated = chartData.at(-1)?.simulated ?? 0
  const costOfPattern = finalSimulated - finalActual
  const fmt = useR ? formatR : formatMoney

  return (
    <div className="flex flex-col gap-3 rounded-lg border border-hairline bg-surface p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="text-xs text-ink-muted">What if…</span>
        <div className="flex flex-wrap items-center gap-2">
          <Select value={excludeSession} onValueChange={setExcludeSession}>
            <SelectTrigger className="h-8 w-44 text-xs">
              <SelectValue placeholder="Exclude session" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="none">All sessions</SelectItem>
              {SESSIONS.map((s) => (
                <SelectItem key={s} value={s}>
                  Exclude {formatSessionLabel(s)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <button
            onClick={() => setExcludeRuleBreaking((v) => !v)}
            aria-pressed={excludeRuleBreaking}
            className={cn(
              'rounded-md border px-2 py-1.5 text-xs transition-colors',
              'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              excludeRuleBreaking
                ? 'border-accent/30 bg-accent/10 text-accent'
                : 'border-hairline-strong text-ink-secondary hover:text-ink',
            )}
          >
            Exclude rule-breaking trades
          </button>
        </div>
      </div>

      {!active ? (
        <p className="py-6 text-center text-sm text-ink-secondary">
          Pick a filter above to see how much a pattern is costing — or saving — you.
        </p>
      ) : isFetching || !data ? (
        <div className="h-52 animate-pulse rounded-md bg-elevated" />
      ) : chartData.length === 0 ? (
        <p className="py-6 text-center text-sm text-ink-secondary">No closed trades yet.</p>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-4 text-sm">
            <span className="flex items-center gap-1.5 text-ink-secondary">
              <span className="h-2 w-2 rounded-full bg-accent" /> Actual {fmt(finalActual)}
            </span>
            <span className="flex items-center gap-1.5 text-ink-secondary">
              <span className="h-2 w-2 rounded-full border border-dashed border-ink-muted" /> Without {fmt(finalSimulated)}
            </span>
            <span
              className={cn(
                'font-price tabular-nums',
                costOfPattern > 0 ? 'text-loss' : costOfPattern < 0 ? 'text-win' : 'text-ink-muted',
              )}
            >
              {costOfPattern === 0
                ? 'No difference'
                : costOfPattern > 0
                  ? `${fmt(Math.abs(costOfPattern))} cost`
                  : `${fmt(Math.abs(costOfPattern))} gained`}
            </span>
            <span className="text-ink-muted">
              {data.excluded_trade_count} {data.excluded_trade_count === 1 ? 'trade' : 'trades'} excluded
            </span>
          </div>
          <ResponsiveContainer width="100%" height={180}>
            <LineChart data={chartData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
              <CartesianGrid stroke="var(--border)" strokeWidth={1} vertical={false} />
              <XAxis dataKey="closed_at" hide />
              <YAxis stroke="var(--text-muted)" tick={{ fontSize: 11 }} width={56} />
              <Tooltip
                content={<WhatIfTooltip useR={useR} />}
                cursor={{ stroke: 'var(--accent)', strokeWidth: 1 }}
                isAnimationActive={false}
              />
              <Line type="monotone" dataKey="actual" stroke="var(--accent)" strokeWidth={2} dot={false} isAnimationActive={false} />
              <Line
                type="monotone"
                dataKey="simulated"
                stroke="var(--text-muted)"
                strokeWidth={2}
                strokeDasharray="4 3"
                dot={false}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </>
      )}
    </div>
  )
}
