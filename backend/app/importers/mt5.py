"""MT5 deals export adapter — PRD §4.

MT5 exports *deals*, which map cleanly to executions (one deal = one fill).
Deal history also includes non-trade rows — balance/credit/deposit
operations — which have no Symbol and must be filtered out, not imported as
zero-symbol executions.

Respects the Direction column (MT5's DEAL_ENTRY): "in" opens, "out" closes,
"in/out" reverses. In practice this doesn't need special-case handling here
— services.grouping's flip-in-one-fill logic (PRD §2.2) already derives
open/close roles generically from the signed running position, so an
in/out deal is just a normal fill to this adapter. Direction is still
recorded for validation/debugging (surfaced via raw_row on the review
screen) since a deal whose Direction disagrees with what the grouper infers
usually means a data problem worth a human looking at.

Swap accumulates meaningful cost on overnight forex holds (PRD §4) and is
folded into `fee` here pending PRD open question 2 (whether it should
reduce net_pnl directly or be tracked as a separate cost-of-carry line).

Assumed columns (MT5 terminal "Deals" report export): Time, Deal, Symbol,
Type, Direction, Volume, Price, Commission, Swap. Verify against a real
export before production use — see tradovate.py's docstring for the same
caveat.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
from decimal import Decimal, InvalidOperation

from app.importers.base import RawExecution
from app.models.enums import Side

REQUIRED_HEADERS = {"Time", "Deal", "Symbol", "Type", "Volume", "Price"}
TIMESTAMP_FORMATS = ("%Y.%m.%d %H:%M:%S", "%Y-%m-%d %H:%M:%S")
NON_TRADE_TYPES = {"balance", "credit", "deposit", "withdrawal", "correction"}


class Mt5Adapter:
    source_name = "mt5"

    @staticmethod
    def detect(headers: list[str]) -> bool:
        return REQUIRED_HEADERS.issubset(set(headers))

    @staticmethod
    def parse(content: str) -> list[RawExecution]:
        reader = csv.DictReader(io.StringIO(content))
        executions: list[RawExecution] = []
        for row in reader:
            deal_type = row.get("Type", "").strip().lower()
            if deal_type in NON_TRADE_TYPES or not row.get("Symbol", "").strip():
                continue  # balance/credit/etc — not a fill
            try:
                side = Side.BUY if deal_type.startswith("buy") else Side.SELL
                executed_at = _parse_timestamp(row["Time"].strip())
                commission = _decimal_or_zero(row.get("Commission"))
                swap = _decimal_or_zero(row.get("Swap"))
                executions.append(
                    RawExecution(
                        raw_symbol=row["Symbol"].strip(),
                        side=side,
                        quantity=Decimal(row["Volume"].strip()),
                        price=Decimal(row["Price"].strip()),
                        executed_at=executed_at,
                        fee=swap,
                        commission=commission,
                        external_id=(row.get("Deal") or "").strip() or None,
                        raw_row=row,
                    )
                )
            except (KeyError, InvalidOperation, ValueError):
                continue
        return executions


def _parse_timestamp(raw: str) -> dt.datetime:
    for fmt in TIMESTAMP_FORMATS:
        try:
            return dt.datetime.strptime(raw, fmt)
        except ValueError:
            continue
    raise ValueError(f"unrecognised timestamp format: {raw!r}")


def _decimal_or_zero(raw: str | None) -> Decimal:
    if not raw or not raw.strip():
        return Decimal(0)
    try:
        return Decimal(raw.strip())
    except InvalidOperation:
        return Decimal(0)
