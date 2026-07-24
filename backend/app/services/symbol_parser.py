"""Contract symbol parsing — PRD §2.4.

Pure, DB-free by the same discipline as grouping.py/pnl.py/session.py: this
is data-integrity-critical (a misparsed rollover symbol shatters a root's
statistics into unrelated buckets, or worse, silently mixes two different
instruments' fills into one trade) and needs to be exhaustively testable
without a database in the loop.

Brokers report the same contract in incompatible formats — NQH26, NQ 03-26,
NQH2026, NQ MAR26 — across the three import sources this app supports.
Forex has no contract month at all; contract_symbol == root_symbol there.

Only known root symbols are ever accepted as a match (PRD's seed instrument
table, passed in by the caller) — an unconstrained pattern would happily
"match" garbage. Longer roots are tried before shorter ones so "MGC" doesn't
get shadowed by "GC" (MGCZ25 must resolve to root MGC, not a nonsensical
split). Anything that doesn't resolve raises SymbolParseError so the caller
can route the row to the import review queue instead of failing the batch.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

MONTH_CODES = "FGHJKMNQUVXZ"  # index 0 = Jan ... index 11 = Dec
MONTH_CODE_BY_NUMBER = {i + 1: code for i, code in enumerate(MONTH_CODES)}
MONTH_NAME_TO_NUMBER = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}


class SymbolParseError(ValueError):
    """Raised when a raw symbol can't be resolved against known root symbols."""


@dataclass(frozen=True)
class ParsedSymbol:
    root_symbol: str
    contract_symbol: str  # canonical form: ROOT + month code + 2-digit year (futures), or ROOT (forex)


def _root_alternation(roots: set[str]) -> str:
    return "|".join(re.escape(r) for r in sorted(roots, key=len, reverse=True))


def _normalize_year(raw_year: str) -> str:
    if len(raw_year) == 4:
        return raw_year[-2:]
    if len(raw_year) == 1:
        # Tradovate's Performance export reports a single-digit year
        # (MNQU6 = Sep 2026) rather than the usual 2-digit form (MNQU26).
        # Pivot to the current decade — a bare digit more than a year in
        # the past almost certainly means the *next* decade's contract,
        # since futures symbols never point far into the past.
        now_year = dt.datetime.now(dt.timezone.utc).year
        candidate = (now_year // 10) * 10 + int(raw_year)
        if candidate < now_year - 1:
            candidate += 10
        return f"{candidate % 100:02d}"
    return raw_year


def parse_symbol(raw: str, futures_roots: set[str], forex_roots: set[str]) -> ParsedSymbol:
    """Resolves a raw broker-reported symbol to its root and canonical
    contract symbol. `futures_roots`/`forex_roots` should come from the
    instrument reference table (PRD §2.3), not be hardcoded by the caller."""
    s = raw.strip().upper()
    if not s:
        raise SymbolParseError("empty symbol")

    if s in forex_roots:
        return ParsedSymbol(root_symbol=s, contract_symbol=s)

    if not futures_roots:
        raise SymbolParseError(f"unrecognised symbol: {raw!r}")
    roots_pattern = _root_alternation(futures_roots)

    # NQH26, NQH2026, MGCZ25, MNQU6 (Tradovate's Performance export uses a
    # single-digit year) — root immediately followed by a month code and year
    m = re.match(rf"^({roots_pattern})([{MONTH_CODES}])(\d{{1,2}}|\d{{4}})$", s)
    if m:
        root, month_code, year = m.group(1), m.group(2), m.group(3)
        return ParsedSymbol(root_symbol=root, contract_symbol=f"{root}{month_code}{_normalize_year(year)}")

    # "NQ 03-26" — root, space, numeric month, dash, year
    m = re.match(rf"^({roots_pattern})\s+(\d{{1,2}})-(\d{{1,2}}|\d{{4}})$", s)
    if m:
        root, month_num_s, year = m.group(1), m.group(2), m.group(3)
        month_num = int(month_num_s)
        if month_num not in MONTH_CODE_BY_NUMBER:
            raise SymbolParseError(f"unrecognised symbol: {raw!r} (month {month_num} out of range)")
        month_code = MONTH_CODE_BY_NUMBER[month_num]
        return ParsedSymbol(root_symbol=root, contract_symbol=f"{root}{month_code}{_normalize_year(year)}")

    # "NQ MAR26" — root, space, three-letter month name, year
    m = re.match(rf"^({roots_pattern})\s+([A-Z]{{3}})(\d{{1,2}}|\d{{4}})$", s)
    if m:
        root, month_name, year = m.group(1), m.group(2), m.group(3)
        if month_name not in MONTH_NAME_TO_NUMBER:
            raise SymbolParseError(f"unrecognised symbol: {raw!r} (unknown month {month_name!r})")
        month_code = MONTH_CODE_BY_NUMBER[MONTH_NAME_TO_NUMBER[month_name]]
        return ParsedSymbol(root_symbol=root, contract_symbol=f"{root}{month_code}{_normalize_year(year)}")

    raise SymbolParseError(f"unrecognised symbol: {raw!r}")
