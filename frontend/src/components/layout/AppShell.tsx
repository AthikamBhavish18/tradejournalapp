import * as React from 'react'
import { Outlet } from 'react-router-dom'
import { Sidebar } from '@/components/layout/Sidebar'
import { CommandPalette } from '@/components/layout/CommandPalette'
import { useGlobalShortcuts } from '@/lib/use-global-shortcuts'
import { CommandPaletteProvider } from '@/lib/command-palette-context'

export function AppShell() {
  const [paletteOpen, setPaletteOpen] = React.useState(false)
  const openPalette = React.useCallback(() => setPaletteOpen(true), [])
  useGlobalShortcuts({ onOpenPalette: openPalette })

  return (
    <CommandPaletteProvider open={openPalette}>
      <div className="flex h-screen bg-canvas text-ink">
        <Sidebar />
        <main className="flex-1 overflow-y-auto">
          <div className="mx-auto max-w-content px-6 py-6">
            <Outlet />
          </div>
        </main>
        <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} />
      </div>
    </CommandPaletteProvider>
  )
}
