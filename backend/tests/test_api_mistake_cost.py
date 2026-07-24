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


def create_tag(client, name, kind="mistake", color="#dc2626") -> dict:
    r = client.post("/api/v1/tags", json={"name": name, "kind": kind, "color": color})
    assert r.status_code == 201, r.text
    return r.json()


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


def test_mistake_cost_empty_account(client):
    account = create_account(client)
    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/mistake-cost")
    assert r.status_code == 200
    assert r.json() == []


def test_mistake_cost_account_not_found(client):
    r = client.get("/api/v1/accounts/999/analytics/mistake-cost")
    assert r.status_code == 404


def test_mistake_cost_aggregates_losses_by_tag(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    revenge = create_tag(client, "revenge")

    loss1 = closed_trade(client, account["id"], nq_id, 20100, 20080, 10, stop=20120)
    loss2 = closed_trade(client, account["id"], nq_id, 20100, 20070, 11, stop=20120)
    client.put(f"/api/v1/trades/{loss1['id']}/tags", json=[revenge["id"]])
    client.put(f"/api/v1/trades/{loss2['id']}/tags", json=[revenge["id"]])

    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/mistake-cost")
    assert r.status_code == 200
    body = r.json()
    assert len(body) == 1
    assert body[0]["tag_name"] == "revenge"
    assert body[0]["trade_count"] == 2
    assert body[0]["total_r"] < 0


def test_mistake_cost_excludes_non_mistake_tags(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    setup_tag = create_tag(client, "ORB", kind="setup", color="#22c55e")

    trade = closed_trade(client, account["id"], nq_id, 20000, 20050, 10)
    client.put(f"/api/v1/trades/{trade['id']}/tags", json=[setup_tag["id"]])

    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/mistake-cost")
    assert r.json() == []
