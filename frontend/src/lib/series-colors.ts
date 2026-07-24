// Fixed categorical color assignments (dataviz skill: "assign categorical
// hues in fixed order, never cycled" — a filter/reorder must never repaint
// a survivor). Each domain gets its own fixed slice of the 8-slot palette
// (tokens.css --series-1..8) so two unrelated identities never collide by
// accident. Purely for visual identity — win/loss and mistake severity
// stay on --win/--loss, which these never touch.
//
// Class names are spelled out in full (never `text-${slot}`): Tailwind v4's
// JIT scanner only picks up utilities that appear as complete literal
// strings in source — a template-interpolated class silently never
// generates its CSS.

export const NAV_ICON_COLORS = [
  'text-series-1', // Dashboard
  'text-series-2', // Trade log
  'text-series-3', // Import
  'text-series-4', // Edge report
  'text-series-5', // Playbooks
  'text-series-6', // Account health
  'text-series-7', // Position size
] as const

export const ACCOUNT_KIND_DOT: Record<string, string> = {
  eval: 'bg-series-1',
  funded: 'bg-series-2',
  live: 'bg-series-3',
  demo: 'bg-series-4',
}

export const SESSION_DOT: Record<string, string> = {
  asia: 'bg-series-1',
  london: 'bg-series-2',
  london_ny_overlap: 'bg-series-3',
  ny_am: 'bg-series-4',
  ny_pm: 'bg-series-5',
}

export const STAT_TILE_ICON_COLORS = {
  netR: 'text-series-1',
  winRate: 'text-series-3',
  expectancy: 'text-series-4',
  profitFactor: 'text-series-5',
  trades: 'text-series-7',
} as const
