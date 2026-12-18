"""Acceptance: the dashboard, run the way a user runs it, reports net P&L.

Starts ``scripts/dashboard.py --demo`` as a real process on a loopback port and
reads it over HTTP, so a change that breaks the CLI, the app wiring or the
cost accounting fails here even if every unit test still passes.
"""

from __future__ import annotations

import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def base_url() -> Iterator[str]:
    port = _free_port()
    proc = subprocess.Popen(
        [sys.executable, "scripts/dashboard.py", "--demo", "--port", str(port)],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(150):
            if proc.poll() is not None:
                pytest.fail(f"dashboard exited: {proc.stderr.read().decode()[-2000:]}")
            try:
                urllib.request.urlopen(f"{url}/health", timeout=1)
                break
            except (urllib.error.URLError, ConnectionError):
                time.sleep(0.1)
        else:
            pytest.fail("dashboard did not answer /health within 15 s")
        yield url
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def _get(url: str) -> object:
    with urllib.request.urlopen(url, timeout=5) as resp:
        return json.load(resp)


def test_health(base_url: str) -> None:
    assert _get(f"{base_url}/health") == {"status": "ok"}


def test_reported_pnl_is_net_of_charges(base_url: str) -> None:
    pnl = _get(f"{base_url}/pnl")
    assert pnl["total_charges"] > 0
    for row in _get(f"{base_url}/strategy-pnl"):
        assert row["charges"] > 0
        assert row["net_pnl"] == pytest.approx(row["gross_pnl"] - row["charges"])
    by_strategy = sum(r["net_pnl"] for r in _get(f"{base_url}/strategy-pnl"))
    assert pnl["realized_pnl"] == pytest.approx(by_strategy)


def test_is_read_only(base_url: str) -> None:
    req = urllib.request.Request(f"{base_url}/trades", method="POST", data=b"{}")
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(req, timeout=5)
    assert err.value.code == 405
