"""Golden test: per-strategy backtest results on fixed data.

Any change in trading behaviour shows up as a diff in tests/acceptance/golden/backtests.json.
If the change is intended, regenerate and review the diff:

    UPDATE_GOLDEN=1 uv run pytest tests/acceptance/test_golden_backtests.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from algotrading.backtest.simulator import BacktestConfig, run
from tests.acceptance.test_backtest_live_parity import _random_walk
from tests.strategies.test_strategy_contract import FACTORIES

GOLDEN = Path(__file__).parent / "golden" / "backtests.json"


def _snapshot() -> dict[str, dict[str, float | int]]:
    bars = _random_walk(seed=11, days=5)
    out = {}
    for cls, make in sorted(FACTORIES.items(), key=lambda kv: kv[0].__name__):
        r = run(make(), bars, BacktestConfig(quantity=10, slippage_bps=1.0))
        out[cls.__name__] = {
            "trades": len(r.trades),
            "net_pnl": round(sum(t.net_pnl for t in r.trades), 4),
            "costs": round(sum(t.costs for t in r.trades), 4),
            "final_equity": round(r.final_equity, 4),
        }
    return out


def test_backtests_match_golden() -> None:
    current = _snapshot()
    if os.environ.get("UPDATE_GOLDEN"):
        GOLDEN.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n")
    assert current == json.loads(GOLDEN.read_text()), (
        "trading behaviour changed; if intended: UPDATE_GOLDEN=1 uv run pytest "
        "tests/acceptance/test_golden_backtests.py and review the JSON diff"
    )
