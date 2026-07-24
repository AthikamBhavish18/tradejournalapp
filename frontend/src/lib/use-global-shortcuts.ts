import * as React from 'react'
import { useNavigate } from 'react-router-dom'

function isTypingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false
  if (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.isContentEditable) return true
  return target.closest('[role="dialog"]') !== null
}

// PRD §8: Cmd/Ctrl+K opens the command palette from anywhere; a bare "n"
// jumps straight to logging a trade — the single most frequent action —
// without going through the palette. Both back off entirely while the user
// is typing in a field or another dialog is already open, so a trader
// journaling "no setup" never accidentally fires a shortcut mid-sentence.
export function useGlobalShortcuts({ onOpenPalette }: { onOpenPalette: () => void }) {
  const navigate = useNavigate()

  React.useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      const meta = e.metaKey || e.ctrlKey
      if (meta && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        onOpenPalette()
        return
      }
      if (meta || e.altKey || isTypingTarget(e.target)) return
      if (e.key === 'n') {
        e.preventDefault()
        navigate('/trades?new=1')
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [navigate, onOpenPalette])
}
