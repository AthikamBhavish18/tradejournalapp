import datetime as dt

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


def _pivot_2digit_year(single_digit: int) -> str:
    """Mirrors symbol_parser._normalize_year's single-digit pivot so the
    test stays correct regardless of which year it actually runs in."""
    now_year = dt.datetime.now(dt.timezone.utc).year
    candidate = (now_year // 10) * 10 + single_digit
    if candidate < now_year - 1:
        candidate += 10
    return f"{candidate % 100:02d}"


def test_single_digit_year_pivots_to_current_decade():
    # Tradovate's Performance export reports MNQU6 rather than MNQU26.
    result = parse_symbol("MNQU6", FUTURES_ROOTS, FOREX_ROOTS)
    assert result == ParsedSymbol(root_symbol="MNQ", contract_symbol=f"MNQU{_pivot_2digit_year(6)}")


def test_single_digit_year_matches_two_digit_form_for_the_same_contract():
    # whichever decade "6" pivots to, it must agree with the explicit 2-digit form
    two_digit = parse_symbol(f"MGCQ{_pivot_2digit_year(6)}", FUTURES_ROOTS, FOREX_ROOTS)
    one_digit = parse_symbol("MGCQ6", FUTURES_ROOTS, FOREX_ROOTS)
    assert one_digit == two_digit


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
