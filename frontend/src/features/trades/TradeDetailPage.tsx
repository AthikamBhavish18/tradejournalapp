import * as React from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { useExecutions, useTrade, useUpdateTrade, useVoidTrade } from '@/features/trades/api'
import { PlaybookChecklist } from '@/features/trades/PlaybookChecklist'
import { MistakeTags } from '@/features/trades/MistakeTags'
import { AttachmentsGallery } from '@/features/trades/AttachmentsGallery'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import { formatMoney, formatPrice, formatQuantity, formatR, formatTicks, trimForEditing } from '@/lib/formatters'
import { formatDateTime, formatHoldTime, formatSessionDate, formatSessionLabel } from '@/lib/dates'
import { cn } from '@/lib/cn'
import { SESSION_DOT } from '@/lib/series-colors'

function Metric({ label, value, tone, dotColor }: { label: string; value: string; tone?: 'win' | 'loss'; dotColor?: string }) {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-xs text-ink-muted">{label}</span>
      <span
        className={cn(
          'flex items-center gap-1.5 font-price tabular-nums text-lg',
          tone === 'win' && 'text-win',
          tone === 'loss' && 'text-loss',
        )}
      >
        {dotColor && <span className={cn('h-2 w-2 shrink-0 rounded-full', dotColor)} />}
        {value}
      </span>
    </div>
  )
}

