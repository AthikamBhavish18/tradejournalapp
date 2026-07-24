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


def closed_trade(client, account_id, nq_id, entry, exit_, day, stop):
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


def test_rule_adherence_empty_account(client):
    account = create_account(client)
    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/rule-adherence")
    assert r.status_code == 200
    assert r.json() == {"by_rule": [], "by_playbook": []}


def test_rule_adherence_splits_followed_vs_broken(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    playbook = client.post(
        "/api/v1/playbooks",
        json={"name": "ORB", "rules": [{"text": "Wait for range", "sort_order": 0}]},
    ).json()
    rule_id = playbook["rules"][0]["id"]

    # winner, rule followed
    win = closed_trade(client, account["id"], nq_id, 20000, 20050, 10, 19980)
    client.patch(f"/api/v1/trades/{win['id']}", json={"playbook_id": playbook["id"]})
    client.put(f"/api/v1/trades/{win['id']}/rule-checks", json=[{"rule_id": rule_id, "followed": True}])

    # loser, rule broken
    loss = closed_trade(client, account["id"], nq_id, 20100, 20080, 11, 20120)
    client.patch(f"/api/v1/trades/{loss['id']}", json={"playbook_id": playbook["id"]})
    client.put(f"/api/v1/trades/{loss['id']}/rule-checks", json=[{"rule_id": rule_id, "followed": False}])

    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/rule-adherence")
    assert r.status_code == 200
    body = r.json()

    assert len(body["by_rule"]) == 1
    rule_row = body["by_rule"][0]
    assert rule_row["rule_text"] == "Wait for range"
    assert rule_row["followed"]["trade_count"] == 1
    assert rule_row["followed"]["avg_r"] == 2.5
    assert rule_row["broke"]["trade_count"] == 1
    assert rule_row["broke"]["avg_r"] == -1.0

    assert len(body["by_playbook"]) == 1
    pb_row = body["by_playbook"][0]
    assert pb_row["playbook_name"] == "ORB"
    assert pb_row["followed"]["trade_count"] == 1
    assert pb_row["broke"]["trade_count"] == 1


def test_rule_adherence_excludes_trades_with_no_checks_recorded(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    playbook = client.post(
        "/api/v1/playbooks", json={"name": "ORB", "rules": [{"text": "r1", "sort_order": 0}]}
    ).json()
    trade = closed_trade(client, account["id"], nq_id, 20000, 20050, 10, 19980)
    client.patch(f"/api/v1/trades/{trade['id']}", json={"playbook_id": playbook["id"]})
    # note: no rule-checks PUT — trade was never reviewed

    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/rule-adherence")
    assert r.json() == {"by_rule": [], "by_playbook": []}


def test_rule_adherence_excludes_voided_trades(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    playbook = client.post(
        "/api/v1/playbooks", json={"name": "ORB", "rules": [{"text": "r1", "sort_order": 0}]}
    ).json()
    rule_id = playbook["rules"][0]["id"]
    trade = closed_trade(client, account["id"], nq_id, 20000, 20050, 10, 19980)
    client.patch(f"/api/v1/trades/{trade['id']}", json={"playbook_id": playbook["id"]})
    client.put(f"/api/v1/trades/{trade['id']}/rule-checks", json=[{"rule_id": rule_id, "followed": True}])
    client.post(f"/api/v1/trades/{trade['id']}/void", json={"void_reason": "test"})

    r = client.get(f"/api/v1/accounts/{account['id']}/analytics/rule-adherence")
    assert r.json() == {"by_rule": [], "by_playbook": []}
