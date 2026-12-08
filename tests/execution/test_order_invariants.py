"""Illegal orders and fills cannot be constructed; boundary behaviour of the paper gateway."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

import pytest

from algotrading.domain import Side
from algotrading.execution.gateway import Fill, Order, OrderStatus, OrderType, PaperGateway
from algotrading.execution.order_manager import OrderManager, OrderState, OrderUpdate

NOW = datetime(2026, 1, 1, 10, tzinfo=UTC)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"quantity": 0},
        {"quantity": -5},
        {"order_type": OrderType.LIMIT},  # no limit price
        {"order_type": OrderType.LIMIT, "limit_price": 0.0},
        {"order_type": OrderType.MARKET, "limit_price": 100.0},
    ],
)
def test_illegal_orders_are_unconstructable(kwargs: dict) -> None:
    base = {"instrument_token": 1, "side": Side.BUY, "quantity": 1}
    with pytest.raises(ValueError):
        Order(**(base | kwargs))


def test_illegal_fills_are_unconstructable() -> None:
    order = Order(1, Side.BUY, 1, reference_price=10.0)
    with pytest.raises(ValueError):
        Fill(order, OrderStatus.FILLED, 10.0, 0, NOW, 0.0)
    with pytest.raises(ValueError):
        Fill(order, OrderStatus.REJECTED, 0.0, 1, NOW, 0.0)
    with pytest.raises(ValueError):
        Fill(order, OrderStatus.PENDING, 0.0, 0, NOW, 1.0)


@pytest.mark.parametrize("side", list(Side))
def test_limit_fills_exactly_at_the_limit(side: Side) -> None:
    order = Order(1, side, 5, OrderType.LIMIT, limit_price=100.0, reference_price=100.0)
    fill = PaperGateway().place_order(order, now=NOW)
    assert fill.status is OrderStatus.FILLED and fill.fill_price == 100.0
    assert fill.time == NOW


def test_om_books_a_single_share_increment_and_zero_charges_without_fn() -> None:
    om = OrderManager()
    om.register("o", Order(1, Side.BUY, 2, reference_price=10.0))
    fill = om.on_update(OrderUpdate("o", OrderState.PARTIAL, 1, 10.0, NOW))
    assert fill is not None and fill.quantity == 1 and fill.charges == 0.0


def test_om_warns_only_on_overfill(caplog: pytest.LogCaptureFixture) -> None:
    om = OrderManager()
    om.register("o", Order(1, Side.BUY, 2, reference_price=10.0))
    with caplog.at_level(logging.WARNING):
        om.on_update(OrderUpdate("o", OrderState.COMPLETE, 2, 10.0, NOW))
    assert not caplog.records
    om.register("p", Order(1, Side.BUY, 2, reference_price=10.0))
    with caplog.at_level(logging.WARNING):
        fill = om.on_update(OrderUpdate("p", OrderState.COMPLETE, 3, 10.0, NOW))
    assert fill is not None and fill.quantity == 2
    assert "clamping" in caplog.text


def test_sub_rupee_prices_are_legal_but_zero_is_not() -> None:
    """NSE lists stocks under ₹1; a zero price is never a real fill."""
    order = Order(1, Side.BUY, 1, OrderType.LIMIT, limit_price=0.05, reference_price=0.05)
    fill = PaperGateway(slippage_bps=0).place_order(order, now=NOW)
    assert fill.status is OrderStatus.FILLED and fill.fill_price == 0.05
    with pytest.raises(ValueError):
        Fill(order, OrderStatus.FILLED, 0.0, 1, NOW, 0.0)
