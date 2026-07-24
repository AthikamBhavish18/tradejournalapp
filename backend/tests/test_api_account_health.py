def create_ruleset(client, **overrides) -> dict:
    payload = {
        "name": "Eval 50k", "firm": "TestFirm",
        "trailing_dd_amount": "2000", "trailing_dd_basis": "eod", "trailing_locks_at_breakeven": False,
        "daily_loss_limit": "1000", "profit_target": "3000", "consistency_pct": "30", "max_contracts": 3,
    }
    payload.update(overrides)
    r = client.post("/api/v1/prop-rulesets", json=payload)
    assert r.status_code == 201, r.text
    return r.json()


def create_account(client, prop_ruleset_id=None) -> dict:
    r = client.post(
        "/api/v1/accounts",
        json={
            "name": "Main", "broker": "Tradovate", "kind": "eval", "currency": "USD",
            "starting_balance": "50000", "prop_ruleset_id": prop_ruleset_id,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def instrument_id(client, root_symbol: str) -> int:
    instruments = client.get("/api/v1/instruments").json()
    return next(i["id"] for i in instruments if i["root_symbol"] == root_symbol)


def closed_trade(client, account_id, instrument_id, contract, entry, exit_, day, qty="1", stop=None):
    client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account_id, "instrument_id": instrument_id, "contract_symbol": contract,
            "side": "buy", "quantity": qty, "price": str(entry),
            "executed_at": f"2026-06-{day:02d}T14:30:00Z", "initial_stop": str(stop) if stop else None,
        },
    )
    r = client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account_id, "instrument_id": instrument_id, "contract_symbol": contract,
            "side": "sell", "quantity": qty, "price": str(exit_), "executed_at": f"2026-06-{day:02d}T15:00:00Z",
        },
    )
    return r.json()


def open_trade(client, account_id, instrument_id, contract, entry, day, qty="1", stop=None):
    r = client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account_id, "instrument_id": instrument_id, "contract_symbol": contract,
            "side": "buy", "quantity": qty, "price": str(entry),
            "executed_at": f"2026-06-{day:02d}T14:30:00Z", "initial_stop": str(stop) if stop else None,
        },
    )
    return r.json()


def test_health_no_ruleset_returns_empty_response(client):
    account = create_account(client)
    r = client.get(f"/api/v1/accounts/{account['id']}/health")
    assert r.status_code == 200
    body = r.json()
    assert body["has_prop_ruleset"] is False
    assert body["trailing_drawdown"] is None
    assert body["contract_violations"] == []


def test_health_unknown_account_404s(client):
    assert client.get("/api/v1/accounts/999/health").status_code == 404


def test_health_trailing_drawdown_and_profit_target(client):
    ruleset = create_ruleset(client)
    account = create_account(client, ruleset["id"])
    nq_id = instrument_id(client, "NQ")
    closed_trade(client, account["id"], nq_id, "NQZ26", 20000, 20100, 10)  # +$2000

    r = client.get(f"/api/v1/accounts/{account['id']}/health")
    body = r.json()
    assert body["has_prop_ruleset"] is True

    dd = body["trailing_drawdown"]
    assert dd["high_water_mark"] == "52000.00000000"
    assert dd["floor"] == "50000.00000000"
    assert dd["is_estimate"] is True

    pt = body["profit_target"]
    assert pt["current_profit"] == "2000.00000000"
    assert pt["target"] == "3000.00000000"


def test_health_contract_limit_violation(client):
    ruleset = create_ruleset(client, max_contracts=2)
    account = create_account(client, ruleset["id"])
    nq_id = instrument_id(client, "NQ")
    closed_trade(client, account["id"], nq_id, "NQZ26", 20000, 20050, 10, qty="5")

    r = client.get(f"/api/v1/accounts/{account['id']}/health")
    violations = r.json()["contract_violations"]
    assert len(violations) == 1
    assert violations[0]["max_quantity"] == "5.00000000"
    assert violations[0]["limit"] == "2"


def test_health_correlated_exposure_across_gc_and_mgc(client):
    ruleset = create_ruleset(client)
    account = create_account(client, ruleset["id"])
    gc_id = instrument_id(client, "GC")
    mgc_id = instrument_id(client, "MGC")
    open_trade(client, account["id"], gc_id, "GCZ26", 2400, 10, stop=2390)
    open_trade(client, account["id"], mgc_id, "MGCZ26", 2400, 10, stop=2390)

    r = client.get(f"/api/v1/accounts/{account['id']}/health")
    groups = r.json()["correlated_exposure"]
    assert len(groups) == 1
    assert groups[0]["correlation_group"] == "GOLD"
    assert len(groups[0]["trade_ids"]) == 2


def test_health_single_open_trade_is_not_correlated_exposure(client):
    ruleset = create_ruleset(client)
    account = create_account(client, ruleset["id"])
    gc_id = instrument_id(client, "GC")
    open_trade(client, account["id"], gc_id, "GCZ26", 2400, 10, stop=2390)

    r = client.get(f"/api/v1/accounts/{account['id']}/health")
    assert r.json()["correlated_exposure"] == []


def test_health_consistency_rule(client):
    ruleset = create_ruleset(client, consistency_pct="30")
    account = create_account(client, ruleset["id"])
    nq_id = instrument_id(client, "NQ")
    closed_trade(client, account["id"], nq_id, "NQZ26", 20000, 20400, 10)  # +$8000 dominant day
    closed_trade(client, account["id"], nq_id, "NQZ26", 20000, 20050, 11)  # +$1000
    closed_trade(client, account["id"], nq_id, "NQZ26", 20000, 20050, 12)  # +$1000

    r = client.get(f"/api/v1/accounts/{account['id']}/health")
    consistency = r.json()["consistency"]
    assert consistency["is_compliant"] is False
    assert consistency["worst_day_profit"] == "8000.00000000"


def test_health_ignores_voided_trades_for_contract_limits(client):
    ruleset = create_ruleset(client, max_contracts=2)
    account = create_account(client, ruleset["id"])
    nq_id = instrument_id(client, "NQ")
    trade = closed_trade(client, account["id"], nq_id, "NQZ26", 20000, 20050, 10, qty="5")
    client.post(f"/api/v1/trades/{trade['id']}/void", json={"void_reason": "test"})

    r = client.get(f"/api/v1/accounts/{account['id']}/health")
    assert r.json()["contract_violations"] == []


# ---------------------------------------------------------------------------
# Manual drawdown override
# ---------------------------------------------------------------------------


def test_set_and_clear_drawdown_override(client):
    account = create_account(client)
    r = client.post(f"/api/v1/accounts/{account['id']}/drawdown-override", json={"manual_drawdown_remaining": "1234.56"})
    assert r.status_code == 200
    body = r.json()
    assert body["manual_drawdown_remaining"] == "1234.56000000"
    assert body["manual_drawdown_updated_at"] is not None

    cleared = client.post(f"/api/v1/accounts/{account['id']}/drawdown-override", json={"manual_drawdown_remaining": None}).json()
    assert cleared["manual_drawdown_remaining"] is None
    assert cleared["manual_drawdown_updated_at"] is None


def test_drawdown_override_surfaces_in_health_response(client):
    ruleset = create_ruleset(client)
    account = create_account(client, ruleset["id"])
    client.post(f"/api/v1/accounts/{account['id']}/drawdown-override", json={"manual_drawdown_remaining": "999"})

    r = client.get(f"/api/v1/accounts/{account['id']}/health")
    dd = r.json()["trailing_drawdown"]
    assert dd["manual_override_remaining"] == "999.00000000"
    assert dd["manual_override_at"] is not None
