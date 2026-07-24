import * as React from 'react'
import { z } from 'zod'
import { Trash2 } from 'lucide-react'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useDeleteAccount, useUpdateAccount } from '@/features/accounts/api'
import type { Account } from '@/features/accounts/api'
import { cn } from '@/lib/cn'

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

function toForm(account: Account) {
  return {
    name: account.name,
    broker: account.broker,
    kind: account.kind as 'eval' | 'funded' | 'live' | 'demo',
    currency: account.currency,
    startingBalance: String(Number(account.starting_balance)),
  }
}

export function EditAccountModal({
  account,
  open,
  onOpenChange,
}: {
  account: Account
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const updateAccount = useUpdateAccount(account.id)
  const deleteAccount = useDeleteAccount()
  const [form, setForm] = React.useState(() => toForm(account))
  const [isActive, setIsActive] = React.useState(account.is_active)
  const [error, setError] = React.useState<string | null>(null)
  const nameInputRef = React.useRef<HTMLInputElement>(null)

  React.useEffect(() => {
    if (open) {
      setForm(toForm(account))
      setIsActive(account.is_active)
      setError(null)
      requestAnimationFrame(() => nameInputRef.current?.focus())
    }
    // account is intentionally excluded — re-syncing on every account object
    // change (e.g. a background refetch) would stomp on in-progress edits
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open])

  function handleDelete() {
    const confirmed = window.confirm(
      `Delete "${account.name}"? This permanently erases every trade, execution, and stat for this account — it cannot be undone.`,
    )
    if (!confirmed) return
    deleteAccount.mutate(account.id, {
      onSuccess: () => onOpenChange(false),
      onError: () => setError('Could not delete — try again.'),
    })
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    const parsed = formSchema.safeParse(form)
    if (!parsed.success) {
      setError(parsed.error.issues[0]?.message ?? 'Check the form for errors')
      return
    }
    setError(null)
    const { data } = parsed
    updateAccount.mutate(
      {
        name: data.name,
        broker: data.broker,
        kind: data.kind,
        currency: data.currency,
        starting_balance: data.startingBalance,
        is_active: isActive,
      },
      {
        onSuccess: () => onOpenChange(false),
        onError: () => setError('Could not save — try again.'),
      },
    )
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Edit account</DialogTitle>
          <DialogDescription>Retiring an account keeps its history — it just stops showing as the default.</DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="flex flex-col gap-3">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="edit-account-name">Name</Label>
            <Input
              id="edit-account-name"
              ref={nameInputRef}
              value={form.name}
              onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="edit-account-broker">Broker</Label>
              <Input
                id="edit-account-broker"
                value={form.broker}
                onChange={(e) => setForm((p) => ({ ...p, broker: e.target.value }))}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="edit-account-kind">Type</Label>
              <Select value={form.kind} onValueChange={(v) => setForm((p) => ({ ...p, kind: v as typeof form.kind }))}>
                <SelectTrigger id="edit-account-kind">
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
              <Label htmlFor="edit-account-currency">Currency</Label>
              <Input
                id="edit-account-currency"
                value={form.currency}
                onChange={(e) => setForm((p) => ({ ...p, currency: e.target.value.toUpperCase() }))}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="edit-account-balance">Starting balance</Label>
              <Input
                id="edit-account-balance"
                numeric
                inputMode="decimal"
                value={form.startingBalance}
                onChange={(e) => setForm((p) => ({ ...p, startingBalance: e.target.value }))}
              />
            </div>
          </div>

          <div className="flex items-center justify-between rounded-md border border-hairline-strong px-3 py-2">
            <div className="flex flex-col">
              <span className="text-sm text-ink">Active</span>
              <span className="text-xs text-ink-muted">Inactive accounts are no longer the default selection.</span>
            </div>
            <button
              type="button"
              onClick={() => setIsActive((v) => !v)}
              aria-pressed={isActive}
              className={cn(
                'rounded-md border px-2.5 py-1 text-xs transition-colors',
                'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                isActive
                  ? 'border-win/30 bg-win/10 text-win'
                  : 'border-hairline-strong text-ink-secondary hover:text-ink',
              )}
            >
              {isActive ? 'Active' : 'Inactive'}
            </button>
          </div>

          {error && <p className="text-xs text-loss">{error}</p>}

          <DialogFooter className="justify-between">
            <Button
              type="button"
              variant="destructive"
              onClick={handleDelete}
              disabled={deleteAccount.isPending || updateAccount.isPending}
            >
              <Trash2 className="h-4 w-4" />
              {deleteAccount.isPending ? 'Deleting…' : 'Delete account'}
            </Button>
            <Button type="submit" disabled={updateAccount.isPending || deleteAccount.isPending}>
              {updateAccount.isPending ? 'Saving…' : 'Save'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
