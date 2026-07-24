"""Reconciles ORM Execution rows against services.grouping/pnl/session and
persists the result as Trade rows.

This is the adapter layer the Phase 1 domain core was deliberately kept free
of (see grouping.py's docstring): it maps `Execution` -> `ExecutionInput`,
runs the pure grouping/pnl/session functions, and writes `TradeGroup` output
back onto `Trade` rows.

Reconciliation strategy. Recomputing must be idempotent (PRD §2.1), but a
naive "delete everything, reinsert" would also delete the user-entered
fields that live on Trade but aren't derivable from executions — initial_stop,
planned_entry, planned_target, playbook_id, confidence, notes — plus orphan
every attachment/tag/rule-check FK'd to the old trade_id. So instead: match
each freshly-computed TradeGroup to an existing Trade by execution-id overlap
and UPDATE in place (id stable, user fields untouched); insert unmatched
groups as new trades; delete existing trades that no longer overlap with
anything.

Known limitation, in the same spirit as the PRD's trailing-drawdown caveat
(§3): if a retroactively-inserted out-of-order fill causes two previously
separate trades to merge into one continuous position, the overlap match
can only carry forward ONE of the two old trades' user fields (whichever
has the larger overlap) — the other is deleted along with its notes/tags.
This is inherent to supporting historical backfill at all, not a bug; the
practical mitigation is importing in chronological order where possible.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import Side as OrmSide
from app.models.enums import TradeStatus
from app.models.execution import Execution
from app.models.instrument import Instrument
from app.models.trade import Trade
from app.services import grouping as g
from app.services import pnl as p
from app.services import session as s


def _to_execution_input(ex: Execution, root_symbol: str) -> g.ExecutionInput:
    executed_at = ex.executed_at
    if executed_at.tzinfo is None:
        # The column is `timestamptz` (PRD §2.6: always UTC, no exceptions) —
        # a naive value here means the driver didn't round-trip the offset
        # (SQLite's DATETIME type does this; psycopg on real Postgres never
        # does), not that the timestamp is ambiguous. Safe to assume UTC.
        executed_at = executed_at.replace(tzinfo=dt.timezone.utc)
    return g.ExecutionInput(
        id=ex.id,
        account_id=ex.account_id,
        instrument_id=ex.instrument_id,
        root_symbol=root_symbol,
        contract_symbol=ex.contract_symbol,
        side=g.Side(ex.side.value if isinstance(ex.side, OrmSide) else ex.side),
        quantity=ex.quantity,
        price=ex.price,
        executed_at=executed_at,
        external_id=ex.external_id,
    )


def _allocate_costs(group: g.TradeGroup, executions_by_id: dict[int, Execution]) -> tuple[Decimal, Decimal]:
    """Splits an execution's fee/commission across the trades it contributed
    to, proportional to the quantity portion attached to each (matters only
    for a flip-in-one-fill execution split across two trades)."""
    fees = Decimal(0)
    commissions = Decimal(0)
    qty_by_execution: dict[int, Decimal] = defaultdict(Decimal)
    for fill in group.fills:
        qty_by_execution[fill.execution_id] += fill.quantity

    for execution_id, qty_in_group in qty_by_execution.items():
        ex = executions_by_id[execution_id]
        fraction = qty_in_group / ex.quantity
        fees += ex.fee * fraction
        commissions += ex.commission * fraction
    return fees, commissions


def _match_existing_trade(
    group_execution_ids: set[int],
    candidates: list[Trade],
    existing_execution_ids: dict[int, set[int]],
) -> Trade | None:
    best: Trade | None = None
    best_score = 0
    for trade in candidates:
        score = len(group_execution_ids & existing_execution_ids[trade.id])
        if score > best_score:
            best, best_score = trade, score
    return best


def sync_trades_for_contract(db: Session, account_id: int, contract_symbol: str) -> list[Trade]:
    """Regroups every execution for (account_id, contract_symbol) and
    reconciles the result onto Trade rows. Flushes but does not commit —
    the caller owns the transaction."""

    # Voided trades keep their executions attached (audit trail, PRD §2.1)
    # but those executions must stay excluded from every future regroup, or
    # the void wouldn't stick — the next sync would just recreate the trade.
    voided_trade_ids = set(
        db.scalars(
            select(Trade.id).where(
                Trade.account_id == account_id,
                Trade.contract_symbol == contract_symbol,
                Trade.status == TradeStatus.VOIDED,
            )
        )
    )

    all_executions = list(
        db.scalars(
            select(Execution).where(
                Execution.account_id == account_id, Execution.contract_symbol == contract_symbol
            )
        )
    )
    executions = [ex for ex in all_executions if ex.trade_id not in voided_trade_ids]

    if not executions:
        # every non-voided fill for this contract was deleted/moved/voided:
        # clean up any stale non-voided trades, leaving voided ones untouched
        stale = list(
            db.scalars(
                select(Trade).where(
                    Trade.account_id == account_id,
                    Trade.contract_symbol == contract_symbol,
                    Trade.status != TradeStatus.VOIDED,
                )
            )
        )
        for t in stale:
            db.delete(t)
        db.flush()
        return []

    executions_by_id = {ex.id: ex for ex in executions}
    instrument = db.get(Instrument, executions[0].instrument_id)
    assert instrument is not None

    inputs = [_to_execution_input(ex, instrument.root_symbol) for ex in executions]
    groups = g.group_executions(inputs)

    existing_trades = list(
        db.scalars(
            select(Trade).where(
                Trade.account_id == account_id,
                Trade.contract_symbol == contract_symbol,
                Trade.status != TradeStatus.VOIDED,
            )
        )
    )
    existing_execution_ids: dict[int, set[int]] = {
        t.id: {ex.id for ex in executions if ex.trade_id == t.id} for t in existing_trades
    }

    unmatched_existing = list(existing_trades)
    result_trades: list[Trade] = []
    # (trade, execution_ids) pairs to wire up once every trade has a stable PK
    execution_assignments: list[tuple[Trade, list[int]]] = []

    for group in groups:
        group_execution_ids = set(group.execution_ids)
        match = _match_existing_trade(group_execution_ids, unmatched_existing, existing_execution_ids)
        if match is not None:
            unmatched_existing.remove(match)
            trade = match
        else:
            trade = Trade(account_id=account_id, instrument_id=instrument.id)
            db.add(trade)

        fees, commissions = _allocate_costs(group, executions_by_id)
        total_fees = fees + commissions

        session_date = s.determine_session_date(group.opened_at, instrument.day_roll_time, instrument.session_tz)
        session_tag = s.determine_session(group.opened_at, instrument.session_tz)

        econ = p.compute_trade_economics(
            p.TradeEconomicsInput(
                direction=group.direction,
                avg_entry=group.avg_entry,
                avg_exit=group.avg_exit,
                quantity=group.max_quantity,
                instrument=p.InstrumentEconomics(point_value=instrument.point_value, tick_size=instrument.tick_size),
                fees=total_fees,
                commissions=Decimal(0),
                initial_stop=trade.initial_stop,
                planned_entry=trade.planned_entry,
                fx_rate_used=trade.fx_rate_used or Decimal(1),
            )
        )

        trade.root_symbol = instrument.root_symbol
        trade.contract_symbol = contract_symbol
        trade.direction = group.direction
        trade.status = TradeStatus.CLOSED if group.status == "closed" else TradeStatus.OPEN
        trade.opened_at = group.opened_at
        trade.closed_at = group.closed_at
        trade.session_date = session_date
        trade.session = session_tag
        trade.max_quantity = group.max_quantity
        trade.avg_entry = group.avg_entry
        trade.avg_exit = group.avg_exit
        trade.entry_slippage_ticks = econ.entry_slippage_ticks
        trade.entry_slippage_r = econ.entry_slippage_r
        trade.gross_pnl = econ.gross_pnl
        trade.fees = total_fees  # known from fills so far, even while the trade is still open
        trade.pnl_native = econ.pnl_native
        trade.pnl_account = econ.pnl_account
        trade.r_multiple = econ.r_multiple
        trade.hold_seconds = group.hold_seconds

        result_trades.append(trade)
        execution_assignments.append((trade, group.execution_ids))

    for trade in unmatched_existing:
        db.delete(trade)

    db.flush()  # assign PKs to newly-inserted trades before wiring executions to them

    for trade, execution_ids in execution_assignments:
        for execution_id in execution_ids:
            executions_by_id[execution_id].trade_id = trade.id

    db.flush()
    return result_trades


def recompute_trade_economics(db: Session, trade: Trade) -> Trade:
    """Recomputes only the derived economics (r_multiple, entry slippage,
    P&L) after a user edits initial_stop/planned_entry — no execution
    changed, so this skips the full grouping pass."""
    instrument = db.get(Instrument, trade.instrument_id)
    assert instrument is not None
    econ = p.compute_trade_economics(
        p.TradeEconomicsInput(
            direction=trade.direction,
            avg_entry=trade.avg_entry,
            avg_exit=trade.avg_exit,
            quantity=trade.max_quantity,
            instrument=p.InstrumentEconomics(point_value=instrument.point_value, tick_size=instrument.tick_size),
            fees=trade.fees or Decimal(0),
            commissions=Decimal(0),
            initial_stop=trade.initial_stop,
            planned_entry=trade.planned_entry,
            fx_rate_used=trade.fx_rate_used or Decimal(1),
        )
    )
    trade.gross_pnl = econ.gross_pnl
    trade.pnl_native = econ.pnl_native
    trade.pnl_account = econ.pnl_account
    trade.r_multiple = econ.r_multiple
    trade.entry_slippage_ticks = econ.entry_slippage_ticks
    trade.entry_slippage_r = econ.entry_slippage_r
    return trade
