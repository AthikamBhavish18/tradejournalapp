import * as React from 'react'
import { AlertTriangle, BarChart3, CalendarClock, Target, TrendingDown, type LucideIcon } from 'lucide-react'
import { useAccounts } from '@/lib/account-context'
import {
  useAccountHealth,
  useCreatePropRulesetForAccount,
  usePropRuleset,
  useSetDrawdownOverride,
  useUpdatePropRuleset,
} from '@/features/accounts/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import { Badge } from '@/components/ui/badge'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { formatMoney, formatPercent } from '@/lib/formatters'
import { formatSessionDate } from '@/lib/dates'
import { cn } from '@/lib/cn'

// Identity icons only — danger stays on the card's own border/text color
// (dataviz skill: status color never doubles as a categorical mark).
const HEALTH_CARD_COLORS = ['text-series-1', 'text-series-2', 'text-series-4', 'text-series-7'] as const

function HealthCard({
  title,
  danger,
  icon: Icon,
  iconColor,
  children,
}: {
  title: string
  danger?: boolean
  icon?: LucideIcon
  iconColor?: string
  children: React.ReactNode
}) {
  return (
    <div className={cn('rounded-lg border bg-surface p-4', danger ? 'border-loss/30' : 'border-hairline')}>
      <h3 className="mb-3 flex items-center gap-1.5 text-sm font-medium text-ink">
        {Icon && <Icon className={cn('h-4 w-4 shrink-0', iconColor)} />}
        {title}
      </h3>
      {children}
    </div>
  )
}

const EMPTY_RULESET_FORM = {
  name: '', firm: '', trailing_dd_amount: '', trailing_dd_basis: 'eod' as 'eod' | 'intraday',
  trailing_locks_at_breakeven: false, daily_loss_limit: '', profit_target: '', consistency_pct: '', max_contracts: '',
}

