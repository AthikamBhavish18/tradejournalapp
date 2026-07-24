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


def closed_trade(client, account_id, nq_id, entry, exit_, day, stop=19980) -> dict:
    client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account_id, "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "buy", "quantity": "1", "price": str(entry),
            "executed_at": f"2026-06-{day:02d}T14:30:00Z", "initial_stop": str(stop),
        },
    )
    r = client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account_id, "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "sell", "quantity": "1", "price": str(exit_),
            "executed_at": f"2026-06-{day:02d}T15:00:00Z",
        },
    )
    return r.json()


def test_what_if_empty_account(client):
    account = create_account(client)
    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/what-if")
    assert r.status_code == 200
    assert r.json() == {"actual": [], "simulated": [], "excluded_trade_count": 0}


def test_what_if_account_not_found(client):
    r = client.get("/api/v1/accounts/999/analytics/what-if")
    assert r.status_code == 404


def test_what_if_no_filters_matches_actual(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    closed_trade(client, account["id"], nq_id, 20000, 20050, 10)
    closed_trade(client, account["id"], nq_id, 20100, 20080, 11)

    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/what-if")
    assert r.status_code == 200
    body = r.json()
    assert body["excluded_trade_count"] == 0
    assert body["actual"] == body["simulated"]
    assert len(body["actual"]) == 2


def test_what_if_excludes_rule_breaking_trades(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    playbook = client.post(
        "/api/v1/playbooks", json={"name": "ORB", "rules": [{"text": "wait for range", "sort_order": 0}]}
    ).json()
    rule_id = playbook["rules"][0]["id"]

    win = closed_trade(client, account["id"], nq_id, 20000, 20050, 10)
    client.patch(f"/api/v1/trades/{win['id']}", json={"playbook_id": playbook["id"]})
    client.put(f"/api/v1/trades/{win['id']}/rule-checks", json=[{"rule_id": rule_id, "followed": True}])

    loss = closed_trade(client, account["id"], nq_id, 20100, 20080, 11, stop=20120)
    client.patch(f"/api/v1/trades/{loss['id']}", json={"playbook_id": playbook["id"]})
    client.put(f"/api/v1/trades/{loss['id']}/rule-checks", json=[{"rule_id": rule_id, "followed": False}])

    r = client.get(
        f"/api/v1/accounts/{account['id']}/analytics/what-if", params={"exclude_rule_breaking": "true"}
    )
    assert r.status_code == 200
    body = r.json()
    assert body["excluded_trade_count"] == 1
    assert len(body["actual"]) == 2
    assert len(body["simulated"]) == 1
    assert body["simulated"][0]["trade_id"] == win["id"]
