"""Source string -> adapter, and header-sniffing auto-detect — PRD §4."""

from __future__ import annotations

from app.importers.base import ImporterAdapter
from app.importers.mt5 import Mt5Adapter
from app.importers.ninjatrader import NinjaTraderAdapter
from app.importers.tradovate import TradovateAdapter
from app.importers.tradovate_performance import TradovatePerformanceAdapter

# generic_csv is deliberately excluded — it never auto-detects (PRD §4) and
# is only reachable via an explicit user column-mapping step, not this registry.
ADAPTERS: list[type[ImporterAdapter]] = [
    TradovateAdapter, TradovatePerformanceAdapter, NinjaTraderAdapter, Mt5Adapter,
]  # type: ignore[list-item]

_BY_SOURCE_NAME: dict[str, type[ImporterAdapter]] = {a.source_name: a for a in ADAPTERS}  # type: ignore[misc]


def get_adapter(source_name: str) -> type[ImporterAdapter] | None:
    return _BY_SOURCE_NAME.get(source_name)


def detect_adapter(headers: list[str]) -> type[ImporterAdapter] | None:
    """Returns the first adapter that claims these headers, or None if
    nothing matches (PRD §4: user selects a source manually in that case,
    typically falling back to generic_csv's column-mapping flow)."""
    for adapter in ADAPTERS:
        if adapter.detect(headers):
            return adapter
    return None
