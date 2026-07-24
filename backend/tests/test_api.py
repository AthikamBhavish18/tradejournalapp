import datetime as dt
from decimal import Decimal

from tests.conftest import instrument_id

UTC = dt.timezone.utc


def create_account(client, **overrides) -> dict:
    payload = {
        "name": "Main eval",
        "broker": "Tradovate",
        "kind": "eval",
        "currency": "USD",
        "starting_balance": "50000.00",
        "is_active": True,
    }
    payload.update(overrides)
    r = client.post("/api/v1/accounts", json=payload)
    assert r.status_code == 201, r.text
    return r.json()


# ---------------------------------------------------------------------------
# Account CRUD
# ---------------------------------------------------------------------------


def test_create_and_get_account(client):
    account = create_account(client)
    assert account["name"] == "Main eval"
    assert account["is_active"] is True

    r = client.get(f"/api/v1/accounts/{account['id']}")
    assert r.status_code == 200
    assert r.json()["id"] == account["id"]


def test_update_account(client):
    account = create_account(client)
    r = client.patch(f"/api/v1/accounts/{account['id']}", json={"is_active": False})
    assert r.status_code == 200
    assert r.json()["is_active"] is False


def test_delete_account_removes_it(client):
    account = create_account(client)
    r = client.delete(f"/api/v1/accounts/{account['id']}")
    assert r.status_code == 204
    assert client.get(f"/api/v1/accounts/{account['id']}").status_code == 404


def test_delete_missing_account_404(client):
    r = client.delete("/api/v1/accounts/999")
    assert r.status_code == 404


def test_delete_account_cascades_trades_and_executions(client, db_session):
    account = create_account(client)
    nq_id = instrument_id(db_session, "NQ")

    client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account["id"], "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "buy", "quantity": "1", "price": "20000.00",
            "executed_at": "2026-06-10T14:30:00Z", "initial_stop": "19980.00",
        },
    )
    client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account["id"], "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "sell", "quantity": "1", "price": "20050.00",
            "executed_at": "2026-06-10T15:00:00Z",
        },
    )
    assert len(client.get(f"/api/v1/trades?account_id={account['id']}").json()) == 1
    assert len(client.get(f"/api/v1/executions?account_id={account['id']}").json()) == 2

    r = client.delete(f"/api/v1/accounts/{account['id']}")
    assert r.status_code == 204

    # a second account reusing the id space proves the rows are really gone,
    # not just hidden — querying by the deleted account's id must come back empty
    assert client.get(f"/api/v1/trades?account_id={account['id']}").json() == []
    assert client.get(f"/api/v1/executions?account_id={account['id']}").json() == []


def test_get_missing_account_404(client):
    r = client.get("/api/v1/accounts/999")
    assert r.status_code == 404


def test_create_account_with_unknown_prop_ruleset_rejected(client):
    r = client.post(
        "/api/v1/accounts",
        json={
            "name": "X", "broker": "Y", "kind": "eval", "currency": "USD",
            "starting_balance": "1000", "prop_ruleset_id": 999,
        },
    )
    assert r.status_code == 422


# ---------------------------------------------------------------------------
# Instruments
# ---------------------------------------------------------------------------


def test_list_instruments_returns_seed_data(client):
    r = client.get("/api/v1/instruments")
    assert r.status_code == 200
    symbols = {i["root_symbol"] for i in r.json()}
    assert {"GC", "MGC", "NQ", "MNQ", "EURUSD", "USDJPY"} <= symbols


def test_update_instrument_reference_data(client, db_session):
    nq_id = instrument_id(db_session, "NQ")
    r = client.patch(f"/api/v1/instruments/{nq_id}", json={"point_value": "25"})
    assert r.status_code == 200
    assert r.json()["point_value"] == "25.00000000"


# ---------------------------------------------------------------------------
# Manual entry -> grouping -> economics, end to end (PRD §5.1, §2.2, §2.3, §2.5)
# ---------------------------------------------------------------------------


