"""paper_trade.py: the --live switch can never reach a real order."""

from __future__ import annotations

import contextlib
import importlib.util
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from config import settings as settings_mod

from algotrading.data import db, repositories
from algotrading.execution.gateway import PaperGateway
from algotrading.live import feed

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "paper_trade.py"


class _Feed:
    engine: Any = None

    def __init__(self, *, on_bar: Any, **_: Any) -> None:
        _Feed.engine = on_bar.__self__

    def start(self) -> None:
        return None


class _Repo:
    def __init__(self, *_: Any) -> None:
        pass

    def get_by_symbol(self, *_: Any) -> Any:
        return SimpleNamespace(instrument_token=1)

    def add_many(self, fills: Any) -> int:
        return len(fills)


def _run(monkeypatch: pytest.MonkeyPatch, mode: str, *flags: str) -> int:
    fixed = settings_mod.Settings(
        _env_file=None,
        kite_api_key="k",
        kite_api_secret="s",
        kite_access_token="t",
        database_url="sqlite://",
        trading_mode=mode,
    )
    monkeypatch.setattr(settings_mod, "get_settings", lambda: fixed)

    @contextlib.contextmanager
    def scope() -> Iterator[Any]:
        yield None

    monkeypatch.setattr(db, "session_scope", scope)
    monkeypatch.setattr(repositories, "InstrumentRepository", _Repo)
    monkeypatch.setattr(repositories, "FillRepository", _Repo)
    monkeypatch.setattr(feed, "KiteTickerFeed", _Feed)
    _Feed.engine = None
    spec = importlib.util.spec_from_file_location("_paper_trade", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.main(["--symbol", "INFY", *flags])


@pytest.mark.parametrize(("mode", "flags"), [("paper", ()), ("live", ()), ("paper", ("--live",))])
def test_paper_unless_flag_and_mode_agree(
    monkeypatch: pytest.MonkeyPatch, mode: str, flags: tuple[str, ...]
) -> None:
    assert _run(monkeypatch, mode, *flags) == 0
    assert isinstance(_Feed.engine.gateway, PaperGateway)


def test_live_flag_in_live_mode_refuses_before_streaming(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _run(monkeypatch, "live", "--live") == 2
    assert _Feed.engine is None, "no feed may start while LiveGateway is a stub"
