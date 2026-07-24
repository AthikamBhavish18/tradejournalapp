import * as React from 'react'

const CommandPaletteContext = React.createContext<(() => void) | null>(null)

export function CommandPaletteProvider({ open, children }: { open: () => void; children: React.ReactNode }) {
  return <CommandPaletteContext.Provider value={open}>{children}</CommandPaletteContext.Provider>
}

// Sidebar's palette trigger button lives outside AppShell's own JSX tree
// slot, so it reaches the shared open() through context rather than prop
// drilling through the route Outlet.
export function useOpenCommandPalette(): () => void {
  const open = React.useContext(CommandPaletteContext)
  if (!open) throw new Error('useOpenCommandPalette must be used within CommandPaletteProvider')
  return open
}
