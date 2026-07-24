import datetime as dt
from decimal import Decimal

from app.models.account import Account
from app.models.daily_stat import DailyStat
from app.models.enums import AccountKind
from app.services import daily_stat_sync
from tests.conftest import instrument_id

UTC = dt.timezone.utc


def make_account(db_session) -> Account:
    account = Account(name="Main", broker="X", kind=AccountKind.EVAL, currency="USD", starting_balance=Decimal(50000))
    db_session.add(account)
    db_session.commit()
    return account


def enter_and_exit(client, account_id, nq_id, entry_price, exit_price, day, initial_stop=None):
    client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account_id, "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "buy", "quantity": "1", "price": str(entry_price),
            "executed_at": f"2026-06-{day:02d}T14:30:00Z", "initial_stop": str(initial_stop) if initial_stop else None,
        },
    )
    client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account_id, "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "sell", "quantity": "1", "price": str(exit_price),
            "executed_at": f"2026-06-{day:02d}T15:00:00Z",
        },
    )


def test_refresh_daily_stat_computes_rollup_with_running_high_water_mark(client, db_session):
    account = make_account(db_session)
    nq_id = instrument_id(db_session, "NQ")

    # day 1: +1000 ; day 2: -400 ; day 3: +200
    enter_and_exit(client, account.id, nq_id, 20000, 20050, 10)  # +$1000 (20 point_value * 50)
    enter_and_exit(client, account.id, nq_id, 20100, 20080, 11)  # -$400
    enter_and_exit(client, account.id, nq_id, 20000, 20010, 12)  # +$200

    stats = list(
        db_session.query(DailyStat).filter_by(account_id=account.id).order_by(DailyStat.session_date)
    )
    assert len(stats) == 3

    day1, day2, day3 = stats
    assert day1.net_pnl == Decimal("1000.00000000")
    assert day1.trade_count == 1
    assert day1.win_count == 1
    assert day1.high_water_mark == Decimal("1000.00000000")

    assert day2.net_pnl == Decimal("-400.00000000")
    # equity drops to 600, but the high-water mark never descends
    assert day2.high_water_mark == Decimal("1000.00000000")

    assert day3.net_pnl == Decimal("200.00000000")
    # equity recovers to 800, still short of the prior 1000 peak
    assert day3.high_water_mark == Decimal("1000.00000000")


def test_refresh_daily_stat_is_a_full_rebuild_and_reflects_voided_trades(client, db_session):
    account = make_account(db_session)
    nq_id = instrument_id(db_session, "NQ")
    enter_and_exit(client, account.id, nq_id, 20000, 20050, 10)

    stats_before = list(db_session.query(DailyStat).filter_by(account_id=account.id))
    assert len(stats_before) == 1
    trade_id = client.get(f"/api/v1/trades?account_id={account.id}").json()[0]["id"]

    client.post(f"/api/v1/trades/{trade_id}/void", json={"void_reason": "test"})

    stats_after = list(db_session.query(DailyStat).filter_by(account_id=account.id))
    assert stats_after == []  # the only trade that day is now voided -> no rollup row


def test_refresh_daily_stat_handles_no_trades(db_session):
    account = make_account(db_session)
    daily_stat_sync.refresh_daily_stat(db_session, account.id)
    db_session.commit()
    assert list(db_session.query(DailyStat).filter_by(account_id=account.id)) == []
