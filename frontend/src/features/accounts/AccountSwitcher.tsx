import * as React from 'react'
import { Pencil, Plus } from 'lucide-react'
import { useAccounts } from '@/lib/account-context'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Button } from '@/components/ui/button'
import { NewAccountModal } from '@/features/accounts/NewAccountModal'
import { EditAccountModal } from '@/features/accounts/EditAccountModal'
import { ACCOUNT_KIND_DOT } from '@/lib/series-colors'
import { cn } from '@/lib/cn'

const KIND_LABELS: Record<string, string> = {
  eval: 'Evaluation',
  funded: 'Funded',
  live: 'Live',
  demo: 'Demo',
}

export function AccountSwitcher() {
  const { accounts, isLoading, selectedAccountId, selectedAccount, setSelectedAccountId } = useAccounts()
  const [modalOpen, setModalOpen] = React.useState(false)
  const [editOpen, setEditOpen] = React.useState(false)

  if (isLoading) return <Skeleton className="h-9 w-full" />

  if (accounts.length === 0) {
    return (
      <>
        <Button size="sm" className="w-full" onClick={() => setModalOpen(true)}>
          <Plus className="h-4 w-4" />
          New account
        </Button>
        <NewAccountModal open={modalOpen} onOpenChange={setModalOpen} />
      </>
    )
  }

  return (
    <>
      <div className="flex items-center gap-1.5">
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
                  <span className="flex items-center gap-1.5 text-xs text-ink-muted">
                    <span className={cn('h-1.5 w-1.5 rounded-full', ACCOUNT_KIND_DOT[account.kind] ?? 'bg-ink-muted')} />
                    {KIND_LABELS[account.kind] ?? account.kind} · {account.broker}
                  </span>
                </span>
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        {selectedAccount && (
          <Button
            variant="outline"
            size="icon"
            className="shrink-0"
            onClick={() => setEditOpen(true)}
            aria-label="Edit account"
          >
            <Pencil className="h-4 w-4" />
          </Button>
        )}
        <Button
          variant="outline"
          size="icon"
          className="shrink-0"
          onClick={() => setModalOpen(true)}
          aria-label="New account"
        >
          <Plus className="h-4 w-4" />
        </Button>
      </div>
      <NewAccountModal open={modalOpen} onOpenChange={setModalOpen} />
      {selectedAccount && <EditAccountModal account={selectedAccount} open={editOpen} onOpenChange={setEditOpen} />}
    </>
  )
}
