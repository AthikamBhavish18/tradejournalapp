import * as React from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, Upload } from 'lucide-react'
import { useAccounts } from '@/lib/account-context'
import { usePreviewImport, useCommitImport } from '@/features/imports/api'
import type { ImportPreview, ImportResult } from '@/features/imports/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Badge } from '@/components/ui/badge'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { formatDateTime, formatSessionDate } from '@/lib/dates'
import { formatPrice, formatQuantity } from '@/lib/formatters'

// PRD §4: "Always show a review screen before committing... never silently
// import." The preview response the user is looking at *is* the commit
// payload — clicking Confirm posts the same rows straight back, and the
// server re-validates duplicates/unrecognised symbols against current DB
// state rather than trusting what the client saw a moment ago.
const SOURCES = [
  { value: 'auto', label: 'Auto-detect from headers' },
  { value: 'tradovate', label: 'Tradovate (Fills export)' },
  { value: 'tradovate_performance', label: 'Tradovate (Performance export)' },
  { value: 'ninjatrader', label: 'NinjaTrader' },
  { value: 'mt5', label: 'MetaTrader 5' },
]

function rowStatus(row: ImportPreview['rows'][number]): { label: string; variant: 'accent' | 'muted' | 'loss' } {
  if (row.is_unrecognized_symbol) return { label: 'Unrecognized symbol', variant: 'loss' }
  if (row.is_duplicate) return { label: 'Duplicate', variant: 'muted' }
  return { label: 'New', variant: 'accent' }
}

function errorMessage(error: unknown, fallback: string): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail
  return typeof detail === 'string' ? detail : fallback
}

