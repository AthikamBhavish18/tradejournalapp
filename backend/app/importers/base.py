"""Importer adapter contract — PRD §4.

Every adapter normalises its source's export format to the same
`RawExecution` shape. Adapters are pure and DB-free by design, same
discipline as services/grouping.py: `detect`/`parse` take plain text in and
hand back plain dataclasses, with no instrument lookup, no symbol parsing,
no persistence. That happens one layer up, in services/import_pipeline.py,
which is where DB-dependent normalisation (root/contract symbol resolution
against the instrument table, timezone localisation, dedup) belongs.

An adapter never raises on a single bad row — a broken row is data, not a
bug. Return it as a `RawExecution` with whatever it could parse and let the
pipeline's validation stage flag it for the review screen (PRD §4: "Always
show a review screen... Never silently import"). Only raise for
structurally unparseable input (e.g. not CSV at all).
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Protocol, runtime_checkable

from app.models.enums import Side


@dataclass
class RawExecution:
    """One fill as reported by a broker export, before symbol resolution or
    timezone localisation — both are DB/config-dependent and happen in the
    pipeline layer, not here."""

    raw_symbol: str
    side: Side
    quantity: Decimal
    price: Decimal
    executed_at: dt.datetime  # naive if the source doesn't report a timezone
    # [1.1] PRD §4 MT5 note + open question 2: swap has no dedicated schema
    # column yet (deferred), so mt5.py folds it in here — captured and
    # reducing net_pnl rather than silently dropped, pending that decision.
    fee: Decimal = Decimal(0)
    commission: Decimal = Decimal(0)
    external_id: str | None = None
    raw_row: dict[str, str] = field(default_factory=dict)  # for the review screen / error_log


@runtime_checkable
class ImporterAdapter(Protocol):
    source_name: str

    @staticmethod
    def detect(headers: list[str]) -> bool:
        """Sniffs whether this adapter can handle a file with these column headers."""
        ...

    @staticmethod
    def parse(content: str) -> list[RawExecution]:
        """Parses raw CSV text into normalised (but not yet DB-resolved) executions."""
        ...
