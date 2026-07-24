import * as React from 'react'
import { Hash, Plus, Scale, Target, TrendingUp, X } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import { useAccounts } from '@/lib/account-context'
import { useAccountStats, useTrades } from '@/features/trades/api'
import { TradeTable } from '@/features/trades/TradeTable'
import { ManualEntryModal } from '@/features/trades/ManualEntryModal'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { StatTile } from '@/components/ui/stat-tile'
import { useLocalStorageState } from '@/lib/use-local-storage'
import { cn } from '@/lib/cn'
import { formatMoney, formatPercent, formatR } from '@/lib/formatters'
import { formatSessionDate } from '@/lib/dates'
import { STAT_TILE_ICON_COLORS } from '@/lib/series-colors'

export function TradesPage() {
  const { selectedAccountId, selectedAccount } = useAccounts()
  const [searchParams, setSearchParams] = useSearchParams()
  const dateFilter = searchParams.get('date') // PRD §5.1: calendar heatmap "click to drill into that session's trades"
  const { data: trades, isLoading } = useTrades(selectedAccountId, dateFilter ?? undefined, dateFilter ?? undefined)
  const { data: stats } = useAccountStats(selectedAccountId)
  const [useR, setUseR] = useLocalStorageState('trade-journal:use-r', true)
  const [density, setDensity] = useLocalStorageState<'comfortable' | 'compact'>('trade-journal:density', 'comfortable')
  const [modalOpen, setModalOpen] = React.useState(false)

  // Command palette / "n" shortcut opens the log-trade modal from anywhere
  // in the app by navigating here with ?new=1; consume it once so a later
  // back-navigation to /trades doesn't reopen the modal unexpectedly.
  React.useEffect(() => {
    if (searchParams.get('new') !== '1') return
    setModalOpen(true)
    const next = new URLSearchParams(searchParams)
    next.delete('new')
    setSearchParams(next, { replace: true })
  }, [searchParams, setSearchParams])

  if (!selectedAccountId) {
    return <p className="text-sm text-ink-secondary">Create an account to start logging trades.</p>
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-medium text-ink">Trade log</h1>
          <p className="text-xs text-ink-secondary">{selectedAccount?.name}</p>
        </div>
        <Button onClick={() => setModalOpen(true)}>
          <Plus className="h-4 w-4" />
          Log trade
        </Button>
      </div>

      {dateFilter && (
        <div className="flex items-center gap-2 text-xs text-ink-secondary">
          Showing {formatSessionDate(dateFilter)} only
          <button
            onClick={() => setSearchParams({})}
            className="flex items-center gap-1 rounded-md border border-hairline-strong px-2 py-0.5 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <X className="h-3 w-3" />
            Clear
          </button>
        </div>
      )}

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
            label="Trades"
            value={String(stats.trade_count)}
            icon={Hash}
            iconColor={STAT_TILE_ICON_COLORS.trades}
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
          {stats.trades_missing_stop > 0 && (
            <StatTile label="Missing stop data" value={`${stats.trades_missing_stop} trades`} tone="loss" />
          )}
        </div>
      )}

      <div className="flex items-center justify-end gap-4 text-xs text-ink-secondary">
        <button
          onClick={() => setUseR((v) => !v)}
          className="rounded-md border border-hairline-strong px-2 py-1 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          {useR ? 'R' : '$'}
        </button>
        <div className="flex overflow-hidden rounded-md border border-hairline-strong">
          {(['comfortable', 'compact'] as const).map((d) => (
            <button
              key={d}
              onClick={() => setDensity(d)}
              className={cn(
                'px-2 py-1 capitalize focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                density === d ? 'bg-elevated text-ink' : 'hover:text-ink',
              )}
            >
              {d}
            </button>
          ))}
        </div>
      </div>

      {isLoading ? (
        <div className="flex flex-col gap-2">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-10 w-full" />
          ))}
        </div>
      ) : !trades || trades.length === 0 ? (
        <div className="rounded-lg border border-dashed border-hairline-strong p-10 text-center">
          <p className="text-sm text-ink-secondary">Log your first trade to start building your journal.</p>
        </div>
      ) : (
        <TradeTable trades={trades} useR={useR} density={density} />
      )}

      <ManualEntryModal accountId={selectedAccountId} open={modalOpen} onOpenChange={setModalOpen} />
    </div>
  )
}
