from app.analytics.mistake_cost import build_tagged_trades_frame, compute_mistake_cost


def row(trade_id, tag_id, tag_name, r, pnl):
    return dict(trade_id=trade_id, tag_id=tag_id, tag_name=tag_name, r_multiple=r, pnl_account=pnl)


def test_empty_input():
    df = build_tagged_trades_frame([])
    assert compute_mistake_cost(df) == []


def test_aggregates_per_tag():
    records = [
        row(1, 10, "revenge", -1.5, -300),
        row(2, 10, "revenge", -0.5, -100),
        row(3, 11, "oversized", -2.0, -500),
    ]
    df = build_tagged_trades_frame(records)
    result = compute_mistake_cost(df)
    by_id = {r.tag_id: r for r in result}

    assert by_id[10].trade_count == 2
    assert by_id[10].total_r == -2.0
    assert by_id[10].total_pnl == -400
    assert by_id[10].avg_r == -1.0

    assert by_id[11].trade_count == 1
    assert by_id[11].total_r == -2.0


def test_a_trade_with_two_mistake_tags_contributes_to_both():
    records = [
        row(1, 10, "revenge", -1.0, -200),
        row(1, 11, "oversized", -1.0, -200),
    ]
    df = build_tagged_trades_frame(records)
    result = compute_mistake_cost(df)
    assert len(result) == 2
    assert {r.tag_id for r in result} == {10, 11}
    assert all(r.trade_count == 1 for r in result)


def test_sorted_worst_total_r_first():
    records = [
        row(1, 10, "mild", -0.5, -100),
        row(2, 11, "severe", -3.0, -600),
    ]
    df = build_tagged_trades_frame(records)
    result = compute_mistake_cost(df)
    assert [r.tag_id for r in result] == [11, 10]
