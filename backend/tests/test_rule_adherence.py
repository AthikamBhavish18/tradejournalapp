from app.analytics.rule_adherence import build_checks_frame, compute_playbook_adherence, compute_rule_adherence


def check(trade_id, playbook_id, playbook_name, rule_id, rule_text, followed, r_multiple, pnl_account):
    return dict(
        trade_id=trade_id, playbook_id=playbook_id, playbook_name=playbook_name,
        rule_id=rule_id, rule_text=rule_text, followed=followed, r_multiple=r_multiple, pnl_account=pnl_account,
    )


def test_build_checks_frame_empty_is_safe():
    df = build_checks_frame([])
    assert df.empty
    assert "is_win" in df.columns


def test_compute_rule_adherence_splits_by_followed_flag():
    records = [
        check(1, 1, "ORB", 10, "Wait for range", True, 2.0, 800),
        check(2, 1, "ORB", 10, "Wait for range", True, 1.0, 400),
        check(3, 1, "ORB", 10, "Wait for range", False, -1.5, -600),
        check(4, 1, "ORB", 11, "Stop below range", True, 2.0, 800),
    ]
    df = build_checks_frame(records)
    rows = compute_rule_adherence(df)
    by_id = {r.rule_id: r for r in rows}

    rule10 = by_id[10]
    assert rule10.rule_text == "Wait for range"
    assert rule10.followed.trade_count == 2
    assert rule10.followed.avg_r == 1.5
    assert rule10.broke.trade_count == 1
    assert rule10.broke.avg_r == -1.5

    rule11 = by_id[11]
    assert rule11.followed.trade_count == 1
    assert rule11.broke.trade_count == 0
    assert rule11.broke.avg_r is None  # no broken trades for this rule — never fabricate a number


def test_compute_rule_adherence_empty_frame():
    assert compute_rule_adherence(build_checks_frame([])) == []


def test_compute_playbook_adherence_collapses_to_one_verdict_per_trade():
    # trade 1: two rules, both followed -> "followed"
    # trade 2: two rules, one broken -> "broke"
    records = [
        check(1, 1, "ORB", 10, "Rule A", True, 2.0, 800),
        check(1, 1, "ORB", 11, "Rule B", True, 2.0, 800),
        check(2, 1, "ORB", 10, "Rule A", True, -1.0, -400),
        check(2, 1, "ORB", 11, "Rule B", False, -1.0, -400),
    ]
    df = build_checks_frame(records)
    rows = compute_playbook_adherence(df)
    assert len(rows) == 1
    playbook = rows[0]
    assert playbook.playbook_name == "ORB"
    assert playbook.followed.trade_count == 1
    assert playbook.followed.avg_r == 2.0
    assert playbook.broke.trade_count == 1
    assert playbook.broke.avg_r == -1.0


def test_compute_playbook_adherence_separates_multiple_playbooks():
    records = [
        check(1, 1, "ORB", 10, "Rule A", True, 1.0, 100),
        check(2, 2, "Reversal", 20, "Rule X", True, 3.0, 300),
    ]
    df = build_checks_frame(records)
    rows = compute_playbook_adherence(df)
    assert {r.playbook_name for r in rows} == {"ORB", "Reversal"}


def test_compute_playbook_adherence_empty_frame():
    assert compute_playbook_adherence(build_checks_frame([])) == []
