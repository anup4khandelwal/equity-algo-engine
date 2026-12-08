"""Property test: the position book agrees with plain cash-flow accounting.

For any sequence of fills (adds, partial closes, flips, several instruments),
realised + unrealised P&L must equal -sum(signed qty * price) - charges +
net qty * mark, and each position must equal the signed sum of its fills.
Seeded stdlib randomness keeps it reproducible without extra dependencies.
"""

from __future__ import annotations

import random
from datetime import UTC, datetime

import pytest

from algotrading.domain import Side
from algotrading.execution.gateway import Fill, Order, OrderStatus
from algotrading.execution.portfolio import Portfolio

T = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize("seed", range(200))
def test_book_matches_cash_flow(seed: int) -> None:
    rng = random.Random(seed)
    book = Portfolio()
    cash: dict[int, float] = {}
    net: dict[int, int] = {}
    charges = 0.0
    for _ in range(rng.randint(1, 40)):
        token = rng.choice([1, 2, 3])
        side = rng.choice(list(Side))
        qty = rng.randint(1, 50)
        price = round(rng.uniform(50, 150), 2)
        fee = round(rng.uniform(0, 5), 2)
        book.apply_fill(
            Fill(
                Order(token, side, qty, reference_price=price),
                OrderStatus.FILLED,
                price,
                qty,
                T,
                fee,
            )
        )
        sign = 1 if side is Side.BUY else -1
        cash[token] = cash.get(token, 0.0) - sign * qty * price
        net[token] = net.get(token, 0) + sign * qty
        charges += fee

    marks = {t: round(rng.uniform(50, 150), 2) for t in (1, 2, 3)}
    expected = sum(cash.values()) - charges + sum(q * marks[t] for t, q in net.items())
    assert book.day_pnl(marks) == pytest.approx(expected, abs=1e-6)
    assert book.total_charges == pytest.approx(charges)
    held = {t: p.sign * p.quantity for t, p in book.positions.items()}
    assert held == {t: q for t, q in net.items() if q != 0}
    assert all(p.quantity > 0 for p in book.positions.values())