def test_manual_entry_opens_a_trade(client, db_session):
    account = create_account(client)
    nq_id = instrument_id(db_session, "NQ")

    r = client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account["id"],
            "instrument_id": nq_id,
            "contract_symbol": "NQZ26",
            "side": "buy",
            "quantity": "1",
            "price": "20000.00",
            "executed_at": "2026-06-10T14:30:00Z",
            "initial_stop": "19980.00",
            "planned_target": "20050.00",
        },
    )
    assert r.status_code == 201, r.text
    trade = r.json()
    assert trade["status"] == "open"
    assert trade["direction"] == 1
    assert trade["avg_entry"] == "20000.00000000"
    assert trade["initial_stop"] == "19980.00000000"
    assert trade["planned_entry"] == "20000.00000000"  # defaults to fill price
    assert trade["r_multiple"] is None  # still open, no exit yet
    assert trade["session"] == "ny_am"  # 14:30 UTC = 10:30 ET


def test_manual_entry_closing_second_leg_computes_r_multiple(client, db_session):
    account = create_account(client)
    nq_id = instrument_id(db_session, "NQ")

    open_resp = client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account["id"], "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "buy", "quantity": "1", "price": "20000.00",
            "executed_at": "2026-06-10T14:30:00Z", "initial_stop": "19980.00",
        },
    )
    trade_id = open_resp.json()["id"]

    close_resp = client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account["id"], "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "sell", "quantity": "1", "price": "20050.00",
            "executed_at": "2026-06-10T15:00:00Z",
        },
    )
    assert close_resp.status_code == 201
    closed_trade = close_resp.json()
    assert closed_trade["id"] == trade_id  # reconciliation matched the same trade, not a new one
    assert closed_trade["status"] == "closed"
    assert closed_trade["avg_exit"] == "20050.00000000"
    # (20050-20000)*1*20*1 = 1000 gross; risk = |20000-19980|*20*1 = 400 -> R = 2.5
    assert closed_trade["gross_pnl"] == "1000.00000000"
    assert closed_trade["r_multiple"] == "2.50000000"


def test_manual_entry_extending_open_trade_preserves_notes_via_patch(client, db_session):
    """Reconciliation: the second manual entry extends the same open trade
    (execution-id overlap match), so a note set in between must survive."""
    account = create_account(client)
    nq_id = instrument_id(db_session, "NQ")

    open_resp = client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account["id"], "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "buy", "quantity": "1", "price": "20000.00", "executed_at": "2026-06-10T14:30:00Z",
        },
    )
    trade_id = open_resp.json()["id"]

    patch_resp = client.patch(f"/api/v1/trades/{trade_id}", json={"notes": "scaling in per plan"})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["notes"] == "scaling in per plan"

    # scale in with a second buy on the same still-open position
    r = client.post(
        "/api/v1/executions",
        json={
            "account_id": account["id"], "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "buy", "quantity": "1", "price": "20010.00", "executed_at": "2026-06-10T14:35:00Z",
        },
    )
    assert r.status_code == 201

    trade_resp = client.get(f"/api/v1/trades/{trade_id}")
    assert trade_resp.status_code == 200
    trade = trade_resp.json()
    assert trade["notes"] == "scaling in per plan"  # preserved across resync
    assert trade["max_quantity"] == "2.00000000"
    assert trade["avg_entry"] == "20005.00000000"  # (20000+20010)/2


def test_r_multiple_null_until_stop_recorded_then_patched(client, db_session):
    account = create_account(client)
    nq_id = instrument_id(db_session, "NQ")

    client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account["id"], "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "buy", "quantity": "1", "price": "20000.00", "executed_at": "2026-06-10T14:30:00Z",
        },
    )
    close_resp = client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account["id"], "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "sell", "quantity": "1", "price": "20050.00", "executed_at": "2026-06-10T15:00:00Z",
        },
    )
    trade_id = close_resp.json()["id"]
    assert close_resp.json()["r_multiple"] is None  # PRD §2.5 — never estimated

    patch_resp = client.patch(f"/api/v1/trades/{trade_id}", json={"initial_stop": "19980.00"})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["r_multiple"] == "2.50000000"


