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


def closed_trade(client, account_id, nq_id, entry, exit_, qty, entered_at, exited_at, stop=None):
    payload = {
        "account_id": account_id, "instrument_id": nq_id, "contract_symbol": "NQZ26",
        "side": "buy", "quantity": str(qty), "price": str(entry), "executed_at": entered_at,
    }
    if stop is not None:
        payload["initial_stop"] = str(stop)
    client.post("/api/v1/executions/manual-entry", json=payload)
    r = client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account_id, "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "sell", "quantity": str(qty), "price": str(exit_), "executed_at": exited_at,
        },
    )
    return r.json()


def test_tilt_empty_account(client):
    account = create_account(client)
    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/tilt")
    assert r.status_code == 200
    assert r.json() == []


def test_tilt_account_not_found(client):
    r = client.get("/api/v1/accounts/999/analytics/tilt")
    assert r.status_code == 404


def test_tilt_flags_revenge_trade(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)

    # loss, qty 1
    closed_trade(client, account["id"], nq_id, 20100, 20080, 1, "2026-06-10T14:00:00Z", "2026-06-10T14:05:00Z", stop=20120)
    # entered 5 min later, qty 3 -> above average size, within window -> revenge
    t2 = closed_trade(client, account["id"], nq_id, 20080, 20090, 3, "2026-06-10T14:10:00Z", "2026-06-10T14:15:00Z")

    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/tilt")
    assert r.status_code == 200
    body = r.json()
    assert len(body) == 2
    flag = next(f for f in body if f["trade_id"] == t2["id"])
    assert flag["revenge_flag"] is True
    assert flag["minutes_since_prior_loss"] == 5.0


def test_tilt_flags_consecutive_losses(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)

    for i in range(3):
        hour = 14 + i
        closed_trade(
            client, account["id"], nq_id, 20100, 20080, 1,
            f"2026-06-10T{hour:02d}:00:00Z", f"2026-06-10T{hour:02d}:05:00Z",
        )
    fourth = closed_trade(client, account["id"], nq_id, 20080, 20050, 1, "2026-06-10T18:00:00Z", "2026-06-10T18:05:00Z")

    r = client.get(
        f"/api/v1/accounts/{account['id']}/analytics/tilt",
        params={"consecutive_loss_threshold": 3},
    )
    assert r.status_code == 200
    body = r.json()
    flag = next(f for f in body if f["trade_id"] == fourth["id"])
    assert flag["consecutive_loss_flag"] is True
    assert flag["consecutive_losses_before"] == 3
