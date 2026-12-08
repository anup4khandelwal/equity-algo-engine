"""Event-driven simulator, transaction-cost model, and metrics (Phase 3)."""

from .execution_model import ExecutionModel
from .metrics import (
    BenchmarkStats,
    Metrics,
    compare_to_benchmark,
    compute_metrics,
    max_drawdown,
    sharpe_ratio,
    sortino_ratio,
)
from .montecarlo import MonteCarloResult, bootstrap_trades, monte_carlo
from .optimize import (
    Fold,
    WalkForwardResult,
    expand_grid,
    grid_search,
    walk_forward,
)
from .replay import replay
from .report import render_html
from .rotation import RotationConfig, build_panel, run_rotation
from .simulator import BacktestConfig, BacktestResult, Trade, run

__all__ = [
    "BacktestConfig",
    "BacktestResult",
    "BenchmarkStats",
    "ExecutionModel",
    "Fold",
    "Metrics",
    "MonteCarloResult",
    "RotationConfig",
    "Trade",
    "WalkForwardResult",
    "bootstrap_trades",
    "build_panel",
    "compare_to_benchmark",
    "compute_metrics",
    "expand_grid",
    "monte_carlo",
    "render_html",
    "replay",
    "grid_search",
    "max_drawdown",
    "run",
    "run_rotation",
    "sharpe_ratio",
    "sortino_ratio",
    "walk_forward",
]