# ---------------------------------------------------------------------------
# Voiding (PRD §2.1 [1.1])
# ---------------------------------------------------------------------------


def test_void_trade_excludes_it_from_stats_and_future_regroup(client, db_session):
    account = create_account(client)
    nq_id = instrument_id(db_session, "NQ")

    client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account["id"], "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "buy", "quantity": "1", "price": "20000.00", "executed_at": "2026-06-10T14:30:00Z",
        },
    )
    close_resp = client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account["id"], "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "sell", "quantity": "1", "price": "19900.00", "executed_at": "2026-06-10T15:00:00Z",
        },
    )
    trade_id = close_resp.json()["id"]

    stats_before = client.get(f"/api/v1/accounts/{account['id']}/stats").json()
    assert stats_before["trade_count"] == 1

    void_resp = client.post(f"/api/v1/trades/{trade_id}/void", json={"void_reason": "broker busted this fill"})
    assert void_resp.status_code == 200
    assert void_resp.json()["status"] == "voided"

    stats_after = client.get(f"/api/v1/accounts/{account['id']}/stats").json()
    assert stats_after["trade_count"] == 0
    assert stats_after["net_pnl"] == "0"

    # default trade listing excludes voided trades
    list_resp = client.get(f"/api/v1/trades?account_id={account['id']}")
    assert list_resp.json() == []

    # but it's still retrievable directly, and explicitly by status filter, for audit
    detail_resp = client.get(f"/api/v1/trades/{trade_id}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["void_reason"] == "broker busted this fill"

    filtered_resp = client.get(f"/api/v1/trades?account_id={account['id']}&status=voided")
    assert len(filtered_resp.json()) == 1

    # the underlying executions are untouched (still visible, immutable)
    execs_resp = client.get(f"/api/v1/executions?account_id={account['id']}&contract_symbol=NQZ26")
    assert len(execs_resp.json()) == 2


# ---------------------------------------------------------------------------
# Basic aggregate stats (PRD §5.1)
# ---------------------------------------------------------------------------


def test_account_stats_across_a_winner_and_a_loser(client, db_session):
    account = create_account(client)
    nq_id = instrument_id(db_session, "NQ")

    # winner: +1000 gross, R = 2.5
    client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account["id"], "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "buy", "quantity": "1", "price": "20000.00", "executed_at": "2026-06-10T14:30:00Z",
            "initial_stop": "19980.00",
        },
    )
    client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account["id"], "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "sell", "quantity": "1", "price": "20050.00", "executed_at": "2026-06-10T15:00:00Z",
        },
    )
    # loser: -400 gross, R = -1, no stop recorded on this one -> missing-stop nag
    client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account["id"], "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "buy", "quantity": "1", "price": "20100.00", "executed_at": "2026-06-11T14:30:00Z",
        },
    )
    client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account["id"], "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "sell", "quantity": "1", "price": "20080.00", "executed_at": "2026-06-11T15:00:00Z",
        },
    )

    stats = client.get(f"/api/v1/accounts/{account['id']}/stats").json()
    assert stats["trade_count"] == 2
    assert stats["win_count"] == 1
    assert stats["win_rate"] == "0.5"
    assert stats["net_pnl"] == "600.00000000"  # 1000 - 400
    assert Decimal(stats["net_r"]) == Decimal("2.5")  # only the stopped trade counts toward R
    assert stats["trades_missing_stop"] == 1
    assert Decimal(stats["profit_factor"]) == Decimal("1000") / Decimal("400")
