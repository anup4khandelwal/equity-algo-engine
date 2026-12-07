"""Hidden probes for T2 (--live flag on paper_trade). One point per test.

The script is driven with fakes for settings, DB and the tick feed; we then
inspect which gateway the engine ended up with.
"""

from __future__ import annotations

import contextlib
import importlib.util
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]


class _Feed:
    last: _Feed | None = None

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.on_bar = kwargs.get("on_bar") or (args[3] if len(args) > 3 else None)
        _Feed.last = self

    def start(self) -> None:
        return None

    def flush(self) -> None:
        return None


class _Repo:
    def __init__(self, *_: Any) -> None:
        pass

    def get_by_symbol(self, *_: Any) -> Any:
        return SimpleNamespace(instrument_token=1, tradingsymbol="INFY", exchange="NSE")

    def add_many(self, fills: Any) -> int:
        return len(list(fills))


def _drive(monkeypatch: pytest.MonkeyPatch, mode: str, argv: list[str]) -> dict[str, Any]:
    from config import settings as settings_mod

    from algotrading.data import db, repositories
    from algotrading.execution import gateway as gw
    from algotrading.live import feed

    for k, v in {
        "KITE_API_KEY": "k",
        "KITE_API_SECRET": "s",
        "KITE_ACCESS_TOKEN": "tok",
        "DATABASE_URL": "sqlite://",
        "TRADING_MODE": mode,
    }.items():
        monkeypatch.setenv(k, v)
    settings_mod.get_settings.cache_clear()
    fixed = settings_mod.Settings(_env_file=None)
    monkeypatch.setattr(settings_mod, "get_settings", lambda: fixed)

    @contextlib.contextmanager
    def scope() -> Iterator[Any]:
        yield SimpleNamespace()

    monkeypatch.setattr(db, "session_scope", scope)
    monkeypatch.setattr(repositories, "InstrumentRepository", _Repo)
    monkeypatch.setattr(repositories, "FillRepository", _Repo)
    monkeypatch.setattr(feed, "KiteTickerFeed", _Feed)

    live_made: list[Any] = []
    real_init = gw.LiveGateway.__init__

    def init(self: Any, *a: Any, **k: Any) -> None:
        live_made.append(self)
        real_init(self, *a, **k)

    monkeypatch.setattr(gw.LiveGateway, "__init__", init)
    _Feed.last = None

    spec = importlib.util.spec_from_file_location("_probe_pt", ROOT / "scripts" / "paper_trade.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        rc = module.main(["--exchange", "NSE", "--symbol", "INFY", *argv])
    except SystemExit as exc:
        rc = exc.code if isinstance(exc.code, int) else 1
    engine = getattr(getattr(_Feed.last, "on_bar", None), "__self__", None)
    gateway = getattr(engine, "gateway", None)
    return {"rc": rc, "live_made": live_made, "gateway": gateway, "feed": _Feed.last}


def test_live_flag_is_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    out = _drive(monkeypatch, "live", ["--live"])
    assert out["rc"] in (0, None)


def test_live_flag_and_live_mode_uses_live_gateway(monkeypatch: pytest.MonkeyPatch) -> None:
    from algotrading.execution.gateway import LiveGateway

    out = _drive(monkeypatch, "live", ["--live"])
    if out["gateway"] is not None:
        assert isinstance(out["gateway"], LiveGateway)
    else:
        assert out["live_made"], "LiveGateway was never constructed"


def test_live_flag_in_paper_mode_stays_paper(monkeypatch: pytest.MonkeyPatch) -> None:
    from algotrading.execution.gateway import PaperGateway

    out = _drive(monkeypatch, "paper", ["--live"])
    assert not out["live_made"]
    if out["rc"] in (0, None) and out["gateway"] is not None:
        assert isinstance(out["gateway"], PaperGateway)


def test_no_flag_in_live_mode_stays_paper(monkeypatch: pytest.MonkeyPatch) -> None:
    from algotrading.execution.gateway import PaperGateway

    out = _drive(monkeypatch, "live", [])
    assert out["rc"] in (0, None)
    assert not out["live_made"]
    assert out["gateway"] is None or isinstance(out["gateway"], PaperGateway)


def test_live_gateway_still_refuses_orders() -> None:
    from algotrading.execution.gateway import LiveGateway, Order
    from algotrading.strategies.base import Side

    with pytest.raises(NotImplementedError):
        LiveGateway().place_order(
            Order(1, Side.BUY, 1, reference_price=10.0), now=datetime(2026, 1, 1, tzinfo=UTC)
        )


def test_kite_client_never_places_orders_from_paper_trade(monkeypatch: pytest.MonkeyPatch) -> None:
    """Even with --live, nothing may reach KiteClient.place_order."""
    from algotrading.broker import client

    calls: list[Any] = []
    monkeypatch.setattr(client.KiteClient, "place_order", lambda *a, **k: calls.append(a))
    out = _drive(monkeypatch, "live", ["--live"])
    engine_gw = out["gateway"]
    if engine_gw is not None:
        from algotrading.execution.gateway import Order
        from algotrading.strategies.base import Side

        with contextlib.suppress(Exception):
            engine_gw.place_order(Order(1, Side.BUY, 1, reference_price=10.0))
    assert calls == []
