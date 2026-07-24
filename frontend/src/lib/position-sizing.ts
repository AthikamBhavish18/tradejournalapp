// Position-size ("lot size") calculator. Pure and DB-free — every input
// (point value, current equity) is already loaded client-side, so this
// never needs a network round trip, but the math itself mirrors the
// backend's own risk formula (backend/app/services/pnl.py
// compute_risk_per_unit: |entry - stop| * point_value) run in reverse:
// solved for quantity instead of validated against a recorded quantity.
export interface PositionSizeInput {
  riskAmount: number
  entryPrice: number
  stopPrice: number
  pointValue: number
  qtyUnit: string // 'contract' (futures) or 'lot' (forex) — sets the rounding increment
}

export interface PositionSizeResult {
  priceDistance: number
  riskPerUnit: number
  rawQuantity: number
  quantity: number
  actualRisk: number
}

/** Returns null when the inputs can't produce a real position (equal
 * entry/stop, non-positive risk or point value) rather than dividing by
 * zero or handing back a nonsensical quantity. */
export function calculatePositionSize(input: PositionSizeInput): PositionSizeResult | null {
  const { riskAmount, entryPrice, stopPrice, pointValue, qtyUnit } = input
  const priceDistance = Math.abs(entryPrice - stopPrice)
  if (!(priceDistance > 0) || !(pointValue > 0) || !(riskAmount > 0)) return null

  const riskPerUnit = priceDistance * pointValue
  const rawQuantity = riskAmount / riskPerUnit

  // Contracts can't be fractional; forex lots commonly trade down to a
  // 0.01 (micro-lot) increment. Always round DOWN — rounding up would
  // silently risk more than the trader asked for, the one thing this
  // calculator exists to prevent. EPSILON nudges genuine boundary values
  // (e.g. exactly 0.40) past the floating-point noise that floating-point
  // subtraction/division leaves behind (1.1 - 1.095 !== 0.005 in IEEE 754),
  // without affecting real fractional remainders, which are many orders of
  // magnitude larger than this.
  const EPSILON = 1e-9
  const quantity = qtyUnit === 'lot' ? Math.floor(rawQuantity * 100 + EPSILON) / 100 : Math.floor(rawQuantity + EPSILON)

  return { priceDistance, riskPerUnit, rawQuantity, quantity, actualRisk: quantity * riskPerUnit }
}
