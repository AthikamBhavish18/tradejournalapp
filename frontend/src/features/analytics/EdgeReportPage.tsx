import { useAccounts } from '@/lib/account-context'
import { useEdgeReport, useRuleAdherence } from '@/features/analytics/api'
import type { components } from '@/lib/api-types'
import { Skeleton } from '@/components/ui/skeleton'
import { Badge } from '@/components/ui/badge'
import { formatMoney, formatPercent, formatR } from '@/lib/formatters'
import { formatSessionLabel } from '@/lib/dates'
import { cn } from '@/lib/cn'

type AdherenceStat = components['schemas']['AdherenceStatRead']

// PRD §5.1: "average R for rule-following vs rule-breaking trades, per
// playbook and per individual rule. The headline feature." Only trades with
// at least one rule check recorded appear here (PRD: never fabricate a
// verdict for a trade nobody reviewed).
function AdherenceComparison({ followed, broke }: { followed: AdherenceStat; broke: AdherenceStat }) {
  const rDelta =
    followed.avg_r !== null && broke.avg_r !== null ? followed.avg_r - broke.avg_r : null
  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="border-b border-hairline text-left text-xs uppercase tracking-wide text-ink-muted">
          <th className="py-1.5 pr-3"></th>
          <th className="py-1.5 pr-3 text-right">Trades</th>
          <th className="py-1.5 pr-3 text-right">Win rate</th>
          <th className="py-1.5 text-right">Avg R</th>
        </tr>
      </thead>
      <tbody>
        <tr className="border-b border-hairline">
          <td className="py-1.5 pr-3 text-ink">Followed</td>
          <td className="py-1.5 pr-3 text-right font-price tabular-nums text-ink-secondary">{followed.trade_count}</td>
          <td className="py-1.5 pr-3 text-right font-price tabular-nums text-ink-secondary">{formatPercent(followed.win_rate)}</td>
          <td className="py-1.5 text-right font-price tabular-nums text-win">{formatR(followed.avg_r)}</td>
        </tr>
        <tr>
          <td className="py-1.5 pr-3 text-ink">Broke</td>
          <td className="py-1.5 pr-3 text-right font-price tabular-nums text-ink-secondary">{broke.trade_count}</td>
          <td className="py-1.5 pr-3 text-right font-price tabular-nums text-ink-secondary">{formatPercent(broke.win_rate)}</td>
          <td className="py-1.5 text-right font-price tabular-nums text-loss">{formatR(broke.avg_r)}</td>
        </tr>
      </tbody>
      {rDelta !== null && (
        <tfoot>
          <tr>
            <td colSpan={4} className="pt-2 text-xs text-ink-muted">
              Following this cost/gained {formatR(rDelta)} per trade on average
            </td>
          </tr>
        </tfoot>
      )}
    </table>
  )
}

