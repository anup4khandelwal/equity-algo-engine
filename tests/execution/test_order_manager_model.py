"""Bounded model checking of the OrderManager state machine.

Every sequence of broker updates up to DEPTH (all states × cumulative fills
0..QTY+1, so including impossible over-fills and out-of-order delivery) is
replayed, and the invariants below are checked after every step. This is the
TLA+-style check done in plain Python: small model, exhaustive, minimal traces.
"""

from __future__ import annotations

import itertools
import math
from datetime import UTC, datetime

from algotrading.domain import Side
from algotrading.execution.gateway import Order
from algotrading.execution.order_manager import OrderManager, OrderState, OrderUpdate

QTY = 3
DEPTH = 3
T = datetime(2026, 1, 1, tzinfo=UTC)
TERMINAL = {OrderState.COMPLETE, OrderState.REJECTED, OrderState.CANCELLED}
EVENTS = [(s, f) for s in OrderState for f in range(QTY + 2)]


def _check(seq: tuple[tuple[OrderState, int], ...]) -> str | None:
    om = OrderManager(charge_fn=lambda *_: 1.0)
    om.register("o", Order(7, Side.BUY, QTY, reference_price=100.0))
    emitted, was_terminal = 0, False
    for status, filled in seq:
        fill = om.on_update(OrderUpdate("o", status, filled, 100.0 + filled, T))
        if fill is not None:
            if fill.quantity <= 0 or not math.isfinite(fill.fill_price):
                return "degenerate fill"
            emitted += fill.quantity
        if emitted > QTY:
            return "over-fill: more booked than ordered"
        if emitted != om.net_positions().get(7, 0):
            return "emitted fills disagree with net position"
        if was_terminal and om.state("o") not in TERMINAL:
            return "terminal state reopened"
        was_terminal = om.state("o") in TERMINAL
        if was_terminal and "o" in om.open_order_ids():
            return "terminal order listed as open"
    return None


def test_order_manager_invariants_hold_for_every_update_sequence() -> None:
    explored = 0
    for depth in range(1, DEPTH + 1):
        for seq in itertools.product(EVENTS, repeat=depth):
            explored += 1
            problem = _check(seq)
            assert problem is None, f"{problem}: {[(s.value, f) for s, f in seq]}"
    assert explored == sum(len(EVENTS) ** d for d in range(1, DEPTH + 1))
