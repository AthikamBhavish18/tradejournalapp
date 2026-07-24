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


def test_presign_then_confirm_attachment_round_trip(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    trade = create_trade(client, account["id"], nq_id)

    presign = client.post(
        f"/api/v1/trades/{trade['id']}/attachments/presign",
        json={"filename": "chart.png", "content_type": "image/png", "kind": "entry"},
    )
    assert presign.status_code == 200, presign.text
    body = presign.json()
    assert "upload_url" in body
    assert body["s3_key"].startswith(f"accounts/{account['id']}/trades/{trade['id']}/")
    assert body["s3_key"].endswith(".png")

    created = client.post(
        f"/api/v1/trades/{trade['id']}/attachments",
        json={"s3_key": body["s3_key"], "kind": "entry", "caption": "Entry setup"},
    )
    assert created.status_code == 201, created.text
    attachment = created.json()
    assert attachment["trade_id"] == trade["id"]
    assert attachment["caption"] == "Entry setup"
    assert "view_url" in attachment
    assert body["s3_key"] in attachment["view_url"]

    listed = client.get(f"/api/v1/trades/{trade['id']}/attachments").json()
    assert len(listed) == 1
    assert listed[0]["id"] == attachment["id"]


def test_presign_rejects_unsupported_content_type(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    trade = create_trade(client, account["id"], nq_id)

    r = client.post(
        f"/api/v1/trades/{trade['id']}/attachments/presign",
        json={"filename": "notes.pdf", "content_type": "application/pdf", "kind": "entry"},
    )
    assert r.status_code == 422


def test_presign_unknown_trade_404s(client):
    r = client.post(
        "/api/v1/trades/999/attachments/presign",
        json={"filename": "chart.png", "content_type": "image/png", "kind": "entry"},
    )
    assert r.status_code == 404


def test_delete_attachment(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    trade = create_trade(client, account["id"], nq_id)
    presign = client.post(
        f"/api/v1/trades/{trade['id']}/attachments/presign",
        json={"filename": "chart.png", "content_type": "image/png", "kind": "context"},
    ).json()
    attachment = client.post(
        f"/api/v1/trades/{trade['id']}/attachments", json={"s3_key": presign["s3_key"], "kind": "context"}
    ).json()

    r = client.delete(f"/api/v1/attachments/{attachment['id']}")
    assert r.status_code == 204
    assert client.get(f"/api/v1/trades/{trade['id']}/attachments").json() == []


def test_attachments_ordered_by_sort_order(client):
    account = create_account(client)
    nq_id = nq_instrument_id(client)
    trade = create_trade(client, account["id"], nq_id)

    for i, sort_order in enumerate([2, 0, 1]):
        presign = client.post(
            f"/api/v1/trades/{trade['id']}/attachments/presign",
            json={"filename": f"{i}.png", "content_type": "image/png", "kind": "context"},
        ).json()
        client.post(
            f"/api/v1/trades/{trade['id']}/attachments",
            json={"s3_key": presign["s3_key"], "kind": "context", "sort_order": sort_order},
        )

    listed = client.get(f"/api/v1/trades/{trade['id']}/attachments").json()
    assert [a["sort_order"] for a in listed] == [0, 1, 2]
