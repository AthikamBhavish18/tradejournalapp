import { Area, AreaChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { EquityPoint } from '@/features/analytics/api'
import { formatDateTime } from '@/lib/dates'
import { formatMoney, formatR } from '@/lib/formatters'

// PRD §5.1: equity curve with drawdown segments highlighted. Two measures of
// different scale (cumulative equity vs. its drawdown) share an x-axis as
// two stacked panels rather than one dual-axis chart (dataviz skill:
// "never a dual-axis chart... two charts, small multiples, or indexed to a
// common base"), synced via Recharts' syncId so hovering either shows a
// shared crosshair/tooltip (PRD §6: "chart tooltips follow the cursor").
const GRID_STROKE = 'var(--border)'
const AXIS_STROKE = 'var(--text-muted)'

function EquityTooltip({ active, payload, useR }: any) {
  if (!active || !payload?.length) return null
  const point: EquityPoint = payload[0].payload
  return (
    <div className="rounded-md border border-hairline-strong bg-elevated px-3 py-2 text-xs shadow-none">
      <div className="mb-1 text-ink-muted">{formatDateTime(point.closed_at)}</div>
      <div className="font-price tabular-nums text-ink">
        {useR ? formatR(point.cumulative_r) : formatMoney(point.cumulative_pnl)}
      </div>
      {(useR ? point.drawdown_r : point.drawdown) < 0 && (
        <div className="font-price tabular-nums text-loss">
          {useR ? formatR(point.drawdown_r) : formatMoney(point.drawdown)} drawdown
        </div>
      )}
    </div>
  )
}

export function EquityCurveChart({ points, useR }: { points: EquityPoint[]; useR: boolean }) {
  if (points.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center rounded-lg border border-dashed border-hairline-strong text-sm text-ink-secondary">
        No closed trades yet — the equity curve fills in as trades close.
      </div>
    )
  }

  const cumulativeKey = useR ? 'cumulative_r' : 'cumulative_pnl'
  const drawdownKey = useR ? 'drawdown_r' : 'drawdown'

  return (
    <div className="flex flex-col gap-1 rounded-lg border border-hairline bg-surface p-4">
      <span className="text-xs text-ink-muted">{useR ? 'Equity curve (R)' : 'Equity curve ($)'}</span>
      <ResponsiveContainer width="100%" height={180}>
        <LineChart data={points} syncId="equity" margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid stroke={GRID_STROKE} strokeWidth={1} vertical={false} />
          <XAxis dataKey="closed_at" hide />
          <YAxis stroke={AXIS_STROKE} tick={{ fontSize: 11 }} width={56} />
          <Tooltip content={<EquityTooltip useR={useR} />} cursor={{ stroke: 'var(--accent)', strokeWidth: 1 }} isAnimationActive={false} />
          <Line type="monotone" dataKey={cumulativeKey} stroke="var(--accent)" strokeWidth={2} dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
      <span className="mt-2 text-xs text-ink-muted">Drawdown</span>
      <ResponsiveContainer width="100%" height={72}>
        <AreaChart data={points} syncId="equity" margin={{ top: 0, right: 8, left: 0, bottom: 0 }}>
          <XAxis dataKey="closed_at" hide />
          <YAxis stroke={AXIS_STROKE} tick={{ fontSize: 11 }} width={56} domain={['dataMin', 0]} />
          <Tooltip content={() => null} cursor={{ stroke: 'var(--accent)', strokeWidth: 1 }} />
          <Area
            type="monotone"
            dataKey={drawdownKey}
            stroke="var(--loss)"
            strokeWidth={2}
            fill="var(--loss)"
            fillOpacity={0.1}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}
