import datetime as dt
from decimal import Decimal

from app.models.account import Account
from app.models.execution import Execution
from app.models.enums import AccountKind, Side
from app.models.trade import Trade
from app.services import import_pipeline as pipeline
from tests.conftest import instrument_id

TRADOVATE_CSV = """Symbol,B/S,Qty,Price,Fill Time,Fill ID,Fee
NQZ26,Buy,1,20000.00,06/10/2026 09:30:00,F1,2.50
NQZ26,Sell,1,20050.00,06/10/2026 10:00:00,F2,2.50
"""


def make_account(db_session) -> Account:
    account = Account(name="Main", broker="Tradovate", kind=AccountKind.EVAL, currency="USD", starting_balance=Decimal(50000))
    db_session.add(account)
    db_session.commit()
    return account


# ---------------------------------------------------------------------------
# build_preview
# ---------------------------------------------------------------------------


def test_preview_resolves_symbols_and_localizes_naive_timestamps(db_session):
    account = make_account(db_session)
    preview = pipeline.build_preview(
        db_session, account.id, source=None, filename="fills.csv", content=TRADOVATE_CSV, source_timezone="America/New_York"
    )
    assert preview.source == "tradovate"
    assert preview.row_count == 2
    assert preview.detected_root_symbols == ["NQ"]
    assert preview.unrecognized_symbols == []
    assert preview.duplicate_count == 0

    first = preview.rows[0]
    assert first.root_symbol == "NQ"
    assert first.contract_symbol == "NQZ26"
    assert first.instrument_id == instrument_id(db_session, "NQ")
    assert first.executed_at.tzinfo is not None
    # 09:30 ET in June (EDT, UTC-4) -> 13:30 UTC
    assert first.executed_at.astimezone(dt.timezone.utc).hour == 13


def test_preview_flags_unrecognized_symbol_without_failing_the_batch(db_session):
    account = make_account(db_session)
    csv_text = "Symbol,B/S,Qty,Price,Fill Time,Fill ID\nZZZFAKE,Buy,1,100,06/10/2026 09:30:00,F1\n"
    preview = pipeline.build_preview(db_session, account.id, None, "f.csv", csv_text, "UTC")
    assert preview.row_count == 1
    assert preview.unrecognized_symbols == ["ZZZFAKE"]
    row = preview.rows[0]
    assert row.is_unrecognized_symbol is True
    assert row.is_importable is False


def test_preview_flags_duplicate_against_existing_execution_by_external_id(db_session):
    account = make_account(db_session)
    nq_id = instrument_id(db_session, "NQ")
    db_session.add(
        Execution(
            account_id=account.id, instrument_id=nq_id, contract_symbol="NQZ26", side=Side.BUY,
            quantity=Decimal(1), price=Decimal("20000.00"),
            executed_at=dt.datetime(2026, 6, 10, 13, 30, tzinfo=dt.timezone.utc),
            external_id="F1",
        )
    )
    db_session.commit()

    preview = pipeline.build_preview(db_session, account.id, None, "f.csv", TRADOVATE_CSV, "UTC")
    assert preview.duplicate_count == 1
    assert preview.rows[0].external_id == "F1"
    assert preview.rows[0].is_duplicate is True
    assert preview.rows[1].is_duplicate is False


def test_preview_flags_duplicate_within_same_batch_when_no_external_id(db_session):
    account = make_account(db_session)
    csv_text = (
        "Symbol,B/S,Qty,Price,Fill Time\n"
        "NQZ26,Buy,1,20000.00,06/10/2026 09:30:00\n"
        "NQZ26,Buy,1,20000.00,06/10/2026 09:30:00\n"  # identical fill, no Fill ID column at all
    )
    preview = pipeline.build_preview(db_session, account.id, None, "f.csv", csv_text, "UTC")
    assert preview.rows[0].is_duplicate is False
    assert preview.rows[1].is_duplicate is True
    assert preview.rows[0].dedupe_hash == preview.rows[1].dedupe_hash


def test_preview_dedupe_hash_fallback_against_existing_db_row(db_session):
    account = make_account(db_session)
    nq_id = instrument_id(db_session, "NQ")
    executed_at = dt.datetime(2026, 6, 10, 13, 30, tzinfo=dt.timezone.utc)
    existing_hash = pipeline.compute_dedupe_hash(account.id, "NQZ26", "buy", Decimal("1"), Decimal("20000.00"), executed_at)
    db_session.add(
        Execution(
            account_id=account.id, instrument_id=nq_id, contract_symbol="NQZ26", side=Side.BUY,
            quantity=Decimal(1), price=Decimal("20000.00"), executed_at=executed_at, dedupe_hash=existing_hash,
        )
    )
    db_session.commit()

    csv_text = "Symbol,B/S,Qty,Price,Fill Time\nNQZ26,Buy,1,20000.00,06/10/2026 13:30:00\n"
    preview = pipeline.build_preview(db_session, account.id, None, "f.csv", csv_text, "UTC")
    assert preview.rows[0].is_duplicate is True


