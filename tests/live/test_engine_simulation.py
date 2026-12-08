"""Deterministic simulation testing of the multi-strategy paper engine.

Each seed builds a market (3 instruments, 3 sessions, gap opens, crashes),
injects feed faults (dropped bars, duplicated bars) and runs the engine,
checking the risk invariants after *every* bar. The same seed must replay to
byte-identical fills, so any failure is reproducible from its seed alone.
"""

from __future__ import annotations

import math
import random
from datetime import UTC, datetime, timedelta

import pytest

from algotrading.domain import Bar
from algotrading.engine import EngineConfig, MultiStrategyEngine
from algotrading.risk.manager import RiskLimits, RiskManager
from algotrading.strategies import RSI2, Momentum, OpeningRangeBreakout, VWAPReversion

LIMITS = RiskLimits(max_open_positions=2, daily_loss_limit=1_500.0)
TOKENS = (101, 202, 303)


def _market(rng: random.Random) -> list[Bar]:
    bars: list[Bar] = []
    prices = {t: rng.uniform(80, 300) for t in TOKENS}
    for day in range(3):
        for t in TOKENS:  # overnight gap
            prices[t] *= math.exp(rng.gauss(0, 0.03))
        crash_at = rng.randrange(375) if rng.random() < 0.3 else -1
        for minute in range(375):  # 09:15 .. 15:29
            when = datetime(2026, 3, 2 + day, 9, 15, tzinfo=UTC) + timedelta(minutes=minute)
            for t in TOKENS:
                o = prices[t]
                shock = -0.08 if minute == crash_at else rng.gauss(0, 0.003)
                prices[t] = max(1.0, o * math.exp(shock))
                c = prices[t]
                hi, lo = max(o, c) * 1.001, min(o, c) * 0.999
                bar = Bar(t, when, o, hi, lo, c, rng.randint(100, 10_000))
                roll = rng.random()
                if roll < 0.02:
                    continue  # dropped bar (feed gap)
                bars.append(bar)
                if roll > 0.99:
                    bars.append(bar)  # duplicated bar (feed retry)
    return bars


def _run(seed: int) -> tuple[list[tuple], list[str]]:
    rng = random.Random(seed)
    engine = MultiStrategyEngine(
        risk=RiskManager(LIMITS), config=EngineConfig(capital=200_000.0, risk_per_trade=0.02)
    )
    makers = [Momentum, RSI2, VWAPReversion, OpeningRangeBreakout]
    rng.shuffle(makers)
    for token, make in zip(TOKENS, makers, strict=False):
        kwargs = {"trend_filter": None} if make is RSI2 else {}
        engine.add_strategy(make(token, **kwargs))

    violations: list[str] = []
    for bar in _market(rng):
        before = set(engine.portfolio.positions)
        halted_before = engine.risk.halted and engine._date == bar.time.date()
        engine.on_bar(bar)
        after = set(engine.portfolio.positions)
        now = bar.time.time()
        opened = after - before
        if len(after) > LIMITS.max_open_positions:
            violations.append(f"{bar.time} {len(after)} positions > max")
        if opened and halted_before:
            violations.append(f"{bar.time} entry after kill-switch")
        if opened and now >= LIMITS.no_new_trades_after:
            violations.append(f"{bar.time} entry after cutoff")
        if now >= LIMITS.square_off_at and bar.instrument_token in after:
            violations.append(f"{bar.time} {bar.instrument_token} held past square-off")
        if not math.isfinite(engine.equity_curve[-1][1]):
            violations.append(f"{bar.time} non-finite equity")
    fills = [(f.time, f.order.instrument_token, f.order.side, f.quantity, f.fill_price)
             for f in engine.trade_log.fills]  # fmt: skip
    return fills, violations


@pytest.mark.parametrize("seed", range(25))
def test_engine_invariants_hold_under_faults(seed: int) -> None:
    fills, violations = _run(seed)
    assert not violations, f"seed {seed}: {violations[:5]}"
    assert fills, "the simulation should trade"


def test_simulation_is_deterministic() -> None:
    assert _run(7) == _run(7)
