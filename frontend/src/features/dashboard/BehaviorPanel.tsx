import { Link } from 'react-router-dom'
import { AlertTriangle, Flame } from 'lucide-react'
import { useTilt, useMistakeCost } from '@/features/analytics/api'
import { Badge } from '@/components/ui/badge'
import { formatR } from '@/lib/formatters'

// PRD §5.2: "automatically flag revenge trades and trades taken on tilt" and
// "cumulative R/$ cost per mistake-kind tag" — both are cheap, pure computed
// insight from existing data, surfaced together as a "Behavior" section
// since they answer the same question (what's costing me money that isn't
// the market's fault).
function TiltList({ accountId }: { accountId: number | null }) {
  const { data: flags, isLoading } = useTilt(accountId)
  const flagged = (flags ?? []).filter((f) => f.revenge_flag || f.consecutive_loss_flag).slice(-5).reverse()

  return (
    <div className="flex flex-col gap-2 rounded-lg border border-hairline bg-surface p-4">
      <span className="text-xs text-ink-muted">Tilt flags</span>
      {isLoading ? null : flagged.length === 0 ? (
        <p className="py-2 text-sm text-ink-secondary">No revenge trades or tilt streaks flagged.</p>
      ) : (
        <ul className="flex flex-col gap-1.5">
          {flagged.map((f) => (
            <li key={f.trade_id}>
              <Link
                to={`/trades/${f.trade_id}`}
                className="flex items-center justify-between gap-2 rounded-md px-1.5 py-1 text-sm hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <span className="text-ink-secondary">Trade #{f.trade_id}</span>
                <span className="flex gap-1.5">
                  {f.revenge_flag && (
                    <Badge variant="loss" className="inline-flex items-center gap-1">
                      <Flame className="h-3 w-3" /> Revenge
                    </Badge>
                  )}
                  {f.consecutive_loss_flag && (
                    <Badge variant="loss" className="inline-flex items-center gap-1">
                      <AlertTriangle className="h-3 w-3" /> {f.consecutive_losses_before} losses in a row
                    </Badge>
                  )}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function MistakeCostList({ accountId }: { accountId: number | null }) {
  const { data: costs, isLoading } = useMistakeCost(accountId)

  return (
    <div className="flex flex-col gap-2 rounded-lg border border-hairline bg-surface p-4">
      <span className="text-xs text-ink-muted">Cost of mistakes</span>
      {isLoading ? null : !costs || costs.length === 0 ? (
        <p className="py-2 text-sm text-ink-secondary">Tag a trade's mistakes on its detail page to see the cost add up here.</p>
      ) : (
        <ul className="flex flex-col gap-1.5">
          {costs.map((c) => (
            <li key={c.tag_id} className="flex items-center justify-between gap-2 px-1.5 py-1 text-sm">
              <span className="capitalize text-ink-secondary">
                {c.tag_name} <span className="text-ink-muted">· {c.trade_count}</span>
              </span>
              <span
                className={`font-price tabular-nums ${c.total_r !== null && c.total_r < 0 ? 'text-loss' : 'text-win'}`}
              >
                {formatR(c.total_r)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function BehaviorPanel({ accountId }: { accountId: number | null }) {
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <TiltList accountId={accountId} />
      <MistakeCostList accountId={accountId} />
    </div>
  )
}
