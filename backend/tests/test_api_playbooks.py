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


def create_trade(client, account_id, nq_id) -> dict:
    r = client.post(
        "/api/v1/executions/manual-entry",
        json={
            "account_id": account_id, "instrument_id": nq_id, "contract_symbol": "NQZ26",
            "side": "buy", "quantity": "1", "price": "20000", "executed_at": "2026-06-10T14:30:00Z",
        },
    )
    return r.json()


# ---------------------------------------------------------------------------
# Playbook CRUD
# ---------------------------------------------------------------------------


def test_create_playbook_with_nested_rules(client):
    r = client.post(
        "/api/v1/playbooks",
        json={
            "name": "ORB breakout",
            "description": "Opening range breakout",
            "market": "futures",
            "rules": [{"text": "Wait for 5m range", "sort_order": 0}, {"text": "Stop below range", "sort_order": 1}],
        },
    )
    assert r.status_code == 201, r.text
    playbook = r.json()
    assert playbook["name"] == "ORB breakout"
    assert len(playbook["rules"]) == 2
    assert playbook["rules"][0]["text"] == "Wait for 5m range"


def test_list_and_filter_playbooks_by_active(client):
    client.post("/api/v1/playbooks", json={"name": "Active one", "rules": []})
    inactive = client.post("/api/v1/playbooks", json={"name": "Retired one", "is_active": False, "rules": []}).json()

    active_only = client.get("/api/v1/playbooks?is_active=true").json()
    assert all(p["is_active"] for p in active_only)
    assert inactive["id"] not in [p["id"] for p in active_only]


def test_update_playbook(client):
    playbook = client.post("/api/v1/playbooks", json={"name": "Original", "rules": []}).json()
    r = client.patch(f"/api/v1/playbooks/{playbook['id']}", json={"name": "Renamed", "is_active": False})
    assert r.status_code == 200
    assert r.json()["name"] == "Renamed"
    assert r.json()["is_active"] is False


def test_delete_playbook_not_in_use(client):
    playbook = client.post("/api/v1/playbooks", json={"name": "Unused", "rules": []}).json()
    r = client.delete(f"/api/v1/playbooks/{playbook['id']}")
    assert r.status_code == 204
    assert client.get(f"/api/v1/playbooks/{playbook['id']}").status_code == 404


