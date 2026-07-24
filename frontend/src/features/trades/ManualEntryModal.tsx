import * as React from 'react'
import { z } from 'zod'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useCreateManualEntry, useInstruments } from '@/features/trades/api'
import { cn } from '@/lib/cn'

const formSchema = z.object({
  instrumentId: z.number({ error: 'Pick a symbol' }),
  contractSymbol: z.string().min(1, 'Contract symbol is required'),
  side: z.enum(['buy', 'sell']),
  quantity: z.coerce.number().positive('Quantity must be positive'),
  price: z.coerce.number().positive('Entry price must be positive'),
  initialStop: z.coerce.number().positive().optional().or(z.literal('')),
  plannedTarget: z.coerce.number().positive().optional().or(z.literal('')),
})

const emptyForm = {
  instrumentId: '',
  contractSymbol: '',
  side: 'buy' as 'buy' | 'sell',
  quantity: '',
  price: '',
  initialStop: '',
  plannedTarget: '',
}

export function ManualEntryModal({
  accountId,
  open,
  onOpenChange,
}: {
  accountId: number
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const { data: instruments } = useInstruments()
  const createManualEntry = useCreateManualEntry()
  const [form, setForm] = React.useState(emptyForm)
  const [error, setError] = React.useState<string | null>(null)

  const symbolInputRef = React.useRef<HTMLButtonElement>(null)

  // keyboard-first: the symbol field is where every entry starts (PRD §5.1)
  React.useEffect(() => {
    if (open) {
      setForm(emptyForm)
      setError(null)
      requestAnimationFrame(() => symbolInputRef.current?.focus())
    }
  }, [open])

  function handleSymbolChange(instrumentId: string) {
    const instrument = instruments?.find((i) => i.id === Number(instrumentId))
    setForm((prev) => ({
      ...prev,
      instrumentId,
      contractSymbol: instrument?.root_symbol ?? prev.contractSymbol,
    }))
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    const parsed = formSchema.safeParse({
      instrumentId: form.instrumentId === '' ? undefined : Number(form.instrumentId),
      contractSymbol: form.contractSymbol,
      side: form.side,
      quantity: form.quantity,
      price: form.price,
      initialStop: form.initialStop,
      plannedTarget: form.plannedTarget,
    })
    if (!parsed.success) {
      setError(parsed.error.issues[0]?.message ?? 'Check the form for errors')
      return
    }
    setError(null)
    const { data } = parsed
    createManualEntry.mutate(
      {
        account_id: accountId,
        instrument_id: data.instrumentId,
        contract_symbol: data.contractSymbol,
        side: data.side,
        quantity: data.quantity,
        price: data.price,
        initial_stop: data.initialStop === '' || data.initialStop === undefined ? null : data.initialStop,
        planned_target: data.plannedTarget === '' || data.plannedTarget === undefined ? null : data.plannedTarget,
      },
      { onSuccess: () => onOpenChange(false) },
    )
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Log a trade</DialogTitle>
          <DialogDescription>Symbol, side, quantity, and entry are required. Stop gates R.</DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="flex flex-col gap-3">
          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="symbol">Symbol</Label>
              <Select value={form.instrumentId ? String(form.instrumentId) : undefined} onValueChange={handleSymbolChange}>
                <SelectTrigger id="symbol" ref={symbolInputRef}>
                  <SelectValue placeholder="Select symbol" />
                </SelectTrigger>
                <SelectContent>
                  {instruments?.map((instrument) => (
                    <SelectItem key={instrument.id} value={String(instrument.id)}>
                      {instrument.root_symbol}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="contract">Contract</Label>
              <Input
                id="contract"
                value={form.contractSymbol}
                onChange={(e) => setForm((p) => ({ ...p, contractSymbol: e.target.value }))}
                placeholder="e.g. NQZ26"
              />
            </div>
          </div>

          <div className="flex flex-col gap-1.5">
            <Label>Side</Label>
            <div className="flex gap-2">
              {(['buy', 'sell'] as const).map((side) => (
                <button
                  key={side}
                  type="button"
                  onClick={() => setForm((p) => ({ ...p, side }))}
                  className={cn(
                    'h-9 flex-1 rounded-md border text-sm font-medium capitalize transition-colors',
                    'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                    form.side === side
                      ? side === 'buy'
                        ? 'border-win/30 bg-win/10 text-win'
                        : 'border-loss/30 bg-loss/10 text-loss'
                      : 'border-hairline-strong bg-elevated text-ink-secondary hover:text-ink',
                  )}
                >
                  {side === 'buy' ? 'Buy / Long' : 'Sell / Short'}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="quantity">Quantity</Label>
              <Input
                id="quantity"
                numeric
                inputMode="decimal"
                value={form.quantity}
                onChange={(e) => setForm((p) => ({ ...p, quantity: e.target.value }))}
                placeholder="1"
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="price">Entry price</Label>
              <Input
                id="price"
                numeric
                inputMode="decimal"
                value={form.price}
                onChange={(e) => setForm((p) => ({ ...p, price: e.target.value }))}
                placeholder="0.00"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 rounded-md border border-accent/20 bg-accent/5 p-3">
            <div className="flex flex-col gap-1.5">
              {/* Stop is the most important field on this form — it gates every R computation (PRD §2.5) */}
              <Label htmlFor="stop" className="text-ink">
                Stop
              </Label>
              <Input
                id="stop"
                numeric
                inputMode="decimal"
                value={form.initialStop}
                onChange={(e) => setForm((p) => ({ ...p, initialStop: e.target.value }))}
                placeholder="0.00"
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="target">Target (optional)</Label>
              <Input
                id="target"
                numeric
                inputMode="decimal"
                value={form.plannedTarget}
                onChange={(e) => setForm((p) => ({ ...p, plannedTarget: e.target.value }))}
                placeholder="0.00"
              />
            </div>
          </div>

          {error && <p className="text-xs text-loss">{error}</p>}
          {createManualEntry.isError && <p className="text-xs text-loss">Could not log the trade. Check the values and try again.</p>}

          <DialogFooter>
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createManualEntry.isPending}>
              {createManualEntry.isPending ? 'Logging…' : 'Log trade'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
