import * as React from 'react'
import { useNavigate } from 'react-router-dom'
import { flexRender, getCoreRowModel, useReactTable } from '@tanstack/react-table'
import { useVirtualizer } from '@tanstack/react-virtual'
import { buildColumns } from '@/features/trades/columns'
import type { Trade } from '@/features/trades/api'
import { cn } from '@/lib/cn'

const ROW_HEIGHT = { comfortable: 44, compact: 32 } as const

// A real <table> fights the virtualizer's absolute-positioned rows (browsers
// recompute table layout per row rather than respecting explicit widths), so
// this is a div grid with ARIA table roles instead — each column gets a
// pixel width from TanStack Table's sizing API, shared by header and body.
export function TradeTable({
  trades,
  useR,
  density,
}: {
  trades: Trade[]
  useR: boolean
  density: 'comfortable' | 'compact'
}) {
  const navigate = useNavigate()
  const columns = React.useMemo(() => buildColumns(useR), [useR])

  const table = useReactTable({
    data: trades,
    columns,
    getCoreRowModel: getCoreRowModel(),
    columnResizeMode: 'onChange',
  })

  const rows = table.getRowModel().rows
  const totalWidth = table.getTotalSize()
  const parentRef = React.useRef<HTMLDivElement>(null)
  const rowHeight = ROW_HEIGHT[density]

  const virtualizer = useVirtualizer({
    count: rows.length,
    getScrollElement: () => parentRef.current,
    estimateSize: () => rowHeight,
    overscan: 12,
  })

  return (
    <div
      ref={parentRef}
      role="table"
      className="max-h-[calc(100vh-220px)] overflow-auto rounded-lg border border-hairline"
    >
      <div role="rowgroup" className="sticky top-0 z-10 bg-surface" style={{ minWidth: totalWidth }}>
        {table.getHeaderGroups().map((headerGroup) => (
          <div key={headerGroup.id} role="row" className="flex border-b border-hairline">
            {headerGroup.headers.map((header) => (
              <div
                key={header.id}
                role="columnheader"
                style={{ width: header.getSize() }}
                className="shrink-0 px-3 py-2 text-left text-xs font-medium uppercase tracking-wide text-ink-muted"
              >
                {flexRender(header.column.columnDef.header, header.getContext())}
              </div>
            ))}
          </div>
        ))}
      </div>
      <div role="rowgroup" style={{ height: virtualizer.getTotalSize(), minWidth: totalWidth, position: 'relative' }}>
        {virtualizer.getVirtualItems().map((virtualRow) => {
          const row = rows[virtualRow.index]
          return (
            <div
              key={row.id}
              role="row"
              tabIndex={0}
              onClick={() => navigate(`/trades/${row.original.id}`)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') navigate(`/trades/${row.original.id}`)
              }}
              className={cn(
                'absolute left-0 top-0 flex w-full cursor-pointer border-b border-hairline',
                'hover:bg-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
              )}
              style={{ height: rowHeight, transform: `translateY(${virtualRow.start}px)` }}
            >
              {row.getVisibleCells().map((cell) => (
                <div
                  key={cell.id}
                  role="cell"
                  style={{ width: cell.column.getSize() }}
                  className="flex shrink-0 items-center overflow-hidden text-ellipsis whitespace-nowrap px-3"
                >
                  {flexRender(cell.column.columnDef.cell, cell.getContext())}
                </div>
              ))}
            </div>
          )
        })}
      </div>
    </div>
  )
}
