import * as React from 'react'
import { Plus, Trash2 } from 'lucide-react'
import {
  usePlaybooks,
  useCreatePlaybook,
  useUpdatePlaybook,
  useDeletePlaybook,
  useAddPlaybookRule,
  useUpdatePlaybookRule,
  useDeletePlaybookRule,
  type Playbook,
} from '@/features/playbooks/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'

function NewPlaybookDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const [name, setName] = React.useState('')
  const [market, setMarket] = React.useState('')
  const [description, setDescription] = React.useState('')
  const create = useCreatePlaybook()

  React.useEffect(() => {
    if (open) {
      setName('')
      setMarket('')
      setDescription('')
    }
  }, [open])

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!name.trim()) return
    create.mutate(
      { name: name.trim(), market: market.trim() || null, description: description.trim() || null, is_active: true, rules: [] },
      { onSuccess: () => onOpenChange(false) },
    )
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>New playbook</DialogTitle>
          <DialogDescription>Define a setup. Add its rule checklist afterward.</DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="flex flex-col gap-3">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="pb-name">Name</Label>
            <Input id="pb-name" value={name} onChange={(e) => setName(e.target.value)} placeholder="ORB breakout" autoFocus />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="pb-market">Market (optional)</Label>
            <Input id="pb-market" value={market} onChange={(e) => setMarket(e.target.value)} placeholder="futures" />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="pb-desc">Description (optional)</Label>
            <textarea
              id="pb-desc"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={3}
              className="w-full rounded-md border border-hairline-strong bg-elevated p-3 text-sm text-ink placeholder:text-ink-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            />
          </div>
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={create.isPending || !name.trim()}>
              {create.isPending ? 'Creating…' : 'Create playbook'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function RuleRow({ playbookId, ruleId, text }: { playbookId: number; ruleId: number; text: string }) {
  const [editing, setEditing] = React.useState(false)
  const [value, setValue] = React.useState(text)
  const update = useUpdatePlaybookRule(playbookId)
  const remove = useDeletePlaybookRule(playbookId)

  if (editing) {
    return (
      <div className="flex items-center gap-2">
        <Input
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && value.trim()) {
              update.mutate({ ruleId, text: value.trim() }, { onSuccess: () => setEditing(false) })
            }
            if (e.key === 'Escape') {
              setValue(text)
              setEditing(false)
            }
          }}
          autoFocus
        />
        <Button
          size="sm"
          onClick={() => value.trim() && update.mutate({ ruleId, text: value.trim() }, { onSuccess: () => setEditing(false) })}
        >
          Save
        </Button>
      </div>
    )
  }

  return (
    <div className="group flex items-center justify-between gap-2 rounded-md px-2 py-1.5 hover:bg-elevated">
      <button onClick={() => setEditing(true)} className="flex-1 text-left text-sm text-ink">
        {text}
      </button>
      <button
        onClick={() => remove.mutate(ruleId)}
        className="text-ink-muted opacity-0 hover:text-loss group-hover:opacity-100 focus-visible:opacity-100"
        aria-label="Delete rule"
      >
        <Trash2 className="h-3.5 w-3.5" />
      </button>
    </div>
  )
}

function PlaybookCard({ playbook }: { playbook: Playbook }) {
  const [newRuleText, setNewRuleText] = React.useState('')
  const update = useUpdatePlaybook(playbook.id)
  const remove = useDeletePlaybook()
  const addRule = useAddPlaybookRule(playbook.id)
  const [deleteError, setDeleteError] = React.useState<string | null>(null)

  function handleAddRule(e: React.FormEvent) {
    e.preventDefault()
    if (!newRuleText.trim()) return
    addRule.mutate(
      { text: newRuleText.trim(), sort_order: playbook.rules.length },
      { onSuccess: () => setNewRuleText('') },
    )
  }

  return (
    <div className="rounded-lg border border-hairline bg-surface p-4">
      <div className="mb-2 flex items-start justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-sm font-medium text-ink">{playbook.name}</h3>
            {playbook.market && <Badge variant="neutral">{playbook.market}</Badge>}
            {!playbook.is_active && <Badge variant="muted">retired</Badge>}
          </div>
          {playbook.description && <p className="mt-1 text-xs text-ink-secondary">{playbook.description}</p>}
        </div>
        <div className="flex gap-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => update.mutate({ is_active: !playbook.is_active })}
          >
            {playbook.is_active ? 'Retire' : 'Reactivate'}
          </Button>
          <Button
            variant="ghost"
            size="icon"
            onClick={() => {
              setDeleteError(null)
              remove.mutate(playbook.id, {
                onError: () => setDeleteError('Assigned to trades — retire it instead of deleting.'),
              })
            }}
            aria-label="Delete playbook"
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      </div>
      {deleteError && <p className="mb-2 text-xs text-loss">{deleteError}</p>}

      <div className="flex flex-col gap-0.5">
        {playbook.rules.map((rule) => (
          <RuleRow key={rule.id} playbookId={playbook.id} ruleId={rule.id} text={rule.text} />
        ))}
      </div>

      <form onSubmit={handleAddRule} className="mt-2 flex gap-2">
        <Input
          value={newRuleText}
          onChange={(e) => setNewRuleText(e.target.value)}
          placeholder="Add a rule…"
          className="text-sm"
        />
        <Button type="submit" variant="outline" size="sm" disabled={!newRuleText.trim()}>
          <Plus className="h-3.5 w-3.5" />
        </Button>
      </form>
    </div>
  )
}

export function PlaybooksPage() {
  const { data: playbooks, isLoading } = usePlaybooks()
  const [createOpen, setCreateOpen] = React.useState(false)

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-medium text-ink">Playbooks</h1>
          <p className="text-xs text-ink-secondary">Define setups with explicit rule checklists.</p>
        </div>
        <Button onClick={() => setCreateOpen(true)}>
          <Plus className="h-4 w-4" />
          New playbook
        </Button>
      </div>

      {isLoading ? (
        <div className="flex flex-col gap-3">
          {Array.from({ length: 2 }).map((_, i) => (
            <Skeleton key={i} className="h-40 w-full" />
          ))}
        </div>
      ) : !playbooks || playbooks.length === 0 ? (
        <div className="rounded-lg border border-dashed border-hairline-strong p-10 text-center">
          <p className="text-sm text-ink-secondary">Define your first playbook to start tracking rule adherence.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {playbooks.map((playbook) => (
            <PlaybookCard key={playbook.id} playbook={playbook} />
          ))}
        </div>
      )}

      <NewPlaybookDialog open={createOpen} onOpenChange={setCreateOpen} />
    </div>
  )
}