function ConfigureRulesetDialog({
  accountId,
  existingRulesetId,
  open,
  onOpenChange,
}: {
  accountId: number
  existingRulesetId: number | null
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const { data: existing } = usePropRuleset(open ? existingRulesetId : null)
  const create = useCreatePropRulesetForAccount(accountId)
  const update = useUpdatePropRuleset(existingRulesetId ?? 0, accountId)
  const [form, setForm] = React.useState(EMPTY_RULESET_FORM)

  React.useEffect(() => {
    if (!open) return
    if (existing) {
      setForm({
        name: existing.name, firm: existing.firm,
        trailing_dd_amount: existing.trailing_dd_amount ?? '', trailing_dd_basis: existing.trailing_dd_basis ?? 'eod',
        trailing_locks_at_breakeven: existing.trailing_locks_at_breakeven,
        daily_loss_limit: existing.daily_loss_limit ?? '', profit_target: existing.profit_target ?? '',
        consistency_pct: existing.consistency_pct ?? '', max_contracts: existing.max_contracts ? String(existing.max_contracts) : '',
      })
    } else if (!existingRulesetId) {
      setForm(EMPTY_RULESET_FORM)
    }
  }, [open, existing, existingRulesetId])

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!form.name.trim() || !form.firm.trim()) return
    const payload = {
      name: form.name.trim(),
      firm: form.firm.trim(),
      trailing_dd_amount: form.trailing_dd_amount || null,
      trailing_dd_basis: form.trailing_dd_basis,
      trailing_locks_at_breakeven: form.trailing_locks_at_breakeven,
      daily_loss_limit: form.daily_loss_limit || null,
      profit_target: form.profit_target || null,
      consistency_pct: form.consistency_pct || null,
      max_contracts: form.max_contracts ? Number(form.max_contracts) : null,
    }
    const mutation = existingRulesetId ? update : create
    mutation.mutate(payload, { onSuccess: () => onOpenChange(false) })
  }

  const isPending = existingRulesetId ? update.isPending : create.isPending

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Configure prop ruleset</DialogTitle>
          <DialogDescription>Enter your account's actual parameters from your firm's dashboard.</DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="flex max-h-[70vh] flex-col gap-3 overflow-y-auto">
          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="rs-name">Ruleset name</Label>
              <Input id="rs-name" value={form.name} onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))} placeholder="50k Eval" autoFocus />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="rs-firm">Firm</Label>
              <Input id="rs-firm" value={form.firm} onChange={(e) => setForm((p) => ({ ...p, firm: e.target.value }))} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="rs-trailing">Trailing drawdown ($)</Label>
              <Input id="rs-trailing" numeric value={form.trailing_dd_amount} onChange={(e) => setForm((p) => ({ ...p, trailing_dd_amount: e.target.value }))} />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="rs-daily">Daily loss limit ($)</Label>
              <Input id="rs-daily" numeric value={form.daily_loss_limit} onChange={(e) => setForm((p) => ({ ...p, daily_loss_limit: e.target.value }))} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="rs-target">Profit target ($)</Label>
              <Input id="rs-target" numeric value={form.profit_target} onChange={(e) => setForm((p) => ({ ...p, profit_target: e.target.value }))} />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="rs-consistency">Consistency limit (%)</Label>
              <Input id="rs-consistency" numeric value={form.consistency_pct} onChange={(e) => setForm((p) => ({ ...p, consistency_pct: e.target.value }))} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="rs-contracts">Max contracts</Label>
              <Input id="rs-contracts" numeric value={form.max_contracts} onChange={(e) => setForm((p) => ({ ...p, max_contracts: e.target.value }))} />
            </div>
            <div className="flex flex-col justify-end gap-1.5 pb-2">
              <label className="flex items-center gap-2 text-xs text-ink-secondary">
                <input
                  type="checkbox"
                  checked={form.trailing_locks_at_breakeven}
                  onChange={(e) => setForm((p) => ({ ...p, trailing_locks_at_breakeven: e.target.checked }))}
                />
                Locks at breakeven
              </label>
            </div>
          </div>
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button type="submit" disabled={isPending || !form.name.trim() || !form.firm.trim()}>
              {isPending ? 'Saving…' : 'Save ruleset'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function AccountHealthPage() {
  const { selectedAccountId, selectedAccount } = useAccounts()
  const { data: health, isLoading } = useAccountHealth(selectedAccountId)
  const setOverride = useSetDrawdownOverride(selectedAccountId ?? 0)
  const [configureOpen, setConfigureOpen] = React.useState(false)
  const [overrideInput, setOverrideInput] = React.useState('')

  if (!selectedAccountId) {
    return <p className="text-sm text-ink-secondary">Create an account to see its health.</p>
  }

  if (isLoading) {
    return (
      <div className="flex flex-col gap-3">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-40 w-full" />
      </div>
    )
  }

  if (!health?.has_prop_ruleset) {
    return (
      <div className="flex flex-col gap-4">
        <div>
          <h1 className="text-xl font-medium text-ink">Account health</h1>
          <p className="text-xs text-ink-secondary">{selectedAccount?.name}</p>
        </div>
        <div className="rounded-lg border border-dashed border-hairline-strong p-10 text-center">
          <p className="mb-3 text-sm text-ink-secondary">No prop ruleset configured for this account yet.</p>
          <Button onClick={() => setConfigureOpen(true)}>Configure prop ruleset</Button>
        </div>
        <ConfigureRulesetDialog
          accountId={selectedAccountId}
          existingRulesetId={null}
          open={configureOpen}
          onOpenChange={setConfigureOpen}
        />
      </div>
    )
  }

  const dd = health.trailing_drawdown
  const ddDanger = dd ? Number(dd.distance_to_floor) / Number(dd.trailing_dd_amount) <= 0.25 : false
  const dailyLossDanger = health.daily_loss ? ['warn_75', 'breached'].includes(health.daily_loss.level) : false

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-medium text-ink">Account health</h1>
          <p className="text-xs text-ink-secondary">{selectedAccount?.name}</p>
        </div>
        <Button variant="outline" size="sm" onClick={() => setConfigureOpen(true)}>Edit ruleset</Button>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {dd && (
          <HealthCard title="Trailing drawdown" danger={ddDanger} icon={TrendingDown} iconColor={HEALTH_CARD_COLORS[0]}>
            <div className="mb-2 flex items-baseline gap-2">
              <span className={cn('font-price text-2xl tabular-nums', ddDanger ? 'text-loss' : 'text-ink')}>
                {formatMoney(dd.distance_to_floor)}
              </span>
              <span className="text-xs text-ink-muted">to floor</span>
              <Badge variant="muted" className="ml-auto">estimate</Badge>
            </div>
            <div className="grid grid-cols-3 gap-2 text-xs text-ink-secondary">
              <div>High-water mark<div className="font-price tabular-nums text-ink">{formatMoney(dd.high_water_mark)}</div></div>
              <div>Floor<div className="font-price tabular-nums text-ink">{formatMoney(dd.floor)}</div></div>
              <div>Current equity<div className="font-price tabular-nums text-ink">{formatMoney(dd.current_equity)}</div></div>
            </div>
            <div className="mt-3 border-t border-hairline pt-3">
              <Label htmlFor="dd-override" className="mb-1 block">Actual drawdown from broker (optional)</Label>
              <div className="flex gap-2">
                <Input
                  id="dd-override"
                  numeric
                  placeholder={dd.manual_override_remaining ?? 'Not set'}
                  value={overrideInput}
                  onChange={(e) => setOverrideInput(e.target.value)}
                />
                <Button size="sm" onClick={() => setOverride.mutate(overrideInput ? Number(overrideInput) : null)}>
                  Save
                </Button>
              </div>
              {dd.manual_override_remaining !== null && (
                <p className="mt-1 text-xs text-ink-muted">
                  Reconciled to {formatMoney(dd.manual_override_remaining)} as of {dd.manual_override_at?.slice(0, 10)}
                </p>
              )}
            </div>
          </HealthCard>
        )}

        {health.daily_loss && (
          <HealthCard title="Daily loss" danger={dailyLossDanger} icon={CalendarClock} iconColor={HEALTH_CARD_COLORS[1]}>
            <div className="mb-2 flex items-baseline gap-2">
              <span className={cn('font-price text-2xl tabular-nums', dailyLossDanger ? 'text-loss' : 'text-ink')}>
                {formatMoney(health.daily_loss.loss_today)}
              </span>
              <span className="text-xs text-ink-muted">of {formatMoney(health.daily_loss.limit)} limit</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-elevated">
              <div
                className={cn('h-full rounded-full', dailyLossDanger ? 'bg-loss' : 'bg-accent')}
                style={{ width: `${Math.min(100, Number(health.daily_loss.pct_consumed) * 100)}%` }}
              />
            </div>
            <p className="mt-2 text-xs text-ink-secondary">{formatPercent(health.daily_loss.pct_consumed)} consumed · {formatSessionDate(health.daily_loss.session_date)}</p>
          </HealthCard>
        )}

        {health.profit_target && (
          <HealthCard title="Profit target" icon={Target} iconColor={HEALTH_CARD_COLORS[2]}>
            <div className="mb-2 flex items-baseline gap-2">
              <span className="font-price text-2xl tabular-nums text-ink">{formatMoney(health.profit_target.current_profit)}</span>
              <span className="text-xs text-ink-muted">of {formatMoney(health.profit_target.target)}</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-elevated">
              <div className="h-full rounded-full bg-win" style={{ width: `${Math.min(100, Math.max(0, Number(health.profit_target.pct_complete) * 100))}%` }} />
            </div>
            <p className="mt-2 text-xs text-ink-secondary">{formatPercent(health.profit_target.pct_complete)} complete</p>
          </HealthCard>
        )}

        {health.consistency && (
          <HealthCard
            title="Consistency"
            danger={!health.consistency.is_compliant}
            icon={BarChart3}
            iconColor={HEALTH_CARD_COLORS[3]}
          >
            {health.consistency.worst_day_date ? (
              <>
                <div className="mb-2 flex items-center gap-2">
                  <Badge variant={health.consistency.is_compliant ? 'win' : 'loss'}>
                    {health.consistency.is_compliant ? 'Compliant' : 'Over limit'}
                  </Badge>
                  <span className="text-xs text-ink-secondary">
                    Worst day {formatSessionDate(health.consistency.worst_day_date)}: {formatPercent(Number(health.consistency.worst_day_pct) / 100)} of total profit
                  </span>
                </div>
                {!health.consistency.is_compliant && health.consistency.additional_profit_needed && (
                  <p className="text-xs text-ink-secondary">
                    Needs {formatMoney(health.consistency.additional_profit_needed)} more profit elsewhere to come back into compliance.
                  </p>
                )}
              </>
            ) : (
              <p className="text-xs text-ink-secondary">No profitable days yet — nothing to evaluate.</p>
            )}
          </HealthCard>
        )}
      </div>

      {(health.contract_violations.length > 0 || health.correlated_exposure.length > 0) && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {health.contract_violations.length > 0 && (
            <HealthCard title="Contract limit violations" danger icon={AlertTriangle} iconColor="text-loss">
              <ul className="flex flex-col gap-1 text-sm">
                {health.contract_violations.map((v) => (
                  <li key={v.trade_id} className="flex justify-between text-ink-secondary">
                    <span>{v.root_symbol} (trade #{v.trade_id})</span>
                    <span className="font-price tabular-nums text-loss">{v.max_quantity} / {v.limit} max</span>
                  </li>
                ))}
              </ul>
            </HealthCard>
          )}
          {health.correlated_exposure.length > 0 && (
            <HealthCard title="Concurrent correlated exposure" danger icon={AlertTriangle} iconColor="text-loss">
              <ul className="flex flex-col gap-1 text-sm">
                {health.correlated_exposure.map((g) => (
                  <li key={g.correlation_group} className="flex justify-between text-ink-secondary">
                    <span>{g.correlation_group} ({g.trade_ids.length} open)</span>
                    <span className="font-price tabular-nums text-loss">{formatMoney(g.total_risk)} risk</span>
                  </li>
                ))}
              </ul>
            </HealthCard>
          )}
        </div>
      )}

      <ConfigureRulesetDialog
        accountId={selectedAccountId}
        existingRulesetId={selectedAccount?.prop_ruleset_id ?? null}
        open={configureOpen}
        onOpenChange={setConfigureOpen}
      />
    </div>
  )
}