def test_delete_playbook_in_use_is_blocked(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    trade = create_trade(client, account["id"], nq_id)
    playbook = client.post("/api/v1/playbooks", json={"name": "In use", "rules": []}).json()
    client.patch(f"/api/v1/trades/{trade['id']}", json={"playbook_id": playbook["id"]})

    r = client.delete(f"/api/v1/playbooks/{playbook['id']}")
    assert r.status_code == 422
    assert client.get(f"/api/v1/playbooks/{playbook['id']}").status_code == 200


def test_add_update_delete_playbook_rule(client):
    playbook = client.post("/api/v1/playbooks", json={"name": "P", "rules": []}).json()
    rule = client.post(f"/api/v1/playbooks/{playbook['id']}/rules", json={"text": "New rule", "sort_order": 0}).json()
    assert rule["playbook_id"] == playbook["id"]

    updated = client.patch(f"/api/v1/playbook-rules/{rule['id']}", json={"text": "Edited rule"}).json()
    assert updated["text"] == "Edited rule"

    r = client.delete(f"/api/v1/playbook-rules/{rule['id']}")
    assert r.status_code == 204
    assert client.get(f"/api/v1/playbooks/{playbook['id']}").json()["rules"] == []


def test_deleting_playbook_cascades_its_rules(client):
    playbook = client.post(
        "/api/v1/playbooks", json={"name": "P", "rules": [{"text": "r1", "sort_order": 0}]}
    ).json()
    rule_id = playbook["rules"][0]["id"]
    client.delete(f"/api/v1/playbooks/{playbook['id']}")
    assert client.patch(f"/api/v1/playbook-rules/{rule_id}", json={"text": "x"}).status_code == 404


# ---------------------------------------------------------------------------
# Trade <-> playbook assignment and rule checks
# ---------------------------------------------------------------------------


def test_assign_unknown_playbook_to_trade_rejected(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    trade = create_trade(client, account["id"], nq_id)
    r = client.patch(f"/api/v1/trades/{trade['id']}", json={"playbook_id": 999})
    assert r.status_code == 422


def test_set_and_read_trade_rule_checks(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    trade = create_trade(client, account["id"], nq_id)
    playbook = client.post(
        "/api/v1/playbooks",
        json={"name": "P", "rules": [{"text": "r1", "sort_order": 0}, {"text": "r2", "sort_order": 1}]},
    ).json()
    r1, r2 = playbook["rules"]
    client.patch(f"/api/v1/trades/{trade['id']}", json={"playbook_id": playbook["id"]})

    resp = client.put(
        f"/api/v1/trades/{trade['id']}/rule-checks",
        json=[{"rule_id": r1["id"], "followed": True}, {"rule_id": r2["id"], "followed": False}],
    )
    assert resp.status_code == 200
    checks = resp.json()
    assert {(c["rule_id"], c["followed"]) for c in checks} == {(r1["id"], True), (r2["id"], False)}

    fetched = client.get(f"/api/v1/trades/{trade['id']}/rule-checks").json()
    assert {(c["rule_id"], c["followed"]) for c in fetched} == {(r1["id"], True), (r2["id"], False)}


def test_get_trade_rule_checks_unknown_trade_404s(client):
    assert client.get("/api/v1/trades/999/rule-checks").status_code == 404


def test_rule_checks_require_playbook_assignment(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    trade = create_trade(client, account["id"], nq_id)
    playbook = client.post("/api/v1/playbooks", json={"name": "P", "rules": [{"text": "r1", "sort_order": 0}]}).json()
    rule = playbook["rules"][0]

    r = client.put(f"/api/v1/trades/{trade['id']}/rule-checks", json=[{"rule_id": rule["id"], "followed": True}])
    assert r.status_code == 422  # trade has no playbook assigned yet


def test_rule_checks_reject_rule_from_a_different_playbook(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    trade = create_trade(client, account["id"], nq_id)
    playbook_a = client.post("/api/v1/playbooks", json={"name": "A", "rules": [{"text": "a1", "sort_order": 0}]}).json()
    playbook_b = client.post("/api/v1/playbooks", json={"name": "B", "rules": [{"text": "b1", "sort_order": 0}]}).json()
    client.patch(f"/api/v1/trades/{trade['id']}", json={"playbook_id": playbook_a["id"]})

    r = client.put(
        f"/api/v1/trades/{trade['id']}/rule-checks",
        json=[{"rule_id": playbook_b["rules"][0]["id"], "followed": True}],
    )
    assert r.status_code == 422


def test_reassigning_trade_playbook_clears_stale_rule_checks(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    trade = create_trade(client, account["id"], nq_id)
    playbook_a = client.post("/api/v1/playbooks", json={"name": "A", "rules": [{"text": "a1", "sort_order": 0}]}).json()
    playbook_b = client.post("/api/v1/playbooks", json={"name": "B", "rules": []}).json()

    client.patch(f"/api/v1/trades/{trade['id']}", json={"playbook_id": playbook_a["id"]})
    client.put(
        f"/api/v1/trades/{trade['id']}/rule-checks",
        json=[{"rule_id": playbook_a["rules"][0]["id"], "followed": True}],
    )

    # reassign to a different playbook — the old checks must not linger
    client.patch(f"/api/v1/trades/{trade['id']}", json={"playbook_id": playbook_b["id"]})
    r = client.put(f"/api/v1/trades/{trade['id']}/rule-checks", json=[])
    assert r.status_code == 200
    assert r.json() == []
