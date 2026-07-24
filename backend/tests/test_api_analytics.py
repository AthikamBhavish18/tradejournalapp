def create_account(client) -> dict:
    r = client.post(
        "/api/v1/accounts",
        json={"name": "Main", "broker": "Tradovate", "kind": "eval", "currency": "USD", "starting_balance": "50000"},
    )
    assert r.status_code == 201, r.text
    return r.json()


def nq_instrument_id(client) -> int:
    instruments = client.get("/api/v1/instruments").json()
    return next(i["id"] for i in instruments if i["root_symbol"] == "NQ")


def enter_and_exit(client, account_id, nq_id, entry_price, exit_price, day, initial_stop=None):
    client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account_id, "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "buy", "quantity": "1", "price": str(entry_price),
            "executed_at": f"2026-06-{day:02d}T14:30:00Z",
            "initial_stop": str(initial_stop) if initial_stop else None,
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


def test_equity_curve_reflects_two_closed_trades(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    enter_and_exit(client, account["id"], nq_id, 20000, 20050, 10)
    enter_and_exit(client, account["id"], nq_id, 20100, 20080, 11)

    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/equity-curve")
    assert r.status_code == 200
    points = r.json()
    assert len(points) == 2
    assert points[0]["cumulative_pnl"] == 1000.0
    assert points[1]["cumulative_pnl"] == 600.0
    assert points[1]["drawdown"] == -400.0


def test_equity_curve_empty_account_returns_empty_list(client):
    account = create_account(client)
    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/equity-curve")
    assert r.status_code == 200
    assert r.json() == []


def test_equity_curve_unknown_account_404s(client):
    r = client.get("/api/v1/accounts/999/analytics/equity-curve")
    assert r.status_code == 404


def test_calendar_reads_daily_stat_rollup(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    enter_and_exit(client, account["id"], nq_id, 20000, 20050, 10)

    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/calendar?year=2026&month=6")
    assert r.status_code == 200
    days = r.json()
    assert len(days) == 1
    assert days[0]["session_date"] == "2026-06-10"
    assert days[0]["net_pnl"] == "1000.00000000"
    assert days[0]["trade_count"] == 1


def test_calendar_month_filter_excludes_other_months(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    enter_and_exit(client, account["id"], nq_id, 20000, 20050, 10)

    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/calendar?year=2026&month=7")
    assert r.status_code == 200
    assert r.json() == []


def test_calendar_month_without_year_errors(client):
    account = create_account(client)
    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/calendar?month=6")
    assert r.status_code == 422


def test_edge_report_slices_by_dimension(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    enter_and_exit(client, account["id"], nq_id, 20000, 20050, 10, initial_stop=19980)
    enter_and_exit(client, account["id"], nq_id, 20100, 20080, 11)

    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/edge-report")
    assert r.status_code == 200
    body = r.json()
    assert set(body["dimensions"].keys()) == {"root_symbol", "session", "day_of_week", "hold_time_bucket", "direction_label"}

    nq_slice = next(s for s in body["dimensions"]["root_symbol"] if s["key"] == "NQ")
    assert nq_slice["trade_count"] == 2
    assert nq_slice["low_confidence"] is True
    assert nq_slice["win_rate"] == 0.5


def test_edge_report_filters_to_requested_dimensions(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    enter_and_exit(client, account["id"], nq_id, 20000, 20050, 10)

    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/edge-report?dimensions=session")
    assert r.status_code == 200
    assert set(r.json()["dimensions"].keys()) == {"session"}


def test_edge_report_rejects_unknown_dimension(client):
    account = create_account(client)
    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/edge-report?dimensions=not_a_dimension")
    assert r.status_code == 422


def test_edge_report_excludes_voided_trades(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    enter_and_exit(client, account["id"], nq_id, 20000, 20050, 10)
    trade_id = client.get(f"/api/v1/trades?account_id={account['id']}").json()[0]["id"]
    client.post(f"/api/v1/trades/{trade_id}/void", json={"void_reason": "busted fill"})

    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/edge-report")
    assert r.json()["dimensions"]["root_symbol"] == []

    curve = client.get(f"/api/v1/accounts/{account['id']}/analytics/equity-curve")
    assert curve.json() == []
