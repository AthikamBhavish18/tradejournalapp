import * as React from 'react'
import { ChevronLeft, ChevronRight, Scale, Target, TrendingUp } from 'lucide-react'
import { useAccounts } from '@/lib/account-context'
import { useAccountStats } from '@/features/trades/api'
import { useCalendar, useEdgeReport, useEquityCurve } from '@/features/analytics/api'
import { StatTile } from '@/components/ui/stat-tile'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { EquityCurveChart } from '@/features/dashboard/EquityCurveChart'
import { CalendarHeatmap } from '@/features/dashboard/CalendarHeatmap'
import { SessionBreakdown } from '@/features/dashboard/SessionBreakdown'
import { BehaviorPanel } from '@/features/dashboard/BehaviorPanel'
import { WhatIfSimulator } from '@/features/dashboard/WhatIfSimulator'
import { useLocalStorageState } from '@/lib/use-local-storage'
import { formatMoney, formatPercent, formatR } from '@/lib/formatters'
import { STAT_TILE_ICON_COLORS } from '@/lib/series-colors'

const MONTH_NAMES = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
]

export function DashboardPage() {
  const { selectedAccountId, selectedAccount } = useAccounts()
  const [useR, setUseR] = useLocalStorageState('trade-journal:use-r', true)
  const now = new Date()
  const [viewYear, setViewYear] = React.useState(now.getFullYear())
  const [viewMonth, setViewMonth] = React.useState(now.getMonth() + 1)

  const { data: stats } = useAccountStats(selectedAccountId)
  const { data: equityPoints, isLoading: equityLoading } = useEquityCurve(selectedAccountId)
  const { data: calendarDays, isLoading: calendarLoading } = useCalendar(selectedAccountId, viewYear, viewMonth)
  const { data: edgeReport } = useEdgeReport(selectedAccountId, ['session'])

  if (!selectedAccountId) {
    return <p className="text-sm text-ink-secondary">Create an account to see your dashboard.</p>
  }

  const maxDrawdown = equityPoints?.length
    ? Math.min(...equityPoints.map((p) => (useR ? p.drawdown_r : p.drawdown)))
    : null

  function shiftMonth(delta: number) {
    let m = viewMonth + delta
    let y = viewYear
    if (m > 12) { m = 1; y += 1 }
    if (m < 1) { m = 12; y -= 1 }
    setViewMonth(m)
    setViewYear(y)
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-medium text-ink">Dashboard</h1>
          <p className="text-xs text-ink-secondary">{selectedAccount?.name}</p>
        </div>
        <button
          onClick={() => setUseR((v) => !v)}
          className="rounded-md border border-hairline-strong px-2 py-1 text-xs text-ink-secondary hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          {useR ? 'R' : '$'}
        </button>
      </div>

      {stats && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <StatTile
            label={useR ? 'Net R' : 'Net P&L'}
            value={useR ? formatR(stats.net_r) : formatMoney(stats.net_pnl)}
            tone={Number(useR ? (stats.net_r ?? 0) : stats.net_pnl) > 0 ? 'win' : 'loss'}
          />
          <StatTile
            label="Win rate"
            value={formatPercent(stats.win_rate)}
            icon={Target}
            iconColor={STAT_TILE_ICON_COLORS.winRate}
          />
          <StatTile
            label="Expectancy"
            value={formatR(stats.expectancy_r)}
            icon={TrendingUp}
            iconColor={STAT_TILE_ICON_COLORS.expectancy}
          />
          <StatTile
            label="Profit factor"
            value={stats.profit_factor === null ? '—' : Number(stats.profit_factor).toFixed(2)}
            icon={Scale}
            iconColor={STAT_TILE_ICON_COLORS.profitFactor}
          />
          <StatTile
            label="Max drawdown"
            value={maxDrawdown === null ? '—' : useR ? formatR(maxDrawdown) : formatMoney(maxDrawdown)}
            tone={maxDrawdown !== null && maxDrawdown < 0 ? 'loss' : undefined}
          />
          {stats.trades_missing_stop > 0 && (
            <StatTile label="Missing stop data" value={`${stats.trades_missing_stop} trades`} tone="loss" />
          )}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {equityLoading ? (
          <Skeleton className="h-64 w-full" />
        ) : (
          <EquityCurveChart points={equityPoints ?? []} useR={useR} />
        )}
        <SessionBreakdown slices={edgeReport?.dimensions.session ?? []} />
      </div>

      <div>
        <div className="mb-2 flex items-center justify-between">
          <span className="text-sm font-medium text-ink">
            {MONTH_NAMES[viewMonth - 1]} {viewYear}
          </span>
          <div className="flex gap-1">
            <Button variant="ghost" size="icon" onClick={() => shiftMonth(-1)} aria-label="Previous month">
              <ChevronLeft className="h-4 w-4" />
            </Button>
            <Button variant="ghost" size="icon" onClick={() => shiftMonth(1)} aria-label="Next month">
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
        {calendarLoading ? (
          <Skeleton className="h-64 w-full" />
        ) : (
          <CalendarHeatmap year={viewYear} month={viewMonth} days={calendarDays ?? []} useR={useR} />
        )}
      </div>

      <div>
        <span className="mb-2 block text-sm font-medium text-ink">Behavior</span>
        <BehaviorPanel accountId={selectedAccountId} />
      </div>

      <WhatIfSimulator accountId={selectedAccountId} useR={useR} />
    </div>
  )
}
