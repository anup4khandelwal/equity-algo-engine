"""Differential test: the backtester and the live paper engine must agree.

Same strategy, same bars, same costs and slippage → identical fills and net P&L.
Risk limits are opened up because the simulator deliberately has none.
"""

from __future__ import annotations

import math
import random
from datetime import UTC, datetime, time, timedelta

import pytest

from algotrading.backtest.simulator import BacktestConfig, run
from algotrading.domain import Bar
from algotrading.engine import EngineConfig, PaperTradingEngine
from algotrading.risk.manager import RiskLimits, RiskManager
from tests.strategies.test_strategy_contract import FACTORIES, TOKEN

QTY = 10


def _random_walk(seed: int, days: int = 4) -> list[Bar]:
    rng, out, price = random.Random(seed), [], 100.0
    for d in range(days):
        for m in range(370):
            t = datetime(2026, 1, 5 + d, 9, 15, tzinfo=UTC) + timedelta(minutes=m)
            o = price
            price *= math.exp(rng.gauss(0, 0.002))
            hi, lo = max(o, price) * 1.0005, min(o, price) * 0.9995
            out.append(Bar(TOKEN, t, o, hi, lo, price, rng.randint(100, 5000)))
    return out


@pytest.mark.parametrize("seed", range(4))
@pytest.mark.parametrize("cls", list(FACTORIES), ids=lambda c: c.__name__)
def test_backtest_and_live_engine_agree(cls: type, seed: int) -> None:
    bars = _random_walk(seed)
    result = run(FACTORIES[cls](), bars, BacktestConfig(quantity=QTY, slippage_bps=1.0))

    never = time(23, 59)
    limits = RiskLimits(1_000, 1e18, no_new_trades_after=never, square_off_at=never)
    engine = PaperTradingEngine(
        FACTORIES[cls](),
        risk=RiskManager(limits),
        config=EngineConfig(fixed_quantity=QTY, use_atr_sizing=False),
    )
    for bar in bars:
        engine.on_bar(bar)

    open_at_end = len(engine.portfolio.positions)
    assert len(engine.trade_log.fills) == 2 * len(result.trades) + open_at_end
    realised = sum(t.net_pnl for t in result.trades)
    open_entry_costs = sum(f.charges for f in engine.trade_log.fills[2 * len(result.trades) :])
    assert engine.portfolio.realized_pnl + open_entry_costs == pytest.approx(realised, abs=1e-6)
