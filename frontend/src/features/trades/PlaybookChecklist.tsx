import * as React from 'react'
import { usePlaybooks } from '@/features/playbooks/api'
import { useTradeRuleChecks, useSetTradeRuleChecks } from '@/features/playbooks/api'
import { useUpdateTrade } from '@/features/trades/api'
import type { Trade } from '@/features/trades/api'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Label } from '@/components/ui/label'
import { cn } from '@/lib/cn'

// PRD §5.1: "Playbooks — define setups with explicit rule checklists. Tag
// trades to a playbook, tick rules at review time." Each rule is a
// followed/broke toggle rather than a checkbox — a rule nobody has reviewed
// yet must stay distinguishable from one explicitly marked broken, since
// the rule-adherence analysis (the headline feature) excludes unreviewed
// trades rather than silently counting them as compliant.
export function PlaybookChecklist({ trade }: { trade: Trade }) {
  // fetch every playbook (not just active ones) — a trade assigned to a
  // since-retired playbook must still show its checklist; retirement only
  // hides a playbook from the *assignment* dropdown, not from history.
  const { data: allPlaybooks } = usePlaybooks()
  const { data: existingChecks } = useTradeRuleChecks(trade.id)
  const updateTrade = useUpdateTrade(trade.id, trade.account_id)
  const setChecks = useSetTradeRuleChecks(trade.id)

  const [pending, setPending] = React.useState<Record<number, boolean>>({})

  React.useEffect(() => {
    const initial: Record<number, boolean> = {}
    for (const check of existingChecks ?? []) initial[check.rule_id] = check.followed
    setPending(initial)
  }, [existingChecks, trade.id])

  const assignedPlaybook = allPlaybooks?.find((p) => p.id === trade.playbook_id)
  const selectablePlaybooks = allPlaybooks?.filter((p) => p.is_active || p.id === trade.playbook_id)

  function handlePlaybookChange(value: string) {
    updateTrade.mutate({ playbook_id: value === 'none' ? null : Number(value) })
  }

  function setRuleState(ruleId: number, followed: boolean) {
    const next = { ...pending, [ruleId]: followed }
    setPending(next)
    if (!assignedPlaybook) return
    const checks = assignedPlaybook.rules.filter((r) => r.id in next).map((r) => ({ rule_id: r.id, followed: next[r.id] }))
    setChecks.mutate(checks)
  }

  return (
    <section className="flex flex-col gap-3 rounded-lg border border-hairline bg-surface p-4">
      <h2 className="text-sm font-medium text-ink">Playbook</h2>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="playbook-select">Setup</Label>
        <Select value={trade.playbook_id ? String(trade.playbook_id) : 'none'} onValueChange={handlePlaybookChange}>
          <SelectTrigger id="playbook-select">
            <SelectValue placeholder="No playbook assigned" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="none">No playbook</SelectItem>
            {selectablePlaybooks?.map((p) => (
              <SelectItem key={p.id} value={String(p.id)}>
                {p.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {assignedPlaybook && assignedPlaybook.rules.length > 0 && (
        <div className="flex flex-col gap-1">
          {assignedPlaybook.rules.map((rule) => {
            const state = pending[rule.id] // undefined | true | false
            return (
              <div key={rule.id} className="flex items-center justify-between gap-3 rounded-md px-2 py-1.5">
                <span className="text-sm text-ink">{rule.text}</span>
                <div className="flex shrink-0 gap-1">
                  <button
                    onClick={() => setRuleState(rule.id, true)}
                    className={cn(
                      'rounded-md border px-2 py-0.5 text-xs transition-colors',
                      'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                      state === true
                        ? 'border-win/30 bg-win/10 text-win'
                        : 'border-hairline-strong text-ink-secondary hover:text-ink',
                    )}
                  >
                    Followed
                  </button>
                  <button
                    onClick={() => setRuleState(rule.id, false)}
                    className={cn(
                      'rounded-md border px-2 py-0.5 text-xs transition-colors',
                      'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                      state === false
                        ? 'border-loss/30 bg-loss/10 text-loss'
                        : 'border-hairline-strong text-ink-secondary hover:text-ink',
                    )}
                  >
                    Broke
                  </button>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </section>
  )
}
