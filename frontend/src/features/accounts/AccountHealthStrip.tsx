import { Link } from 'react-router-dom'
import { useAccounts } from '@/lib/account-context'
import { useAccountHealth } from '@/features/accounts/api'
import { formatMoney, formatPercent } from '@/lib/formatters'
import { cn } from '@/lib/cn'

// PRD §3 Presentation: "a persistent compact strip... when a prop account
// is selected: distance to trailing floor, daily loss consumed, target
// progress. Colour escalates only in the final quartile — a permanently
// red dashboard stops carrying information."
export function AccountHealthStrip() {
  const { selectedAccountId } = useAccounts()
  const { data: health } = useAccountHealth(selectedAccountId)

  if (!health?.has_prop_ruleset) return null

  const dd = health.trailing_drawdown
  const ddDanger = dd ? Number(dd.distance_to_floor) / Number(dd.trailing_dd_amount) <= 0.25 : false
  const dailyLossDanger = health.daily_loss ? ['warn_75', 'breached'].includes(health.daily_loss.level) : false

  return (
    <Link
      to="/account-health"
      className="flex flex-col gap-1.5 border-b border-hairline px-3 py-2.5 text-xs hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-inset"
    >
      {dd && (
        <div className="flex items-center justify-between">
          <span className="text-ink-muted">To floor</span>
          <span className={cn('font-price tabular-nums', ddDanger ? 'text-loss' : 'text-ink-secondary')}>
            {formatMoney(dd.distance_to_floor)}
          </span>
        </div>
      )}
      {health.daily_loss && (
        <div className="flex items-center justify-between">
          <span className="text-ink-muted">Daily loss</span>
          <span className={cn('font-price tabular-nums', dailyLossDanger ? 'text-loss' : 'text-ink-secondary')}>
            {formatPercent(health.daily_loss.pct_consumed)}
          </span>
        </div>
      )}
      {health.profit_target && (
        <div className="flex items-center justify-between">
          <span className="text-ink-muted">Target</span>
          <span className="font-price tabular-nums text-ink-secondary">
            {formatPercent(health.profit_target.pct_complete)}
          </span>
        </div>
      )}
    </Link>
  )
}
