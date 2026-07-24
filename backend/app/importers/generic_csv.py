"""Generic user-mapped CSV adapter — PRD §4, the fallback.

Every named adapter (tradovate.py, ninjatrader.py, mt5.py) auto-detects its
own column headers. This one can't — there's no fixed schema to sniff — so
it never volunteers itself via `detect()` and instead needs the user to map
their columns to our fields explicitly (a settings-screen concern; this
module just implements the parse side once a mapping exists).

Timestamp parsing is intentionally permissive (a handful of common formats)
since a hand-exported CSV from an unknown broker could be in almost
anything; unparseable rows are skipped, same as the named adapters, and
surface as a row_count/imported_count gap on the review screen.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from app.importers.base import RawExecution
from app.models.enums import Side

TIMESTAMP_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%m/%d/%Y %H:%M:%S",
    "%Y.%m.%d %H:%M:%S",
    "%m/%d/%Y %I:%M:%S %p",
)


@dataclass(frozen=True)
class ColumnMapping:
    """Maps our required/optional RawExecution fields to the user's own
    column headers, gathered via a column-mapping step in the UI."""

    symbol: str
    side: str
    quantity: str
    price: str
    timestamp: str
    external_id: str | None = None
    fee: str | None = None
    commission: str | None = None


class GenericCsvAdapter:
    source_name = "generic_csv"

    @staticmethod
    def detect(headers: list[str]) -> bool:
        return False  # never auto-selected — always an explicit user choice

    @staticmethod
    def parse_with_mapping(content: str, mapping: ColumnMapping) -> list[RawExecution]:
        reader = csv.DictReader(io.StringIO(content))
        executions: list[RawExecution] = []
        for row in reader:
            try:
                side_raw = row[mapping.side].strip().upper()
                side = Side.BUY if side_raw.startswith("B") or side_raw.startswith("L") else Side.SELL
                executed_at = _parse_timestamp(row[mapping.timestamp].strip())
                executions.append(
                    RawExecution(
                        raw_symbol=row[mapping.symbol].strip(),
                        side=side,
                        quantity=Decimal(row[mapping.quantity].strip()),
                        price=Decimal(row[mapping.price].strip()),
                        executed_at=executed_at,
                        fee=_decimal_or_zero(row.get(mapping.fee) if mapping.fee else None),
                        commission=_decimal_or_zero(row.get(mapping.commission) if mapping.commission else None),
                        external_id=(row.get(mapping.external_id) or "").strip() if mapping.external_id else None,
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
