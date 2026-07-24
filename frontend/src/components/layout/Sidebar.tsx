import * as React from 'react'
import { NavLink } from 'react-router-dom'
import { Calculator, ChevronsLeft, ChevronsRight, HeartPulse, LayoutDashboard, LineChart, ListChecks, NotebookText, Search, Upload } from 'lucide-react'
import { cn } from '@/lib/cn'
import { AccountSwitcher } from '@/features/accounts/AccountSwitcher'
import { AccountHealthStrip } from '@/features/accounts/AccountHealthStrip'
import { Button } from '@/components/ui/button'
import { useOpenCommandPalette } from '@/lib/command-palette-context'
import { NAV_ICON_COLORS } from '@/lib/series-colors'

// Journal/Import land here in their own phases (PRD §9 Phase 4) without
// touching the shell itself. Each item's icon carries a fixed categorical
// color (dataviz skill: identity, not rank) — the label text stays on the
// usual ink tokens regardless of active state, so color marks the section,
// not "read vs unread."
const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/trades', label: 'Trade log', icon: ListChecks },
  { to: '/import', label: 'Import', icon: Upload },
  { to: '/analytics', label: 'Edge report', icon: LineChart },
  { to: '/playbooks', label: 'Playbooks', icon: NotebookText },
  { to: '/account-health', label: 'Account health', icon: HeartPulse },
  { to: '/calculator', label: 'Position size', icon: Calculator },
].map((item, i) => ({ ...item, color: NAV_ICON_COLORS[i] }))

const COLLAPSED_KEY = 'trade-journal:sidebar-collapsed'

export function Sidebar() {
  const [collapsed, setCollapsed] = React.useState(() => localStorage.getItem(COLLAPSED_KEY) === '1')
  const openPalette = useOpenCommandPalette()

  const toggle = () => {
    setCollapsed((prev) => {
      const next = !prev
      localStorage.setItem(COLLAPSED_KEY, next ? '1' : '0')
      return next
    })
  }

  return (
    <aside
      className={cn(
        'flex h-full flex-col border-r border-hairline bg-surface transition-[width]',
        collapsed ? 'w-14' : 'w-60',
      )}
    >
      <div className="flex items-center justify-between gap-2 border-b border-hairline p-3">
        {!collapsed && <span className="truncate text-sm font-medium text-ink">Trade journal</span>}
        <Button
          variant="ghost"
          size="icon"
          onClick={toggle}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {collapsed ? <ChevronsRight className="h-4 w-4" /> : <ChevronsLeft className="h-4 w-4" />}
        </Button>
      </div>

      <div className="border-b border-hairline p-3">{!collapsed && <AccountSwitcher />}</div>

      <div className="border-b border-hairline p-2">
        <button
          onClick={openPalette}
          className={cn(
            'flex w-full items-center gap-2 rounded-md border border-hairline-strong px-2.5 py-1.5 text-xs text-ink-secondary',
            'hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
            collapsed && 'justify-center',
          )}
          aria-label="Open command palette"
        >
          <Search className="h-3.5 w-3.5 shrink-0" />
          {!collapsed && (
            <>
              <span className="flex-1 text-left">Search…</span>
              <span className="rounded border border-hairline-strong px-1 text-[10px] text-ink-muted">⌘K</span>
            </>
          )}
        </button>
      </div>

      {!collapsed && <AccountHealthStrip />}

      <nav className="flex flex-1 flex-col gap-1 p-2">
        {NAV_ITEMS.map(({ to, label, icon: Icon, color }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              cn(
                'flex items-center gap-2 rounded-md px-2.5 py-2 text-sm transition-colors',
                'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                isActive ? 'bg-elevated text-ink' : 'text-ink-secondary hover:bg-elevated hover:text-ink',
              )
            }
          >
            <Icon className={cn('h-4 w-4 shrink-0', color)} />
            {!collapsed && <span className="truncate">{label}</span>}
          </NavLink>
        ))}
      </nav>
    </aside>
  )
}
