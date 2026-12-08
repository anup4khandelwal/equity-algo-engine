"""Core strategy abstractions shared by the backtester and the live engine.

The same ``Strategy`` instances drive both the event-driven simulator (Phase 3)
and the live paper-trading loop (Phase 5), so there is no backtest-vs-live drift:
both feed bars to ``on_bar`` and act on the returned :class:`Signal`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from algotrading.domain import Bar, Position, Signal


class Strategy(ABC):
    """Base class for all strategies.

    Subclasses implement :meth:`generate_signal` (the trading logic) and may
    override :meth:`risk_check` (a gate that can veto or modify a signal — the
    risk module in Phase 4 plugs in here). :meth:`on_bar` is the single entry
    point used by both the simulator and the live engine.
    """

    name: str = "strategy"

    def reset(self) -> None:  # noqa: B027 - optional hook, no-op by default
        """Clear any per-run internal state. Called before a backtest run."""

    @abstractmethod
    def generate_signal(self, bar: Bar) -> Signal | None:
        """Return a signal for this bar, or ``None`` to do nothing."""

    def risk_check(self, signal: Signal, position: Position | None) -> Signal | None:
        """Approve, modify, or veto a signal. Default: pass through unchanged."""
        return signal

    def on_bar(self, bar: Bar, position: Position | None = None) -> Signal | None:
        signal = self.generate_signal(bar)
        if signal is None:
            return None
        return self.risk_check(signal, position)
