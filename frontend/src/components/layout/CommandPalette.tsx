import * as React from 'react'
import { useNavigate, type NavigateFunction } from 'react-router-dom'
import { Calculator, HeartPulse, LayoutDashboard, LineChart, ListChecks, NotebookText, Plus, Upload } from 'lucide-react'
import { Dialog, DialogContent, DialogTitle } from '@/components/ui/dialog'
import { cn } from '@/lib/cn'

type Command = {
  id: string
  label: string
  icon: React.ComponentType<{ className?: string }>
  run: (navigate: NavigateFunction) => void
}

const COMMANDS: Command[] = [
  { id: 'new-trade', label: 'New trade', icon: Plus, run: (navigate) => navigate('/trades?new=1') },
  { id: 'dashboard', label: 'Go to Dashboard', icon: LayoutDashboard, run: (navigate) => navigate('/dashboard') },
  { id: 'trades', label: 'Go to Trade log', icon: ListChecks, run: (navigate) => navigate('/trades') },
  { id: 'import', label: 'Go to Import', icon: Upload, run: (navigate) => navigate('/import') },
  { id: 'analytics', label: 'Go to Edge report', icon: LineChart, run: (navigate) => navigate('/analytics') },
  { id: 'playbooks', label: 'Go to Playbooks', icon: NotebookText, run: (navigate) => navigate('/playbooks') },
  { id: 'account-health', label: 'Go to Account health', icon: HeartPulse, run: (navigate) => navigate('/account-health') },
  { id: 'calculator', label: 'Go to Position size calculator', icon: Calculator, run: (navigate) => navigate('/calculator') },
]

export function CommandPalette({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const navigate = useNavigate()
  const [query, setQuery] = React.useState('')
  const [activeIndex, setActiveIndex] = React.useState(0)
  const inputRef = React.useRef<HTMLInputElement>(null)

  const filtered = COMMANDS.filter((c) => c.label.toLowerCase().includes(query.toLowerCase()))

  React.useEffect(() => {
    if (!open) return
    setQuery('')
    setActiveIndex(0)
    const frame = requestAnimationFrame(() => inputRef.current?.focus())
    return () => cancelAnimationFrame(frame)
  }, [open])

  React.useEffect(() => {
    setActiveIndex(0)
  }, [query])

  function execute(command: Command) {
    command.run(navigate)
    onOpenChange(false)
  }

  function handleKeyDown(e: React.KeyboardEvent) {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setActiveIndex((i) => Math.min(i + 1, filtered.length - 1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActiveIndex((i) => Math.max(i - 1, 0))
    } else if (e.key === 'Enter') {
      e.preventDefault()
      const command = filtered[activeIndex]
      if (command) execute(command)
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="top-24 max-w-lg translate-y-0 gap-0 p-0" onKeyDown={handleKeyDown}>
        <DialogTitle className="sr-only">Command palette</DialogTitle>
        <input
          ref={inputRef}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Jump to a page or run a command…"
          className="w-full border-b border-hairline bg-transparent px-4 py-3 text-sm text-ink placeholder:text-ink-muted focus:outline-none"
        />
        <ul className="max-h-80 overflow-y-auto p-1.5">
          {filtered.length === 0 ? (
            <li className="px-3 py-6 text-center text-sm text-ink-secondary">No matches</li>
          ) : (
            filtered.map((command, index) => (
              <li key={command.id}>
                <button
                  onClick={() => execute(command)}
                  onMouseEnter={() => setActiveIndex(index)}
                  className={cn(
                    'flex w-full items-center gap-2.5 rounded-md px-3 py-2 text-left text-sm transition-colors',
                    'focus-visible:outline-none',
                    index === activeIndex ? 'bg-elevated text-ink' : 'text-ink-secondary',
                  )}
                >
                  <command.icon className="h-4 w-4 shrink-0" />
                  {command.label}
                </button>
              </li>
            ))
          )}
        </ul>
        <div className="flex items-center gap-3 border-t border-hairline px-4 py-2 text-xs text-ink-muted">
          <span>↑↓ navigate</span>
          <span>↵ select</span>
          <span>esc close</span>
        </div>
      </DialogContent>
    </Dialog>
  )
}
