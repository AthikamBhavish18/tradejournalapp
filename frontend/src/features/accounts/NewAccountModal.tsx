import * as React from 'react'
import { z } from 'zod'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useCreateAccount } from '@/features/accounts/api'
import { useAccounts } from '@/lib/account-context'

const KIND_OPTIONS = [
  { value: 'eval', label: 'Evaluation' },
  { value: 'funded', label: 'Funded' },
  { value: 'live', label: 'Live' },
  { value: 'demo', label: 'Demo' },
] as const

const formSchema = z.object({
  name: z.string().min(1, 'Name is required'),
  broker: z.string().min(1, 'Broker is required'),
  kind: z.enum(['eval', 'funded', 'live', 'demo']),
  currency: z.string().min(1, 'Currency is required'),
  startingBalance: z.coerce.number().positive('Starting balance must be positive'),
})

const emptyForm = { name: '', broker: '', kind: 'eval' as const, currency: 'USD', startingBalance: '' }

export function NewAccountModal({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const { setSelectedAccountId } = useAccounts()
  const createAccount = useCreateAccount()
  const [form, setForm] = React.useState(emptyForm)
  const [error, setError] = React.useState<string | null>(null)
  const nameInputRef = React.useRef<HTMLInputElement>(null)

  React.useEffect(() => {
    if (open) {
      setForm(emptyForm)
      setError(null)
      requestAnimationFrame(() => nameInputRef.current?.focus())
    }
  }, [open])

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    const parsed = formSchema.safeParse(form)
    if (!parsed.success) {
      setError(parsed.error.issues[0]?.message ?? 'Check the form for errors')
      return
    }
    setError(null)
    const { data } = parsed
    createAccount.mutate(
      {
        name: data.name,
        broker: data.broker,
        kind: data.kind,
        currency: data.currency,
        starting_balance: data.startingBalance,
        is_active: true,
      },
      {
        onSuccess: (account) => {
          setSelectedAccountId(account.id)
          onOpenChange(false)
        },
        onError: () => setError('Could not create the account — try again.'),
      },
    )
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>New account</DialogTitle>
          <DialogDescription>Every trade and stat in the app is scoped to an account.</DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="flex flex-col gap-3">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="account-name">Name</Label>
            <Input
              id="account-name"
              ref={nameInputRef}
              value={form.name}
              onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
              placeholder="e.g. Main eval"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="account-broker">Broker</Label>
              <Input
                id="account-broker"
                value={form.broker}
                onChange={(e) => setForm((p) => ({ ...p, broker: e.target.value }))}
                placeholder="e.g. Tradovate"
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="account-kind">Type</Label>
              <Select value={form.kind} onValueChange={(v) => setForm((p) => ({ ...p, kind: v as typeof form.kind }))}>
                <SelectTrigger id="account-kind">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {KIND_OPTIONS.map((k) => (
                    <SelectItem key={k.value} value={k.value}>
                      {k.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="account-currency">Currency</Label>
              <Input
                id="account-currency"
                value={form.currency}
                onChange={(e) => setForm((p) => ({ ...p, currency: e.target.value.toUpperCase() }))}
                placeholder="USD"
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="account-balance">Starting balance</Label>
              <Input
                id="account-balance"
                numeric
                inputMode="decimal"
                value={form.startingBalance}
                onChange={(e) => setForm((p) => ({ ...p, startingBalance: e.target.value }))}
                placeholder="50000"
              />
            </div>
          </div>

          {error && <p className="text-xs text-loss">{error}</p>}

          <DialogFooter>
            <Button type="submit" disabled={createAccount.isPending}>
              {createAccount.isPending ? 'Creating…' : 'Create account'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
