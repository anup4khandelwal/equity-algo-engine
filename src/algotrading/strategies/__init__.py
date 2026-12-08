"""Strategy base class and implementations (Phase 3, 6, 10)."""

from .base import Strategy
from .cross_sectional import momentum_scores, select_top
from .ensemble import EnsembleStrategy, Member
from .features import FEATURE_NAMES, FeatureExtractor
from .ma_crossover import MovingAverageCrossover
from .ml_strategy import MLStrategy, Scorer
from .momentum import Momentum
from .orb import OpeningRangeBreakout
from .regime import Regime, RegimeDetector, adx, realized_volatility
from .rsi2 import RSI2
from .supertrend import Supertrend
from .vwap import VWAPReversion

__all__ = [
    "FEATURE_NAMES",
    "RSI2",
    "EnsembleStrategy",
    "FeatureExtractor",
    "MLStrategy",
    "Member",
    "Momentum",
    "MovingAverageCrossover",
    "OpeningRangeBreakout",
    "Regime",
    "RegimeDetector",
    "Scorer",
    "Strategy",
    "Supertrend",
    "VWAPReversion",
    "adx",
    "momentum_scores",
    "realized_volatility",
    "select_top",
]