# ---------------------------------------------------------------------------
# commit_import
# ---------------------------------------------------------------------------


def test_commit_imports_rows_and_runs_grouper(db_session):
    account = make_account(db_session)
    preview = pipeline.build_preview(db_session, account.id, None, "f.csv", TRADOVATE_CSV, "UTC")
    result = pipeline.commit_import(db_session, account.id, preview.source, preview.filename, preview.rows)
    db_session.commit()

    assert result.imported_count == 2
    assert result.skipped_count == 0

    executions = list(db_session.query(Execution).filter_by(account_id=account.id))
    assert len(executions) == 2

    trades = list(db_session.query(Trade).filter_by(account_id=account.id))
    assert len(trades) == 1
    assert trades[0].status == "closed"
    assert trades[0].gross_pnl == Decimal("1000.00000000")  # (20050-20000)*1*20


def test_commit_skips_unrecognized_and_duplicate_rows(db_session):
    account = make_account(db_session)
    csv_text = (
        "Symbol,B/S,Qty,Price,Fill Time,Fill ID\n"
        "NQZ26,Buy,1,20000.00,06/10/2026 09:30:00,F1\n"
        "ZZZFAKE,Buy,1,100,06/10/2026 09:31:00,F2\n"
    )
    preview = pipeline.build_preview(db_session, account.id, None, "f.csv", csv_text, "UTC")
    result = pipeline.commit_import(db_session, account.id, preview.source, preview.filename, preview.rows)
    db_session.commit()

    assert result.imported_count == 1
    assert result.skipped_count == 1
    assert len(list(db_session.query(Execution).filter_by(account_id=account.id))) == 1


def test_commit_revalidates_dedupe_hash_duplicates_with_no_external_id(db_session):
    account = make_account(db_session)
    csv_text = "Symbol,B/S,Qty,Price,Fill Time\nNQZ26,Buy,1,20000.00,06/10/2026 09:30:00\n"
    preview = pipeline.build_preview(db_session, account.id, None, "f.csv", csv_text, "UTC")

    result1 = pipeline.commit_import(db_session, account.id, preview.source, preview.filename, preview.rows)
    db_session.commit()
    assert result1.imported_count == 1

    result2 = pipeline.commit_import(db_session, account.id, preview.source, preview.filename, preview.rows)
    db_session.commit()
    assert result2.imported_count == 0
    assert result2.skipped_count == 1


def test_commit_catches_within_batch_dedupe_hash_duplicates_with_no_external_id(db_session):
    account = make_account(db_session)
    csv_text = (
        "Symbol,B/S,Qty,Price,Fill Time\n"
        "NQZ26,Buy,1,20000.00,06/10/2026 09:30:00\n"
        "NQZ26,Buy,1,20000.00,06/10/2026 09:30:00\n"
    )
    preview = pipeline.build_preview(db_session, account.id, None, "f.csv", csv_text, "UTC")
    result = pipeline.commit_import(db_session, account.id, preview.source, preview.filename, preview.rows)
    db_session.commit()
    assert result.imported_count == 1
    assert result.skipped_count == 1


def test_localize_rejects_unknown_timezone(db_session):
    account = make_account(db_session)
    csv_text = "Symbol,B/S,Qty,Price,Fill Time\nNQZ26,Buy,1,20000.00,06/10/2026 09:30:00\n"
    try:
        pipeline.build_preview(db_session, account.id, None, "f.csv", csv_text, "Not/A_Timezone")
        assert False, "expected ValueError"
    except ValueError as exc:
        assert "timezone" in str(exc)


def test_parse_raw_rows_rejects_unknown_explicit_source():
    try:
        pipeline.parse_raw_rows("a,b\n1,2\n", "not_a_real_source", ["a", "b"])
        assert False, "expected ValueError"
    except ValueError as exc:
        assert "unknown import source" in str(exc)


def test_parse_raw_rows_accepts_explicit_valid_source_override():
    source_name, rows = pipeline.parse_raw_rows(TRADOVATE_CSV, "tradovate", ["Symbol", "B/S", "Qty", "Price", "Fill Time"])
    assert source_name == "tradovate"
    assert len(rows) == 2


def test_commit_revalidates_duplicates_against_current_db_state(db_session):
    """A row that wasn't a duplicate at preview time can become one by the
    time commit runs (PRD §4: dedup is mandatory, not advisory)."""
    account = make_account(db_session)
    preview = pipeline.build_preview(db_session, account.id, None, "f.csv", TRADOVATE_CSV, "UTC")

    # simulate a second import racing in with the same fill in between preview and commit
    result1 = pipeline.commit_import(db_session, account.id, preview.source, preview.filename, preview.rows)
    db_session.commit()
    assert result1.imported_count == 2

    # re-commit the exact same stale preview payload — should now skip both as duplicates
    result2 = pipeline.commit_import(db_session, account.id, preview.source, preview.filename, preview.rows)
    db_session.commit()
    assert result2.imported_count == 0
    assert result2.skipped_count == 2
