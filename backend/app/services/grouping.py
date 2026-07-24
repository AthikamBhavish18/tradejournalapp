"""Trade grouping algorithm — PRD §2.2.

Pure, DB-free domain logic on purpose: this is the single highest-stakes
piece of the whole app (PRD §7, "Phase 1 ... is the wrong place to move
fast"), and it needs to be exhaustively testable — including with
hypothesis-generated random fill sequences — without a database in the loop.
The API/persistence layer maps ORM `Execution` rows to `ExecutionInput` and
writes `TradeGroup` output back onto `Trade` rows; it does not belong here.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Hashable, Literal


class Side(str, Enum):
    BUY = "buy"
    SELL = "sell"


@dataclass(frozen=True)
class ExecutionInput:
    """Normalised shape of one immutable fill, ready for grouping."""

    id: Hashable
    account_id: Hashable
    instrument_id: Hashable
    root_symbol: str
    contract_symbol: str
    side: Side
    quantity: Decimal
    price: Decimal
    executed_at: dt.datetime
    external_id: str | None = None

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise ValueError(f"execution {self.id}: quantity must be positive, got {self.quantity}")
        if self.price <= 0:
            raise ValueError(f"execution {self.id}: price must be positive, got {self.price}")
        if self.executed_at.tzinfo is None:
            raise ValueError(f"execution {self.id}: executed_at must be timezone-aware (PRD §2.6)")

    @property
    def signed_qty(self) -> Decimal:
        return self.quantity if self.side == Side.BUY else -self.quantity

    def _sort_key(self) -> tuple:
        # PRD §2.2: "sort by (executed_at, external_id) before grouping".
        # `id` is appended as a final, deterministic tiebreak so that two fills
        # sharing a timestamp and lacking an external_id still group the same
        # way on every run — required for the idempotency guarantee in §2.1.
        return (self.executed_at, self.external_id or "", self.id)


@dataclass(frozen=True)
class TradeFill:
    """A (possibly partial) attachment of one execution to one trade.

    Partial happens exactly once per flip-in-one-fill (PRD §2.2): the
    execution that flattens the old position and opens the new one is split
    across two fills, each carrying only the quantity portion relevant to its
    trade, so avg_entry/avg_exit stay correctly quantity-weighted.
    """

    execution_id: Hashable
    role: Literal["open", "close"]
    quantity: Decimal
    price: Decimal
    executed_at: dt.datetime


@dataclass
class TradeGroup:
    account_id: Hashable
    instrument_id: Hashable
    root_symbol: str
    contract_symbol: str
    direction: Literal[1, -1]
    status: Literal["open", "closed"]
    opened_at: dt.datetime
    closed_at: dt.datetime | None
    max_quantity: Decimal
    avg_entry: Decimal
    avg_exit: Decimal | None
    fills: list[TradeFill] = field(default_factory=list)

    @property
    def execution_ids(self) -> list[Hashable]:
        seen: list[Hashable] = []
        for f in self.fills:
            if f.execution_id not in seen:
                seen.append(f.execution_id)
        return seen

    @property
    def hold_seconds(self) -> int | None:
        if self.closed_at is None:
            return None
        return int((self.closed_at - self.opened_at).total_seconds())

    @property
    def exit_legs(self) -> list[TradeFill]:
        """[1.1] PRD §2.2 — the shape of a scaled exit, not just its blended average."""
        return [f for f in self.fills if f.role == "close"]


class _TradeBuilder:
    """Mutable accumulator for one open-to-flat trade, used only inside group_executions."""

    def __init__(self, account_id: Hashable, instrument_id: Hashable, root_symbol: str, contract_symbol: str,
                 direction: Literal[1, -1], opened_at: dt.datetime, initial_position: Decimal) -> None:
        self.account_id = account_id
        self.instrument_id = instrument_id
        self.root_symbol = root_symbol
        self.contract_symbol = contract_symbol
        self.direction = direction
        self.opened_at = opened_at
        self.fills: list[TradeFill] = []
        self.max_quantity = abs(initial_position)

    def add_fill(self, execution_id: Hashable, role: Literal["open", "close"], quantity: Decimal,
                 price: Decimal, executed_at: dt.datetime, position_after: Decimal) -> None:
        self.fills.append(TradeFill(execution_id, role, quantity, price, executed_at))
        self.max_quantity = max(self.max_quantity, abs(position_after))

    def _weighted_avg(self, role: Literal["open", "close"]) -> Decimal | None:
        legs = [f for f in self.fills if f.role == role]
        if not legs:
            return None
        total_qty = sum((f.quantity for f in legs), Decimal(0))
        weighted = sum((f.quantity * f.price for f in legs), Decimal(0))
        return weighted / total_qty

    def finalize(self, closed_at: dt.datetime | None) -> TradeGroup:
        status = "closed" if closed_at is not None else "open"
        return TradeGroup(
            account_id=self.account_id,
            instrument_id=self.instrument_id,
            root_symbol=self.root_symbol,
            contract_symbol=self.contract_symbol,
            direction=self.direction,
            status=status,
            opened_at=self.opened_at,
            closed_at=closed_at,
            max_quantity=self.max_quantity,
            avg_entry=self._weighted_avg("open"),
            avg_exit=self._weighted_avg("close"),
            fills=self.fills,
        )


def _sign(x: Decimal) -> int:
    return 1 if x > 0 else (-1 if x < 0 else 0)


def _group_one_partition(executions: list[ExecutionInput]) -> list[TradeGroup]:
    """Runs the walk from PRD §2.2 over executions already filtered to one
    (account_id, contract_symbol) pair."""
    executions = sorted(executions, key=lambda e: e._sort_key())

    trades: list[TradeGroup] = []
    position = Decimal(0)
    builder: _TradeBuilder | None = None

    for ex in executions:
        signed_qty = ex.signed_qty
        if position == 0:
            builder = _TradeBuilder(
                account_id=ex.account_id,
                instrument_id=ex.instrument_id,
                root_symbol=ex.root_symbol,
                contract_symbol=ex.contract_symbol,
                direction=1 if signed_qty > 0 else -1,
                opened_at=ex.executed_at,
                initial_position=Decimal(0),
            )

        assert builder is not None
        new_position = position + signed_qty

        flips = position != 0 and new_position != 0 and _sign(position) != _sign(new_position)
        if flips:
            # Split the execution: the portion that flattens the current
            # trade, and the remainder that opens the next one (PRD §2.2).
            closing_qty = abs(position)
            remainder_qty = abs(new_position)

            builder.add_fill(ex.id, "close", closing_qty, ex.price, ex.executed_at, position_after=Decimal(0))
            trades.append(builder.finalize(closed_at=ex.executed_at))

            builder = _TradeBuilder(
                account_id=ex.account_id,
                instrument_id=ex.instrument_id,
                root_symbol=ex.root_symbol,
                contract_symbol=ex.contract_symbol,
                direction=1 if new_position > 0 else -1,
                opened_at=ex.executed_at,
                initial_position=Decimal(0),
            )
            builder.add_fill(ex.id, "open", remainder_qty, ex.price, ex.executed_at, position_after=new_position)
            position = new_position
            continue

        role: Literal["open", "close"] = "open" if position == 0 or _sign(signed_qty) == _sign(position) else "close"
        builder.add_fill(ex.id, role, ex.quantity, ex.price, ex.executed_at, position_after=new_position)
        position = new_position

        if position == 0:
            trades.append(builder.finalize(closed_at=ex.executed_at))
            builder = None

    if builder is not None:
        # Still open at the end of the input (PRD §2.2: "still open at import time").
        trades.append(builder.finalize(closed_at=None))

    return trades


def group_executions(executions: list[ExecutionInput]) -> list[TradeGroup]:
    """Groups a batch of executions into trades, per (account_id, contract_symbol).

    Idempotent: re-running this over the same execution set — in any input
    order — produces identical trades (PRD §2.1), because each partition is
    re-sorted deterministically before the walk.
    """
    partitions: dict[tuple[Hashable, str], list[ExecutionInput]] = {}
    for ex in executions:
        partitions.setdefault((ex.account_id, ex.contract_symbol), []).append(ex)

    trades: list[TradeGroup] = []
    for key in sorted(partitions.keys(), key=lambda k: (str(k[0]), k[1])):
        trades.extend(_group_one_partition(partitions[key]))
    return trades
