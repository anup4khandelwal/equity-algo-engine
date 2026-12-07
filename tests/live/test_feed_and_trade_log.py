"""KiteTickerFeed tick handling (no websocket) and TradeLog persistence."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from algotrading.execution.gateway import Fill, Order, OrderStatus
from algotrading.live.feed import KiteTickerFeed
from algotrading.live.trade_log import TradeLog
from algotrading.strategies.base import Bar, Side

T0 = datetime(2026, 1, 5, 9, 15, tzinfo=UTC)


def test_feed_turns_ticks_into_bars_and_skips_priceless_ticks() -> None:
    bars: list[Bar] = []
    feed = KiteTickerFeed("k", "t", [1], bars.append)
    feed._handle_ticks(
        [
            {"instrument_token": 1, "last_price": 100.0, "exchange_timestamp": T0},
            {"instrument_token": 1, "exchange_timestamp": T0},  # no price: ignored
            {"instrument_token": 1, "last_price": 102.0, "exchange_timestamp": T0},
        ]
    )
    assert bars == []
    feed._handle_ticks(
        [{"instrument_token": 1, "last_price": 101.0, "exchange_timestamp": T0 + timedelta(60)}]
    )
    feed.flush()
    assert bars[0].open == 100.0 and bars[0].high == 102.0 and bars[0].close == 102.0


def test_trade_log_records_and_appends_jsonl(tmp_path: Path) -> None:
    log = TradeLog()
    order = Order(7, Side.BUY, 3, reference_price=50.0, tag="orb", reason="entry")
    log.record(Fill(order, OrderStatus.FILLED, 50.1, 3, T0, 0.5))
    out = tmp_path / "fills.jsonl"
    log.to_jsonl(out)
    log.to_jsonl(out)
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    assert len(rows) == 2
    assert rows[0]["strategy"] == "orb" and rows[0]["side"] == "BUY"