export function ImportPage() {
  const { selectedAccountId, selectedAccount } = useAccounts()
  const [file, setFile] = React.useState<File | null>(null)
  const [source, setSource] = React.useState('auto')
  const [sourceTimezone, setSourceTimezone] = React.useState('America/New_York')
  const [preview, setPreview] = React.useState<ImportPreview | null>(null)
  const [result, setResult] = React.useState<ImportResult | null>(null)
  const fileInputRef = React.useRef<HTMLInputElement>(null)

  const previewImport = usePreviewImport()
  const commitImport = useCommitImport()

  if (!selectedAccountId) {
    return <p className="text-sm text-ink-secondary">Create an account to import trade history.</p>
  }

  function reset() {
    setFile(null)
    setPreview(null)
    setResult(null)
    previewImport.reset()
    commitImport.reset()
    if (fileInputRef.current) fileInputRef.current.value = ''
  }

  function handlePreview() {
    if (!file || !selectedAccountId) return
    previewImport.mutate(
      { accountId: selectedAccountId, source: source === 'auto' ? null : source, sourceTimezone, file },
      { onSuccess: setPreview },
    )
  }

  function handleConfirm() {
    if (!preview || !selectedAccountId) return
    commitImport.mutate(
      { accountId: selectedAccountId, source: preview.source, filename: preview.filename, rows: preview.rows },
      { onSuccess: setResult },
    )
  }

  const importableCount = preview?.rows.filter((r) => !r.is_duplicate && !r.is_unrecognized_symbol).length ?? 0

  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-medium text-ink">Import</h1>
        <p className="text-xs text-ink-secondary">{selectedAccount?.name}</p>
      </div>

      {result ? (
        <div className="flex flex-col gap-4 rounded-lg border border-hairline bg-surface p-6">
          <h2 className="text-sm font-medium text-ink">Import complete</h2>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            <div className="flex flex-col gap-1 rounded-lg border border-hairline p-3">
              <span className="text-xs text-ink-muted">Imported</span>
              <span className="font-price text-lg tabular-nums text-win">{result.imported_count}</span>
            </div>
            <div className="flex flex-col gap-1 rounded-lg border border-hairline p-3">
              <span className="text-xs text-ink-muted">Skipped</span>
              <span className="font-price text-lg tabular-nums text-ink-secondary">{result.skipped_count}</span>
            </div>
          </div>
          <div className="flex gap-2">
            <Button onClick={reset}>Import another file</Button>
            <Link to="/trades">
              <Button variant="outline">View trade log</Button>
            </Link>
          </div>
        </div>
      ) : preview ? (
        <div className="flex flex-col gap-4">
          <div className="rounded-lg border border-hairline bg-surface p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-medium text-ink">{preview.filename}</h2>
                <p className="text-xs text-ink-secondary">
                  {preview.row_count} rows detected · source: {preview.source}
                  {preview.date_range && (
                    <> · {formatSessionDate(preview.date_range[0])} – {formatSessionDate(preview.date_range[1])}</>
                  )}
                </p>
              </div>
              <div className="flex items-center gap-4 text-xs text-ink-secondary">
                <span>
                  <span className="font-price tabular-nums text-win">{importableCount}</span> new
                </span>
                <span>
                  <span className="font-price tabular-nums text-ink-muted">{preview.duplicate_count}</span> duplicate
                </span>
                {preview.unrecognized_symbols.length > 0 && (
                  <span>
                    <span className="font-price tabular-nums text-loss">
                      {preview.rows.filter((r) => r.is_unrecognized_symbol).length}
                    </span>{' '}
                    unrecognized
                  </span>
                )}
              </div>
            </div>

            {preview.unrecognized_symbols.length > 0 && (
              <div className="mt-3 flex items-start gap-2 rounded-md border border-loss/20 bg-loss/5 p-3 text-xs text-loss">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span>
                  Not in the instrument reference table, so these rows will be skipped: {preview.unrecognized_symbols.join(', ')}
                </span>
              </div>
            )}
          </div>

          <div className="max-h-[28rem] overflow-y-auto rounded-lg border border-hairline bg-surface">
            <table className="w-full text-sm">
              <thead className="sticky top-0 bg-surface">
                <tr className="border-b border-hairline text-left text-xs uppercase tracking-wide text-ink-muted">
                  <th className="px-4 py-2">Symbol</th>
                  <th className="px-4 py-2">Side</th>
                  <th className="px-4 py-2 text-right">Qty</th>
                  <th className="px-4 py-2 text-right">Price</th>
                  <th className="px-4 py-2">Time</th>
                  <th className="px-4 py-2">Status</th>
                </tr>
              </thead>
              <tbody>
                {preview.rows.map((row) => {
                  const status = rowStatus(row)
                  return (
                    <tr key={row.row_index} className="border-b border-hairline last:border-0">
                      <td className="px-4 py-1.5 text-ink">{row.raw_symbol}</td>
                      <td className="px-4 py-1.5">
                        <Badge variant={row.side === 'buy' ? 'win' : 'loss'}>{row.side}</Badge>
                      </td>
                      <td className="px-4 py-1.5 text-right font-price tabular-nums">{formatQuantity(row.quantity)}</td>
                      <td className="px-4 py-1.5 text-right font-price tabular-nums">{formatPrice(row.price)}</td>
                      <td className="px-4 py-1.5 text-ink-secondary">{formatDateTime(row.executed_at)}</td>
                      <td className="px-4 py-1.5">
                        <Badge variant={status.variant}>{status.label}</Badge>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>

          {commitImport.isError && (
            <p className="text-xs text-loss">{errorMessage(commitImport.error, 'Import failed — try again.')}</p>
          )}

          <div className="flex gap-2">
            <Button onClick={handleConfirm} disabled={commitImport.isPending || importableCount === 0}>
              {commitImport.isPending ? 'Importing…' : `Confirm import — ${importableCount} new fills`}
            </Button>
            <Button variant="outline" onClick={reset} disabled={commitImport.isPending}>
              Cancel
            </Button>
          </div>
        </div>
      ) : (
        <div className="flex flex-col gap-4 rounded-lg border border-hairline bg-surface p-6">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="import-file">Broker export (CSV)</Label>
            <input
              id="import-file"
              ref={fileInputRef}
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="w-full rounded-md border border-dashed border-hairline-strong bg-elevated px-3 py-6 text-sm text-ink-secondary file:mr-3 file:rounded-md file:border-0 file:bg-accent file:px-3 file:py-1.5 file:text-sm file:text-canvas hover:file:bg-accent/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="import-source">Source</Label>
              <Select value={source} onValueChange={setSource}>
                <SelectTrigger id="import-source">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {SOURCES.map((s) => (
                    <SelectItem key={s.value} value={s.value}>
                      {s.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="import-tz">Timestamp timezone</Label>
              <Input
                id="import-tz"
                value={sourceTimezone}
                onChange={(e) => setSourceTimezone(e.target.value)}
                placeholder="America/New_York"
              />
            </div>
          </div>

          {previewImport.isError && (
            <p className="text-xs text-loss">{errorMessage(previewImport.error, 'Could not read that file — check the source and try again.')}</p>
          )}

          <Button onClick={handlePreview} disabled={!file || previewImport.isPending} className="self-start">
            <Upload className="h-4 w-4" />
            {previewImport.isPending ? 'Reading file…' : 'Preview import'}
          </Button>
        </div>
      )}
    </div>
  )
}
