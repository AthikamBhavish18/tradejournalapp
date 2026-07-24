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


def closed_trade(client, account_id, nq_id, entry, exit_, day):
    client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account_id, "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "buy", "quantity": "1", "price": str(entry), "executed_at": f"2026-06-{day:02d}T14:30:00Z",
        },
    )
    r = client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account_id, "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "sell", "quantity": "1", "price": str(exit_), "executed_at": f"2026-06-{day:02d}T15:00:00Z",
        },
    )
    return r.json()


def test_execution_list_filters_by_trade_id_when_multiple_trades_share_a_contract(client):
    """A contract flattens and reopens — three separate flat-to-flat trades
    can share the same contract_symbol. contract_symbol alone must not leak
    another trade's fills onto this one's execution list."""
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    trade1 = closed_trade(client, account["id"], nq_id, 20000, 20050, 10)
    trade2 = closed_trade(client, account["id"], nq_id, 20100, 20080, 11)

    by_contract = client.get(f"/api/v1/executions?account_id={account['id']}&contract_symbol=NQZ26").json()
    assert len(by_contract) == 4  # both trades' fills

    scoped_to_trade1 = client.get(f"/api/v1/executions?trade_id={trade1['id']}").json()
    assert len(scoped_to_trade1) == 2
    assert all(e["trade_id"] == trade1["id"] for e in scoped_to_trade1)

    scoped_to_trade2 = client.get(f"/api/v1/executions?trade_id={trade2['id']}").json()
    assert len(scoped_to_trade2) == 2
    assert all(e["trade_id"] == trade2["id"] for e in scoped_to_trade2)
