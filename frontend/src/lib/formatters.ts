// PRD §6 copy rules: numbers always carry their unit (+2.4R, −$168.00), and
// negative values use a proper minus sign (U+2212), never a hyphen.
const MINUS = '−'

const CURRENCY_SYMBOLS: Record<string, string> = { USD: '$', JPY: '¥' }

function toNumber(value: string | number | null | undefined): number | null {
  if (value === null || value === undefined) return null
  const n = typeof value === 'string' ? Number(value) : value
  return Number.isNaN(n) ? null : n
}

function signPrefix(n: number, showPlus: boolean): string {
  if (n < 0) return MINUS
  if (n > 0 && showPlus) return '+'
  return ''
}

/** e.g. "+$1,000.00", "−$168.00", "$0.00" */
export function formatMoney(value: string | number | null | undefined, currency = 'USD'): string {
  const n = toNumber(value)
  if (n === null) return '—'
  const symbol = CURRENCY_SYMBOLS[currency] ?? `${currency} `
  const magnitude = Math.abs(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  return `${signPrefix(n, true)}${symbol}${magnitude}`
}

/** e.g. "+2.40R", "−1.00R" */
export function formatR(value: string | number | null | undefined): string {
  const n = toNumber(value)
  if (n === null) return '—'
  return `${signPrefix(n, true)}${Math.abs(n).toFixed(2)}R`
}

/** e.g. "62.5%" — no sign, percentages read as magnitudes, not deltas */
export function formatPercent(value: string | number | null | undefined, digits = 1): string {
  const n = toNumber(value)
  if (n === null) return '—'
  return `${(n * 100).toFixed(digits)}%`
}

/** e.g. "2", "0.1" (mini/micro lots) — trims the Numeric(20,8) storage padding */
export function formatQuantity(value: string | number | null | undefined): string {
  const n = toNumber(value)
  if (n === null) return '—'
  return n.toLocaleString('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 8 })
}

/** e.g. "20,000.00" for a price column — no sign, no currency symbol */
export function formatPrice(value: string | number | null | undefined, digits = 2): string {
  const n = toNumber(value)
  if (n === null) return '—'
  return n.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })
}

/** "19980.00000000" -> "19980" — strips the Numeric(20,8) storage padding for editable fields */
export function trimForEditing(value: string | null | undefined): string {
  if (value === null || value === undefined) return ''
  const n = Number(value)
  return Number.isNaN(n) ? '' : String(n)
}

/** e.g. "+2.0 ticks", "−1.5 ticks" — PRD §2.3 [1.1] slippage display */
export function formatTicks(value: string | number | null | undefined): string {
  const n = toNumber(value)
  if (n === null) return '—'
  return `${signPrefix(n, true)}${Math.abs(n).toFixed(1)} ticks`
}
