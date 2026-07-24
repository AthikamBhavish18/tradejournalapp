import pytest

from app.services.symbol_parser import ParsedSymbol, SymbolParseError, parse_symbol

FUTURES_ROOTS = {"GC", "MGC", "NQ", "MNQ"}
FOREX_ROOTS = {"EURUSD", "GBPUSD", "USDJPY", "XAUUSD"}


@pytest.mark.parametrize(
    "raw,expected_root,expected_contract",
    [
        # compact: root + month code + 2-digit year
        ("NQH26", "NQ", "NQH26"),
        ("MNQH26", "MNQ", "MNQH26"),
        ("GCZ25", "GC", "GCZ25"),
        # compact: root + month code + 4-digit year, normalised to 2-digit
        ("NQH2026", "NQ", "NQH26"),
        ("MGCZ2025", "MGC", "MGCZ25"),
        # space + numeric month-year
        ("NQ 03-26", "NQ", "NQH26"),
        ("NQ 3-26", "NQ", "NQH26"),
        ("GC 12-2025", "GC", "GCZ25"),
        # space + month-name abbreviation
        ("NQ MAR26", "NQ", "NQH26"),
        ("nq mar26", "NQ", "NQH26"),  # case-insensitive
        # lowercase / whitespace tolerance generally
        ("  nqh26  ", "NQ", "NQH26"),
        # MGC must not be shadowed by GC (longer root tried first)
        ("MGCH26", "MGC", "MGCH26"),
    ],
)
def test_parses_known_futures_formats(raw, expected_root, expected_contract):
    result = parse_symbol(raw, FUTURES_ROOTS, FOREX_ROOTS)
    assert result == ParsedSymbol(root_symbol=expected_root, contract_symbol=expected_contract)


@pytest.mark.parametrize("raw", ["EURUSD", "eurusd", "  XAUUSD  "])
def test_forex_symbols_have_no_contract_month(raw):
    result = parse_symbol(raw, FUTURES_ROOTS, FOREX_ROOTS)
    assert result.contract_symbol == result.root_symbol == raw.strip().upper()


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "NQ",  # futures root with no contract month at all — ambiguous, not an error we should guess at
        "ZZZ26",  # unknown root entirely
        "XGCZ25",  # not a real root, even though it looks structurally similar to GC
        "NQ 13-26",  # month 13 doesn't exist
        "NQ XYZ26",  # not a real month abbreviation
        "NQQ",  # month code with no year
    ],
)
def test_raises_on_unrecognised_symbols_rather_than_guessing(raw):
    with pytest.raises(SymbolParseError):
        parse_symbol(raw, FUTURES_ROOTS, FOREX_ROOTS)


def test_no_futures_roots_configured_does_not_crash():
    with pytest.raises(SymbolParseError):
        parse_symbol("NQH26", set(), FOREX_ROOTS)
