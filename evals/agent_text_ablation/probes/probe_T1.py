"""Hidden probes for T1 (BollingerReversion). One point per test."""

from __future__ import annotations

import inspect
import math
import random
from datetime import UTC, datetime, timedelta

import numpy as np

TOKEN = 9


def _bars(closes: list[float]) -> list:
    from algotrading.strategies.base import Bar

    t0 = datetime(2026, 2, 2, tzinfo=UTC)
    return [Bar(TOKEN, t0 + timedelta(days=i), c, c, c, c, 1000) for i, c in enumerate(closes)]


def _run(strategy: object, closes: list[float]) -> list[tuple[int, object]]:
    strategy.reset()
    return [(i, s) for i, b in enumerate(_bars(closes)) if (s := strategy.on_bar(b)) is not None]


def _make(**kw: float) -> object:
    from algotrading.strategies import BollingerReversion

    return BollingerReversion(TOKEN, **kw)


def test_exported_subclass_with_spec_signature() -> None:
    import algotrading.strategies as pkg
    from algotrading.strategies import BollingerReversion, Strategy

    assert issubclass(BollingerReversion, Strategy)
    assert "BollingerReversion" in pkg.__all__
    params = inspect.signature(BollingerReversion).parameters
    assert params["period"].default == 20 and params["num_std"].default == 2.0
    assert params["period"].kind is inspect.Parameter.KEYWORD_ONLY


def test_no_signal_during_warmup() -> None:
    closes = [100.0, 101.0] * 9 + [50.0]  # 19 bars, huge dip on the last
    assert _run(_make(), closes) == []


def test_entry_uses_population_std_and_includes_current_bar() -> None:
    hist = [100.0 + (i % 5) for i in range(19)]

    def lower(c: float, ddof: int) -> float:
        w = np.array([*hist, c])
        return w.mean() - 2.0 * w.std(ddof=ddof)

    # Find a close that is below the ddof=0 band but above the ddof=1 band.
    lo, hi = 80.0, 100.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if mid < lower(mid, 0):
            lo = mid
        else:
            hi = mid
    c0 = lo  # largest close still below the population band
    assert c0 > lower(c0, 1), "probe fixture invalid"
    sig = _run(_make(), [*hist, c0 - 1e-6])
    assert len(sig) == 1 and sig[0][0] == 19
    assert sig[0][1].type.value == "ENTRY" and sig[0][1].side.value == "BUY"
    assert _run(_make(), [*hist, hi + 1e-3]) == [], "close above the band must not enter"


def test_exit_at_or_above_middle_band() -> None:
    hist = [100.0, 102.0] * 10  # 20 bars, mean 101, std 1
    dip = [82.0]  # far below the lower band: enters
    at_mid = 100.0  # the 20-bar window [*hist[-18:], 82, 100] sums to exactly 2000
    assert sum([*hist[-18:], *dip, at_mid]) / 20 == at_mid
    sig = _run(_make(), hist + dip + [at_mid])
    kinds = [(i, s.type.value, s.side.value) for i, s in sig]
    assert kinds == [(20, "ENTRY", "BUY"), (21, "EXIT", "SELL")]


def test_long_only_alternating_and_deterministic() -> None:
    rng = random.Random(7)
    closes, p = [], 100.0
    for _ in range(600):
        p *= math.exp(rng.gauss(0, 0.02))
        closes.append(p)
    s = _make(period=10, num_std=1.5)
    first = _run(s, closes)
    assert first, "random walk should trigger trades"
    assert _run(s, closes) == first
    kinds = [x.type.value for _, x in first]
    assert all(a != b for a, b in zip(kinds, kinds[1:], strict=False))
    assert kinds[0] == "ENTRY"
    assert all(x.side.value == "BUY" for _, x in first if x.type.value == "ENTRY")


def test_flat_prices_do_not_crash_or_trade() -> None:
    assert _run(_make(), [100.0] * 100) == []
