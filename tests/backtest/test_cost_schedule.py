"""Exact fee schedule, hand-computed (Zerodha equity, NSE)."""

from __future__ import annotations

import pytest

from algotrading.costs import CostConfig, Product, charges_for_fill
from algotrading.domain import Side


def test_small_intraday_buy_pays_percentage_brokerage_below_cap() -> None:
    c = charges_for_fill(Side.BUY, 100.0, 100, Product.INTRADAY)  # ₹10,000 turnover
    assert c.brokerage == pytest.approx(3.0)  # 0.03%, under the ₹20 cap
    assert c.stt == 0.0
    assert c.exchange == pytest.approx(0.297)
    assert c.sebi == pytest.approx(0.01)
    assert c.gst == pytest.approx(0.18 * (3.0 + 0.297 + 0.01))
    assert c.stamp_duty == pytest.approx(0.3)


def test_delivery_sell_pays_stt_but_no_stamp_or_brokerage() -> None:
    c = charges_for_fill(Side.SELL, 1000.0, 100, Product.DELIVERY)  # ₹1,00,000
    assert (c.brokerage, c.stamp_duty) == (0.0, 0.0)
    assert c.stt == pytest.approx(100.0)
    assert c.gst == pytest.approx(0.18 * (2.97 + 0.1))


def test_delivery_buy_pays_stamp() -> None:
    c = charges_for_fill(Side.BUY, 1000.0, 100, Product.DELIVERY)
    assert c.stamp_duty == pytest.approx(15.0)


def test_custom_delivery_brokerage_rate_scales_with_turnover() -> None:
    cfg = CostConfig(brokerage_delivery_rate=0.001)
    c = charges_for_fill(Side.BUY, 1000.0, 100, Product.DELIVERY, cfg)
    assert c.brokerage == pytest.approx(100.0)
