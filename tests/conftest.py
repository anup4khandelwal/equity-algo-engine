"""Suite-wide guards.

Tests must never reach the network: every Kite (or Telegram) call has to be
mocked or injected. Any socket connect to a non-loopback address fails the test.
Loopback stays open so the DB-integration tests can reach TimescaleDB/Redis.
"""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Iterator
from typing import Any

import pytest

_real_connect = socket.socket.connect
_real_create_connection = socket.create_connection


def _is_loopback(host: Any) -> bool:
    if isinstance(host, str) and host in {"localhost", ""}:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _guard(address: Any) -> None:
    if isinstance(address, tuple) and not _is_loopback(address[0]):
        raise RuntimeError(
            f"Network access to {address[0]!r} is blocked in tests: mock the Kite/HTTP call."
        )


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    def connect(self: socket.socket, address: Any) -> Any:
        _guard(address)
        return _real_connect(self, address)

    def create_connection(address: Any, *args: Any, **kwargs: Any) -> Any:
        _guard(address)
        return _real_create_connection(address, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket, "create_connection", create_connection)
    yield
