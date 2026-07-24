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


def test_get_trade_tags_empty(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    trade = closed_trade(client, account["id"], nq_id, 20000, 20050, 10)
    r = client.get(f"/api/v1/trades/{trade['id']}/tags")
    assert r.status_code == 200
    assert r.json() == []


def test_get_trade_tags_trade_not_found(client):
    r = client.get("/api/v1/trades/999/tags")
    assert r.status_code == 404


def test_set_trade_tags_round_trip(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    trade = closed_trade(client, account["id"], nq_id, 20000, 20050, 10)
    tag1 = create_tag(client, "revenge")
    tag2 = create_tag(client, "oversized")

    r = client.put(f"/api/v1/trades/{trade['id']}/tags", json=[tag1["id"], tag2["id"]])
    assert r.status_code == 200
    names = {t["name"] for t in r.json()}
    assert names == {"revenge", "oversized"}

    r = client.get(f"/api/v1/trades/{trade['id']}/tags")
    assert {t["name"] for t in r.json()} == {"revenge", "oversized"}


def test_set_trade_tags_replaces_prior_set(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    trade = closed_trade(client, account["id"], nq_id, 20000, 20050, 10)
    tag1 = create_tag(client, "revenge")
    tag2 = create_tag(client, "oversized")

    client.put(f"/api/v1/trades/{trade['id']}/tags", json=[tag1["id"]])
    r = client.put(f"/api/v1/trades/{trade['id']}/tags", json=[tag2["id"]])
    assert r.status_code == 200
    names = {t["name"] for t in r.json()}
    assert names == {"oversized"}


def test_set_trade_tags_rejects_unknown_tag_id(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    trade = closed_trade(client, account["id"], nq_id, 20000, 20050, 10)
    r = client.put(f"/api/v1/trades/{trade['id']}/tags", json=[9999])
    assert r.status_code == 422


def test_set_trade_tags_trade_not_found(client):
    tag = create_tag(client, "revenge")
    r = client.put("/api/v1/trades/999/tags", json=[tag["id"]])
    assert r.status_code == 404
