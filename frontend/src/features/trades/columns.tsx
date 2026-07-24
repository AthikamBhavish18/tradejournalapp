import { createColumnHelper } from '@tanstack/react-table'
import type { Trade } from '@/features/trades/api'
import { Badge } from '@/components/ui/badge'
import { formatMoney, formatPrice, formatQuantity, formatR } from '@/lib/formatters'
import { formatDateTime, formatHoldTime, formatSessionLabel } from '@/lib/dates'
import { cn } from '@/lib/cn'
import { SESSION_DOT } from '@/lib/series-colors'

const columnHelper = createColumnHelper<Trade>()

function PnlCell({ trade, useR }: { trade: Trade; useR: boolean }) {
  const value = useR ? trade.r_multiple : trade.pnl_account
  const text = useR ? formatR(value) : formatMoney(value)
  if (value === null) return <span className="text-ink-muted">{text}</span>
  const n = Number(value)
  return <span className={cn('font-price tabular-nums', n > 0 ? 'text-win' : n < 0 ? 'text-loss' : 'text-ink')}>{text}</span>
}

// Explicit pixel widths (TanStack Table's column-sizing API) rather than an
// even flex split — a virtualized table needs header and body cells to agree
// on width pixel-for-pixel, and equal-flex columns squeezed too thin was
// producing garbled, mid-word-clipped cells instead of a clean ellipsis.
export function buildColumns(useR: boolean) {
  return [
    columnHelper.accessor('root_symbol', {
      header: 'Symbol',
      size: 90,
      cell: (info) => <span className="font-medium text-ink">{info.getValue()}</span>,
    }),
    columnHelper.accessor('direction', {
      header: 'Side',
      size: 80,
      cell: (info) => (
        <Badge variant={info.getValue() === 1 ? 'win' : 'loss'}>{info.getValue() === 1 ? 'Long' : 'Short'}</Badge>
      ),
    }),
    columnHelper.accessor('status', {
      header: 'Status',
      size: 90,
      cell: (info) => {
        const status = info.getValue()
        return (
          <Badge variant={status === 'voided' ? 'muted' : status === 'open' ? 'accent' : 'neutral'}>{status}</Badge>
        )
      },
    }),
    columnHelper.accessor('session', {
      header: 'Session',
      size: 130,
      cell: (info) => {
        const session = info.getValue()
        return (
          <span className="flex items-center gap-1.5 text-ink-secondary">
            {session && <span className={cn('h-1.5 w-1.5 shrink-0 rounded-full', SESSION_DOT[session] ?? 'bg-ink-muted')} />}
            {formatSessionLabel(session)}
          </span>
        )
      },
    }),
    columnHelper.accessor('opened_at', {
      header: 'Opened',
      size: 190,
      cell: (info) => <span className="tabular-nums text-ink-secondary">{formatDateTime(info.getValue())}</span>,
    }),
    columnHelper.accessor('max_quantity', {
      header: 'Qty',
      size: 80,
      cell: (info) => <span className="font-price tabular-nums block text-right">{formatQuantity(info.getValue())}</span>,
    }),
    columnHelper.accessor('avg_entry', {
      header: 'Entry',
      size: 110,
      cell: (info) => <span className="font-price tabular-nums block text-right">{formatPrice(info.getValue())}</span>,
    }),
    columnHelper.accessor('avg_exit', {
      header: 'Exit',
      size: 110,
      cell: (info) => <span className="font-price tabular-nums block text-right">{formatPrice(info.getValue())}</span>,
    }),
    columnHelper.accessor('hold_seconds', {
      header: 'Hold',
      size: 90,
      cell: (info) => <span className="tabular-nums text-ink-secondary">{formatHoldTime(info.getValue())}</span>,
    }),
    columnHelper.display({
      id: 'pnl',
      header: useR ? 'R' : 'P&L',
      size: 110,
      cell: (info) => <PnlCell trade={info.row.original} useR={useR} />,
    }),
  ]
}
