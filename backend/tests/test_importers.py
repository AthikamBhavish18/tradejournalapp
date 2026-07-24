import datetime as dt
from decimal import Decimal

from app.importers.generic_csv import ColumnMapping, GenericCsvAdapter
from app.importers.mt5 import Mt5Adapter
from app.importers.ninjatrader import NinjaTraderAdapter
from app.importers.registry import ADAPTERS, detect_adapter, get_adapter
from app.importers.tradovate import TradovateAdapter
from app.models.enums import Side

# ---------------------------------------------------------------------------
# Tradovate
# ---------------------------------------------------------------------------

TRADOVATE_CSV = """Symbol,B/S,Qty,Price,Fill Time,Fill ID,Fee
NQZ26,Buy,1,20000.00,06/10/2026 09:30:00,F1,2.50
NQZ26,Sell,1,20050.00,06/10/2026 10:00:00,F2,2.50
"""


def test_tradovate_detect():
    assert TradovateAdapter.detect(["Symbol", "B/S", "Qty", "Price", "Fill Time", "Fill ID"])
    assert not TradovateAdapter.detect(["Instrument", "Action", "Quantity", "Price", "Time"])


def test_tradovate_parse():
    rows = TradovateAdapter.parse(TRADOVATE_CSV)
    assert len(rows) == 2
    first = rows[0]
    assert first.raw_symbol == "NQZ26"
    assert first.side == Side.BUY
    assert first.quantity == Decimal("1")
    assert first.price == Decimal("20000.00")
    assert first.executed_at == dt.datetime(2026, 6, 10, 9, 30, 0)
    assert first.commission == Decimal("2.50")
    assert first.external_id == "F1"
    assert rows[1].side == Side.SELL


def test_tradovate_skips_malformed_rows_without_crashing():
    csv_text = "Symbol,B/S,Qty,Price,Fill Time\nNQZ26,Buy,not-a-number,20000,06/10/2026 09:30:00\n"
    assert TradovateAdapter.parse(csv_text) == []


# ---------------------------------------------------------------------------
# NinjaTrader
# ---------------------------------------------------------------------------

NINJATRADER_CSV = """Instrument,Action,Quantity,Price,Time,Commission,Order ID
NQ 12-26,Buy,2,20000.00,2026-06-10 09:30:00,4.20,ORD-1
NQ 12-26,Sell,2,20050.00,2026-06-10 10:00:00,4.20,ORD-2
"""


def test_ninjatrader_detect():
    assert NinjaTraderAdapter.detect(["Instrument", "Action", "Quantity", "Price", "Time"])
    assert not NinjaTraderAdapter.detect(["Symbol", "B/S", "Qty", "Price", "Fill Time"])


def test_ninjatrader_parse():
    rows = NinjaTraderAdapter.parse(NINJATRADER_CSV)
    assert len(rows) == 2
    assert rows[0].raw_symbol == "NQ 12-26"
    assert rows[0].quantity == Decimal("2")
    assert rows[0].commission == Decimal("4.20")
    assert rows[0].external_id == "ORD-1"


# ---------------------------------------------------------------------------
# MT5
# ---------------------------------------------------------------------------

MT5_CSV = """Time,Deal,Symbol,Type,Direction,Volume,Price,Commission,Swap
2026.06.10 09:30:00,100001,EURUSD,buy,in,1.00,1.08500,-3.50,0
2026.06.10 10:00:00,100002,EURUSD,sell,out,1.00,1.08600,-3.50,-1.20
2026.06.10 11:00:00,100003,,balance,,0,0,0,0
"""


def test_mt5_detect():
    assert Mt5Adapter.detect(["Time", "Deal", "Symbol", "Type", "Direction", "Volume", "Price"])
    assert not Mt5Adapter.detect(["Symbol", "B/S", "Qty", "Price", "Fill Time"])


def test_mt5_parse_filters_non_trade_rows_and_captures_swap():
    rows = Mt5Adapter.parse(MT5_CSV)
    assert len(rows) == 2  # the balance row is dropped
    buy, sell = rows
    assert buy.raw_symbol == "EURUSD"
    assert buy.side == Side.BUY
    assert buy.commission == Decimal("-3.50")
    assert buy.fee == Decimal("0")
    assert sell.side == Side.SELL
    assert sell.fee == Decimal("-1.20")  # swap folded into fee (PRD open question 2)
    assert sell.external_id == "100002"


# ---------------------------------------------------------------------------
# generic_csv
# ---------------------------------------------------------------------------

GENERIC_CSV = """Ticker,Direction,Size,Fill Price,Date/Time,Fees,ID
XAUUSD,Long,1,2400.00,2026-06-10 09:30:00,1.00,G1
XAUUSD,Short,1,2410.00,2026-06-10 10:00:00,1.00,G2
"""


def test_generic_csv_never_auto_detects():
    assert GenericCsvAdapter.detect(["Ticker", "Direction", "Size", "Fill Price", "Date/Time"]) is False


def test_generic_csv_parse_with_mapping():
    mapping = ColumnMapping(
        symbol="Ticker", side="Direction", quantity="Size", price="Fill Price",
        timestamp="Date/Time", external_id="ID", fee="Fees",
    )
    rows = GenericCsvAdapter.parse_with_mapping(GENERIC_CSV, mapping)
    assert len(rows) == 2
    assert rows[0].raw_symbol == "XAUUSD"
    assert rows[0].side == Side.BUY  # "Long" -> buy
    assert rows[1].side == Side.SELL  # "Short" -> sell
    assert rows[0].fee == Decimal("1.00")
    assert rows[0].external_id == "G1"


# ---------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------


def test_registry_detects_correct_adapter_per_source():
    assert detect_adapter(["Symbol", "B/S", "Qty", "Price", "Fill Time"]) is TradovateAdapter
    assert detect_adapter(["Instrument", "Action", "Quantity", "Price", "Time"]) is NinjaTraderAdapter
    assert detect_adapter(["Time", "Deal", "Symbol", "Type", "Volume", "Price"]) is Mt5Adapter


def test_registry_returns_none_for_unknown_headers():
    assert detect_adapter(["Ticker", "Direction", "Size"]) is None


def test_registry_get_by_source_name():
    assert get_adapter("tradovate") is TradovateAdapter
    assert get_adapter("mt5") is Mt5Adapter
    assert get_adapter("nonexistent") is None


def test_all_registered_adapters_have_unique_source_names():
    names = [a.source_name for a in ADAPTERS]
    assert len(names) == len(set(names))