export function TradeDetailPage() {
  const { tradeId } = useParams<{ tradeId: string }>()
  const navigate = useNavigate()
  const id = Number(tradeId)
  const { data: trade, isLoading } = useTrade(id)
  const { data: executions } = useExecutions(trade?.id ?? null)

  const [notes, setNotes] = React.useState('')
  const [initialStop, setInitialStop] = React.useState('')
  const [plannedTarget, setPlannedTarget] = React.useState('')
  React.useEffect(() => {
    if (!trade) return
    setNotes(trade.notes ?? '')
    setInitialStop(trimForEditing(trade.initial_stop))
    setPlannedTarget(trimForEditing(trade.planned_target))
  }, [trade])

  const updateTrade = useUpdateTrade(id, trade?.account_id ?? 0)
  const voidTrade = useVoidTrade(id, trade?.account_id ?? 0)

  function savePlan() {
    updateTrade.mutate({
      notes: notes || null,
      initial_stop: initialStop === '' ? null : Number(initialStop),
      planned_target: plannedTarget === '' ? null : Number(plannedTarget),
    })
  }

  function handleVoid() {
    const reason = window.prompt('Why is this trade being voided? (e.g. "broker busted this fill")')
    if (reason) voidTrade.mutate(reason)
  }

  if (isLoading || !trade) {
    return (
      <div className="flex flex-col gap-3">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="h-32 w-full" />
      </div>
    )
  }

  const pnlTone = trade.pnl_account === null ? undefined : Number(trade.pnl_account) > 0 ? 'win' : 'loss'
  const rTone = trade.r_multiple === null ? undefined : Number(trade.r_multiple) > 0 ? 'win' : 'loss'

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center gap-3">
        <Button variant="ghost" size="icon" onClick={() => navigate('/trades')} aria-label="Back to trade log">
          <ArrowLeft className="h-4 w-4" />
        </Button>
        <div className="flex items-center gap-2">
          <h1 className="text-xl font-medium text-ink">
            {trade.root_symbol} · {trade.contract_symbol}
          </h1>
          <Badge variant={trade.direction === 1 ? 'win' : 'loss'}>{trade.direction === 1 ? 'Long' : 'Short'}</Badge>
          <Badge variant={trade.status === 'voided' ? 'muted' : trade.status === 'open' ? 'accent' : 'neutral'}>
            {trade.status}
          </Badge>
        </div>
      </div>

      {trade.status === 'voided' && (
        <div className="rounded-md border border-hairline-strong bg-surface p-3 text-sm text-ink-secondary">
          Voided: {trade.void_reason}
        </div>
      )}

      <section className="grid grid-cols-2 gap-4 rounded-lg border border-hairline bg-surface p-4 sm:grid-cols-4">
        <Metric label="P&L" value={formatMoney(trade.pnl_account)} tone={pnlTone} />
        <Metric label="R multiple" value={formatR(trade.r_multiple)} tone={rTone} />
        <Metric label="Avg entry" value={formatPrice(trade.avg_entry)} />
        <Metric label="Avg exit" value={formatPrice(trade.avg_exit)} />
        <Metric label="Quantity" value={formatQuantity(trade.max_quantity)} />
        <Metric label="Hold time" value={formatHoldTime(trade.hold_seconds)} />
        <Metric
          label="Session"
          value={formatSessionLabel(trade.session)}
          dotColor={trade.session ? (SESSION_DOT[trade.session] ?? 'bg-ink-muted') : undefined}
        />
        <Metric label="Session date" value={formatSessionDate(trade.session_date)} />
        <Metric label="Entry slippage" value={formatTicks(trade.entry_slippage_ticks)} />
        <Metric label="Slippage cost" value={formatR(trade.entry_slippage_r)} />
        <Metric label="Opened" value={formatDateTime(trade.opened_at)} />
        <Metric label="Closed" value={formatDateTime(trade.closed_at)} />
      </section>

      <section className="rounded-lg border border-hairline bg-surface p-4">
        <h2 className="mb-3 text-sm font-medium text-ink">Executions</h2>
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-hairline text-left text-xs uppercase tracking-wide text-ink-muted">
              <th className="py-1.5 pr-3">Time</th>
              <th className="py-1.5 pr-3">Side</th>
              <th className="py-1.5 pr-3 text-right">Qty</th>
              <th className="py-1.5 text-right">Price</th>
            </tr>
          </thead>
          <tbody>
            {executions?.map((ex) => (
              <tr key={ex.id} className="border-b border-hairline last:border-0">
                <td className="py-1.5 pr-3 tabular-nums text-ink-secondary">{formatDateTime(ex.executed_at)}</td>
                <td className="py-1.5 pr-3">
                  <Badge variant={ex.side === 'buy' ? 'win' : 'loss'}>{ex.side}</Badge>
                </td>
                <td className="py-1.5 pr-3 text-right font-price tabular-nums">{formatQuantity(ex.quantity)}</td>
                <td className="py-1.5 text-right font-price tabular-nums">{formatPrice(ex.price)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <AttachmentsGallery tradeId={trade.id} />

      <PlaybookChecklist trade={trade} />

      <MistakeTags tradeId={trade.id} />

      <section className="flex flex-col gap-3 rounded-lg border border-hairline bg-surface p-4">
        <h2 className="text-sm font-medium text-ink">Plan &amp; notes</h2>
        <div className="grid grid-cols-2 gap-3">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="detail-stop">Stop</Label>
            <Input id="detail-stop" numeric value={initialStop} onChange={(e) => setInitialStop(e.target.value)} />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="detail-target">Target</Label>
            <Input id="detail-target" numeric value={plannedTarget} onChange={(e) => setPlannedTarget(e.target.value)} />
          </div>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="detail-notes">Notes</Label>
          <textarea
            id="detail-notes"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            rows={4}
            className="w-full rounded-md border border-hairline-strong bg-elevated p-3 text-sm text-ink placeholder:text-ink-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            placeholder="What was the setup? What did you see?"
          />
        </div>
        <div className="flex items-center justify-between">
          <Button variant="destructive" size="sm" onClick={handleVoid} disabled={trade.status === 'voided'}>
            Void trade
          </Button>
          <Button size="sm" onClick={savePlan} disabled={updateTrade.isPending}>
            {updateTrade.isPending ? 'Saving…' : 'Save'}
          </Button>
        </div>
      </section>
    </div>
  )
}