function RuleAdherenceSection({ accountId }: { accountId: number }) {
  const { data, isLoading } = useRuleAdherence(accountId)

  if (isLoading) return <Skeleton className="h-40 w-full" />
  if (!data || (data.by_playbook.length === 0 && data.by_rule.length === 0)) {
    return (
      <section className="rounded-lg border border-dashed border-hairline-strong p-6 text-center">
        <p className="text-sm text-ink-secondary">
          Assign trades to a playbook and tick their rules at review time to see adherence data here.
        </p>
      </section>
    )
  }

  return (
    <div className="flex flex-col gap-4">
      {data.by_playbook.length > 0 && (
        <section className="rounded-lg border border-hairline bg-surface p-4">
          <h2 className="mb-3 text-sm font-medium text-ink">By playbook (all rules followed vs. any broken)</h2>
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {data.by_playbook.map((pb) => (
              <div key={pb.playbook_id}>
                <h3 className="mb-2 text-xs font-medium text-ink-secondary">{pb.playbook_name}</h3>
                <AdherenceComparison followed={pb.followed} broke={pb.broke} />
              </div>
            ))}
          </div>
        </section>
      )}
      {data.by_rule.length > 0 && (
        <section className="rounded-lg border border-hairline bg-surface p-4">
          <h2 className="mb-3 text-sm font-medium text-ink">By individual rule</h2>
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {data.by_rule.map((rule) => (
              <div key={rule.rule_id}>
                <h3 className="mb-2 text-xs font-medium text-ink-secondary">{rule.rule_text}</h3>
                <AdherenceComparison followed={rule.followed} broke={rule.broke} />
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}

// PRD §5.1: "performance sliced by session, instrument, day of week,
// hold-time bucket... direction. Grey out any slice with fewer than 20
// trades and label it low-confidence — small-sample noise presented as
// insight is actively harmful." (Tag slices need trade-tag associations,
// which don't exist yet.)
const SECTIONS: { dimension: 'root_symbol' | 'session' | 'day_of_week' | 'hold_time_bucket' | 'direction_label'; title: string }[] = [
  { dimension: 'root_symbol', title: 'By instrument' },
  { dimension: 'session', title: 'By session' },
  { dimension: 'day_of_week', title: 'By day of week' },
  { dimension: 'hold_time_bucket', title: 'By hold time' },
  { dimension: 'direction_label', title: 'By direction' },
]

const DAY_ORDER = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
const HOLD_ORDER = ['<5m', '5-30m', '30m-2h', '2h-1d', '>1d']
const SESSION_ORDER = ['asia', 'london', 'london_ny_overlap', 'ny_am', 'ny_pm']

function keyLabel(dimension: string, key: string): string {
  return dimension === 'session' ? formatSessionLabel(key) : key
}

function sortOrder(dimension: string): string[] | null {
  if (dimension === 'day_of_week') return DAY_ORDER
  if (dimension === 'hold_time_bucket') return HOLD_ORDER
  if (dimension === 'session') return SESSION_ORDER
  return null
}

export function EdgeReportPage() {
  const { selectedAccountId, selectedAccount } = useAccounts()
  const { data, isLoading } = useEdgeReport(selectedAccountId)

  if (!selectedAccountId) {
    return <p className="text-sm text-ink-secondary">Create an account to see the edge report.</p>
  }

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-xl font-medium text-ink">Edge report</h1>
        <p className="text-xs text-ink-secondary">{selectedAccount?.name}</p>
      </div>

      <div>
        <h2 className="mb-3 text-lg font-medium text-ink">Rule adherence</h2>
        <RuleAdherenceSection accountId={selectedAccountId} />
      </div>

      {isLoading ? (
        <div className="flex flex-col gap-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-40 w-full" />
          ))}
        </div>
      ) : (
        SECTIONS.map(({ dimension, title }) => {
          let slices = data?.dimensions[dimension] ?? []
          const order = sortOrder(dimension)
          if (order) {
            slices = [...slices].sort((a, b) => order.indexOf(a.key) - order.indexOf(b.key))
          }
          if (slices.length === 0) return null

          return (
            <section key={dimension} className="rounded-lg border border-hairline bg-surface p-4">
              <h2 className="mb-3 text-sm font-medium text-ink">{title}</h2>
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-hairline text-left text-xs uppercase tracking-wide text-ink-muted">
                    <th className="py-1.5 pr-3">Slice</th>
                    <th className="py-1.5 pr-3 text-right">Trades</th>
                    <th className="py-1.5 pr-3 text-right">Win rate</th>
                    <th className="py-1.5 pr-3 text-right">Avg R</th>
                    <th className="py-1.5 pr-3 text-right">Total R</th>
                    <th className="py-1.5 text-right">Expectancy</th>
                  </tr>
                </thead>
                <tbody>
                  {slices.map((s) => (
                    <tr
                      key={s.key}
                      className={cn('border-b border-hairline last:border-0', s.low_confidence && 'opacity-50')}
                    >
                      <td className="py-1.5 pr-3">
                        <span className="text-ink">{keyLabel(dimension, s.key)}</span>
                        {s.low_confidence && (
                          <Badge variant="muted" className="ml-2">
                            low confidence
                          </Badge>
                        )}
                      </td>
                      <td className="py-1.5 pr-3 text-right font-price tabular-nums text-ink-secondary">
                        {s.trade_count}
                      </td>
                      <td className="py-1.5 pr-3 text-right font-price tabular-nums text-ink-secondary">
                        {formatPercent(s.win_rate)}
                      </td>
                      <td
                        className={cn(
                          'py-1.5 pr-3 text-right font-price tabular-nums',
                          s.avg_r !== null && s.avg_r > 0 ? 'text-win' : s.avg_r !== null && s.avg_r < 0 ? 'text-loss' : 'text-ink',
                        )}
                      >
                        {formatR(s.avg_r)}
                      </td>
                      <td
                        className={cn(
                          'py-1.5 pr-3 text-right font-price tabular-nums',
                          s.total_r !== null && s.total_r > 0 ? 'text-win' : s.total_r !== null && s.total_r < 0 ? 'text-loss' : 'text-ink',
                        )}
                      >
                        {formatR(s.total_r)}
                      </td>
                      <td className="py-1.5 text-right font-price tabular-nums text-ink-secondary">
                        {formatMoney(s.expectancy)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          )
        })
      )}
    </div>
  )
}
