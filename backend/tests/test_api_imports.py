TRADOVATE_CSV = """Symbol,B/S,Qty,Price,Fill Time,Fill ID,Fee
NQZ26,Buy,1,20000.00,06/10/2026 09:30:00,F1,2.50
NQZ26,Sell,1,20050.00,06/10/2026 10:00:00,F2,2.50
"""


def create_account(client) -> dict:
    r = client.post(
        "/api/v1/accounts",
        json={"name": "Main", "broker": "Tradovate", "kind": "eval", "currency": "USD", "starting_balance": "50000"},
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_preview_then_commit_round_trip(client):
    account = create_account(client)

    preview_resp = client.post(
        "/api/v1/imports/preview",
        data={"account_id": str(account["id"]), "source_timezone": "America/New_York"},
        files={"file": ("fills.csv", TRADOVATE_CSV, "text/csv")},
    )
    assert preview_resp.status_code == 200, preview_resp.text
    preview = preview_resp.json()
    assert preview["source"] == "tradovate"
    assert preview["row_count"] == 2
    assert preview["detected_root_symbols"] == ["NQ"]
    assert preview["duplicate_count"] == 0
    assert all(not row["is_unrecognized_symbol"] and not row["is_duplicate"] for row in preview["rows"])

    commit_resp = client.post(
        "/api/v1/imports/commit",
        json={
            "account_id": account["id"],
            "source": preview["source"],
            "filename": preview["filename"],
            "rows": preview["rows"],
        },
    )
    assert commit_resp.status_code == 200, commit_resp.text
    result = commit_resp.json()
    assert result["imported_count"] == 2
    assert result["skipped_count"] == 0

    trades_resp = client.get(f"/api/v1/trades?account_id={account['id']}")
    trades = trades_resp.json()
    assert len(trades) == 1
    assert trades[0]["status"] == "closed"
    assert trades[0]["root_symbol"] == "NQ"

    execs_resp = client.get(f"/api/v1/executions?account_id={account['id']}&contract_symbol=NQZ26")
    assert len(execs_resp.json()) == 2


def test_preview_rejects_unknown_account(client):
    r = client.post(
        "/api/v1/imports/preview",
        data={"account_id": "999"},
        files={"file": ("fills.csv", TRADOVATE_CSV, "text/csv")},
    )
    assert r.status_code == 422


def test_preview_with_explicit_source_and_undetectable_headers_errors_cleanly(client):
    account = create_account(client)
    r = client.post(
        "/api/v1/imports/preview",
        data={"account_id": str(account["id"])},
        files={"file": ("f.csv", "not,a,known,format\n1,2,3,4\n", "text/csv")},
    )
    assert r.status_code == 422


def test_committing_twice_skips_the_second_time(client):
    account = create_account(client)
    preview = client.post(
        "/api/v1/imports/preview",
        data={"account_id": str(account["id"])},
        files={"file": ("fills.csv", TRADOVATE_CSV, "text/csv")},
    ).json()

    payload = {
        "account_id": account["id"],
        "source": preview["source"],
        "filename": preview["filename"],
        "rows": preview["rows"],
    }
    first = client.post("/api/v1/imports/commit", json=payload).json()
    second = client.post("/api/v1/imports/commit", json=payload).json()

    assert first["imported_count"] == 2
    assert second["imported_count"] == 0
    assert second["skipped_count"] == 2
