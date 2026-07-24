import { useAccounts } from '@/lib/account-context'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'

const KIND_LABELS: Record<string, string> = {
  eval: 'Evaluation',
  funded: 'Funded',
  live: 'Live',
  demo: 'Demo',
}

export function AccountSwitcher() {
  const { accounts, isLoading, selectedAccountId, setSelectedAccountId } = useAccounts()

  if (isLoading) return <Skeleton className="h-9 w-full" />

  if (accounts.length === 0) {
    return <p className="text-xs text-ink-muted">No accounts yet</p>
  }

  return (
    <Select
      value={selectedAccountId ? String(selectedAccountId) : ''}
      onValueChange={(value) => setSelectedAccountId(Number(value))}
    >
      <SelectTrigger aria-label="Selected account">
        <SelectValue placeholder="Select an account" />
      </SelectTrigger>
      <SelectContent>
        {accounts.map((account) => (
          <SelectItem key={account.id} value={String(account.id)}>
            <span className="flex flex-col items-start">
              <span>{account.name}</span>
              <span className="text-xs text-ink-muted">
                {KIND_LABELS[account.kind] ?? account.kind} · {account.broker}
              </span>
            </span>
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}
