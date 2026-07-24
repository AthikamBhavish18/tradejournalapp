import { formatInTimeZone } from 'date-fns-tz'

// The whole session/trading-day model (PRD §2.6) is defined in exchange
// local time, so times are always displayed in ET regardless of the
// viewer's browser timezone — a trader wants to see "9:35 AM ET", not
// whatever timezone their laptop happens to be set to.
const EXCHANGE_TZ = 'America/New_York'

// The API contract is UTC timestamptz (PRD §2.6), but a datetime string with
// no 'Z'/offset suffix is parsed by `new Date()` as browser-local time, not
// UTC — silently wrong for any viewer not in UTC themselves. Force the read.
function toUtcDate(iso: string): Date {
  const hasOffset = /Z$|[+-]\d{2}:?\d{2}$/.test(iso)
  return new Date(hasOffset ? iso : `${iso}Z`)
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  return `${formatInTimeZone(toUtcDate(iso), EXCHANGE_TZ, 'MMM d, yyyy h:mm a')} ET`
}

export function formatTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  return `${formatInTimeZone(toUtcDate(iso), EXCHANGE_TZ, 'h:mm a')} ET`
}

export function formatSessionDate(dateStr: string | null | undefined): string {
  if (!dateStr) return '—'
  // session_date is a plain date (no time component) — parse as local, not UTC-shifted
  const [year, month, day] = dateStr.split('-').map(Number)
  return new Date(year, month - 1, day).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

export function formatHoldTime(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return '—'
  if (seconds < 60) return `${seconds}s`
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) return `${minutes}m`
  const hours = Math.floor(minutes / 60)
  const remMinutes = minutes % 60
  if (hours < 24) return remMinutes ? `${hours}h ${remMinutes}m` : `${hours}h`
  const days = Math.floor(hours / 24)
  const remHours = hours % 24
  return remHours ? `${days}d ${remHours}h` : `${days}d`
}

const SESSION_LABELS: Record<string, string> = {
  asia: 'Asia',
  london: 'London',
  london_ny_overlap: 'London/NY overlap',
  ny_am: 'NY AM',
  ny_pm: 'NY PM',
}

export function formatSessionLabel(session: string | null | undefined): string {
  if (!session) return '—'
  return SESSION_LABELS[session] ?? session
}
