"""Contract every concrete Strategy must satisfy (backtest == live, no lookahead).

Adding a Strategy subclass without registering a factory here fails the suite,
so new strategies automatically get these checks.
"""

from __future__ import annotations

import importlib
import inspect
import math
import pkgutil
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest

import algotrading.strategies as strategies_pkg
from algotrading.domain import Bar, Signal, SignalType
from algotrading.strategies import (
    RSI2,
    EnsembleStrategy,
    Member,
    MLStrategy,
    Momentum,
    MovingAverageCrossover,
    OpeningRangeBreakout,
    Supertrend,
    VWAPReversion,
)
from algotrading.strategies.base import Strategy

TOKEN = 42


class _ConstScorer:
    def predict_proba_one(self, features: list[float]) -> float:
        return 0.5 + 0.4 * math.tanh(sum(features))


FACTORIES: dict[type[Strategy], Callable[[], Strategy]] = {
    OpeningRangeBreakout: lambda: OpeningRangeBreakout(TOKEN),
    Momentum: lambda: Momentum(TOKEN, lookback=5),
    MovingAverageCrossover: lambda: MovingAverageCrossover(TOKEN, fast=3, slow=8),
    RSI2: lambda: RSI2(TOKEN, trend_filter=None),
    Supertrend: lambda: Supertrend(TOKEN, period=5),
    VWAPReversion: lambda: VWAPReversion(TOKEN, band=0.002),
    EnsembleStrategy: lambda: EnsembleStrategy(
        TOKEN, [Member(Momentum(TOKEN, lookback=5)), Member(RSI2(TOKEN, trend_filter=None))]
    ),
    MLStrategy: lambda: MLStrategy(TOKEN, _ConstScorer()),
}


def _concrete_strategies() -> set[type[Strategy]]:
    for mod in pkgutil.iter_modules(strategies_pkg.__path__):
        importlib.import_module(f"{strategies_pkg.__name__}.{mod.name}")
    found: set[type[Strategy]] = set()
    todo = list(Strategy.__subclasses__())
    while todo:
        cls = todo.pop()
        todo += cls.__subclasses__()
        if cls.__module__.startswith("algotrading.") and not inspect.isabstract(cls):
            found.add(cls)
    return found


def _bars(n: int = 400) -> list[Bar]:
    """Two sessions of 1-min bars with trend, reversal and chop."""
    out, price = [], 100.0
    for i in range(n):
        day, minute = divmod(i, 200)
        t = datetime(2026, 1, 5 + day, 9, 15, tzinfo=UTC) + timedelta(minutes=minute)
        price *= 1 + 0.004 * math.sin(i / 9) + (0.002 if i % 50 < 25 else -0.002)
        hi, lo = price * 1.002, price * 0.998
        out.append(Bar(TOKEN, t, price, hi, lo, price, 1000 + 10 * (i % 13)))
    return out


def _signals(strategy: Strategy, bars: list[Bar]) -> list[tuple[int, Signal]]:
    strategy.reset()
    return [(i, s) for i, b in enumerate(bars) if (s := strategy.on_bar(b)) is not None]


def test_every_strategy_is_registered_and_exported() -> None:
    concrete = _concrete_strategies()
    missing = concrete - set(FACTORIES)
    assert not missing, f"register a factory for {missing} in this file"
    unexported = {c.__name__ for c in concrete} - set(strategies_pkg.__all__)
    assert not unexported, f"export {unexported} from algotrading.strategies"


@pytest.mark.parametrize("cls", list(FACTORIES), ids=lambda c: c.__name__)
def test_strategy_contract(cls: type[Strategy]) -> None:
    bars = _bars()
    strategy = FACTORIES[cls]()
    first = _signals(strategy, bars)

    # reset() fully clears state: a replay is identical (backtest == live).
    assert _signals(strategy, bars) == first

    # No lookahead: signals up to bar k don't change when later bars are absent.
    cut = len(bars) // 2
    prefix = _signals(FACTORIES[cls](), bars[:cut])
    assert prefix == [(i, s) for i, s in first if i < cut]

    for i, sig in first:
        assert sig.instrument_token == TOKEN
        assert sig.time == bars[i].time, "signals are stamped with the bar that produced them"
        assert sig.price is None or math.isfinite(sig.price)

    # Entries and exits alternate (a flat strategy never exits, never double-enters).
    kinds = [s.type for _, s in first]
    for a, b in zip(kinds, kinds[1:], strict=False):
        assert a != b, f"{cls.__name__} emitted two {a} signals in a row"
    if kinds:
        assert kinds[0] is SignalType.ENTRY


@pytest.mark.parametrize("cls", list(FACTORIES), ids=lambda c: c.__name__)
def test_strategy_survives_flat_prices(cls: type[Strategy]) -> None:
    """Zero variance (halted stock / circuit lock) must not divide by zero."""
    t0 = datetime(2026, 1, 5, 9, 15, tzinfo=UTC)
    flat = [Bar(TOKEN, t0 + timedelta(minutes=i), 100, 100, 100, 100, 0) for i in range(300)]
    _signals(FACTORIES[cls](), flat)
