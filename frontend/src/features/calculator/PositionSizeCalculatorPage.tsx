import * as React from 'react'
import { Calculator } from 'lucide-react'
import { useAccounts } from '@/lib/account-context'
import { useAccountStats, useInstruments } from '@/features/trades/api'
import { calculatePositionSize } from '@/lib/position-sizing'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { formatMoney, formatPrice, formatQuantity } from '@/lib/formatters'

const QTY_UNIT_LABEL: Record<string, string> = { contract: 'contracts', lot: 'lots' }

// formatPrice's 2-decimal default is fine for an index future (NQ ticks in
// 0.25) but silently rounds away the whole move on a forex pair (EURUSD
// ticks in 0.00001) — a 0.005 stop distance would otherwise display as
// "0.01". Deriving digits from the instrument's own tick size keeps the
// distance shown exactly as precise as the instrument actually trades.
function decimalsFromTickSize(tickSize: string): number {
  const [, fraction] = tickSize.split('.')
  return fraction ? fraction.replace(/0+$/, '').length || 0 : 0
}

// PRD-adjacent feature: a pre-trade position-size calculator. Risk $ and
// risk % stay in sync against the account's *current* equity (starting
// balance + net P&L to date, not just the opening balance) — sizing off a
// stale balance is exactly the kind of drift that quietly changes a
// trader's real risk over time without them noticing.
export function PositionSizeCalculatorPage() {
  const { selectedAccountId, selectedAccount } = useAccounts()
  const { data: stats } = useAccountStats(selectedAccountId)
  const { data: instruments } = useInstruments()

  const [instrumentId, setInstrumentId] = React.useState('')
  const [riskDollars, setRiskDollars] = React.useState('')
  const [riskPercent, setRiskPercent] = React.useState('')
  const [entryPrice, setEntryPrice] = React.useState('')
  const [stopPrice, setStopPrice] = React.useState('')

  const currentEquity =
    selectedAccount && stats ? Number(selectedAccount.starting_balance) + Number(stats.net_pnl) : null

  function handleRiskDollarsChange(value: string) {
    setRiskDollars(value)
    if (currentEquity && currentEquity > 0 && value !== '') {
      setRiskPercent(((Number(value) / currentEquity) * 100).toFixed(2))
    } else if (value === '') {
      setRiskPercent('')
    }
  }

  function handleRiskPercentChange(value: string) {
    setRiskPercent(value)
    if (currentEquity && currentEquity > 0 && value !== '') {
      setRiskDollars(((Number(value) / 100) * currentEquity).toFixed(2))
    } else if (value === '') {
      setRiskDollars('')
    }
  }

  if (!selectedAccountId) {
    return <p className="text-sm text-ink-secondary">Create an account to use the position-size calculator.</p>
  }

  const instrument = instruments?.find((i) => i.id === Number(instrumentId))
  const entry = Number(entryPrice)
  const stop = Number(stopPrice)
  const risk = Number(riskDollars)

  const result =
    instrument && riskDollars !== '' && entryPrice !== '' && stopPrice !== ''
      ? calculatePositionSize({
          riskAmount: risk,
          entryPrice: entry,
          stopPrice: stop,
          pointValue: Number(instrument.point_value),
          qtyUnit: instrument.qty_unit,
        })
      : null

  const showEqualPricesError = instrument && entryPrice !== '' && stopPrice !== '' && entry === stop
  const unitLabel = instrument ? (QTY_UNIT_LABEL[instrument.qty_unit] ?? instrument.qty_unit) : 'units'
  const tickCount =
    result && instrument ? result.priceDistance / Number(instrument.tick_size) : null

  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-medium text-ink">Position size calculator</h1>
        <p className="text-xs text-ink-secondary">{selectedAccount?.name}</p>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="flex flex-col gap-3 rounded-lg border border-hairline bg-surface p-4">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="calc-pair">Pair / symbol</Label>
            <Select value={instrumentId} onValueChange={setInstrumentId}>
              <SelectTrigger id="calc-pair">
                <SelectValue placeholder="Select symbol" />
              </SelectTrigger>
              <SelectContent>
                {instruments?.map((i) => (
                  <SelectItem key={i.id} value={String(i.id)}>
                    {i.root_symbol} — {i.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="calc-risk-dollars">Risk ($)</Label>
              <Input
                id="calc-risk-dollars"
                numeric
                inputMode="decimal"
                value={riskDollars}
                onChange={(e) => handleRiskDollarsChange(e.target.value)}
                placeholder="500.00"
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="calc-risk-percent">Risk (%)</Label>
              <Input
                id="calc-risk-percent"
                numeric
                inputMode="decimal"
                value={riskPercent}
                onChange={(e) => handleRiskPercentChange(e.target.value)}
                placeholder="1.00"
                disabled={!currentEquity}
              />
            </div>
          </div>
          {currentEquity !== null && (
            <span className="text-xs text-ink-muted">
              Against current equity {formatMoney(currentEquity, selectedAccount?.currency)}
            </span>
          )}

          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="calc-entry">Entry price</Label>
              <Input
                id="calc-entry"
                numeric
                inputMode="decimal"
                value={entryPrice}
                onChange={(e) => setEntryPrice(e.target.value)}
                placeholder="0.00"
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="calc-stop">Stop price</Label>
              <Input
                id="calc-stop"
                numeric
                inputMode="decimal"
                value={stopPrice}
                onChange={(e) => setStopPrice(e.target.value)}
                placeholder="0.00"
              />
            </div>
          </div>
          {showEqualPricesError && <p className="text-xs text-loss">Entry and stop can't be the same price.</p>}
        </div>

        <div className="flex flex-col items-center justify-center gap-3 rounded-lg border border-hairline bg-surface p-6">
          {!instrument || !result ? (
            <div className="flex flex-col items-center gap-2 text-center text-sm text-ink-secondary">
              <Calculator className="h-6 w-6 text-ink-muted" />
              Pick a symbol and fill in risk, entry, and stop to see the size.
            </div>
          ) : (
            <>
              <span className="text-xs text-ink-muted">Position size</span>
              <span className="font-price text-4xl tabular-nums text-ink">
                {formatQuantity(result.quantity)} <span className="text-lg text-ink-secondary">{unitLabel}</span>
              </span>

              {result.quantity === 0 ? (
                <p className="max-w-xs text-center text-xs text-loss">
                  Risk is too small for even one {instrument.qty_unit} at this stop distance — widen the risk or
                  tighten the stop.
                </p>
              ) : (
                <div className="mt-2 grid w-full grid-cols-2 gap-3 border-t border-hairline pt-3 text-sm">
                  <div className="flex flex-col gap-0.5">
                    <span className="text-xs text-ink-muted">Actual risk</span>
                    <span className="font-price tabular-nums text-ink">
                      {formatMoney(result.actualRisk, selectedAccount?.currency)}
                    </span>
                  </div>
                  <div className="flex flex-col gap-0.5">
                    <span className="text-xs text-ink-muted">Risk per {instrument.qty_unit}</span>
                    <span className="font-price tabular-nums text-ink">
                      {formatMoney(result.riskPerUnit, selectedAccount?.currency)}
                    </span>
                  </div>
                  <div className="flex flex-col gap-0.5">
                    <span className="text-xs text-ink-muted">Stop distance</span>
                    <span className="font-price tabular-nums text-ink">
                      {formatPrice(result.priceDistance, decimalsFromTickSize(instrument.tick_size))}
                    </span>
                  </div>
                  <div className="flex flex-col gap-0.5">
                    <span className="text-xs text-ink-muted">Stop distance (ticks)</span>
                    <span className="font-price tabular-nums text-ink">
                      {tickCount !== null ? formatQuantity(tickCount) : '—'}
                    </span>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
