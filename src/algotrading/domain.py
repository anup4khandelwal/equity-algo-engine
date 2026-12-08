"""Domain primitives shared by every layer: bars, sides, signals, positions.

This module imports nothing from ``algotrading``; everything else may import it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class Side(StrEnum):
    """Order side."""

    BUY = "BUY"
    SELL = "SELL"


class SignalType(StrEnum):
    """Whether a signal opens or closes a position."""

    ENTRY = "ENTRY"
    EXIT = "EXIT"


@dataclass(frozen=True)
class Bar:
    """A single OHLC bar fed to a strategy."""

    instrument_token: int
    time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int = 0

    def __post_init__(self) -> None:
        if not (self.low <= min(self.open, self.close) and max(self.open, self.close) <= self.high):
            raise ValueError(f"inconsistent OHLC bar: {self}")
        if self.volume < 0:
            raise ValueError("volume must be non-negative")


@dataclass(frozen=True)
class Signal:
    """A strategy's intent for a bar.

    ``price`` is the strategy's intended execution price (e.g. a breakout level
    or a stop/target level). The executor applies slippage on top of it; when
    ``None`` the executor fills at the bar close.
    """

    time: datetime
    instrument_token: int
    type: SignalType
    side: Side
    price: float | None = None
    reason: str = ""


@dataclass
class Position:
    """An open position, as seen by a strategy's risk check."""

    direction: Side
    quantity: int
    entry_price: float
    entry_time: datetime

    @property
    def sign(self) -> int:
        """+1 for a long position, -1 for a short."""
        return 1 if self.direction is Side.BUY else -1
