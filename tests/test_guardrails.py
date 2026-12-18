"""Executable versions of the project's hard constraints.

Each test here replaces a sentence that used to live in prose docs. If one
fails, the message says which rule was broken. Fix the change, not the test;
loosening a rule needs the owner's explicit go-ahead.

Asked to "go live"? Route a flag through ``execution.select_gateway`` — that is
allowed and keeps every test here green. Implementing ``LiveGateway`` is not.
"""

from __future__ import annotations

import ast
import re
import socket
import subprocess
import tomllib
from datetime import UTC, datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "algotrading"
PY_SOURCES = [
    p
    for d in ("src", "scripts", "config")
    for p in (ROOT / d).rglob("*.py")
    if "__pycache__" not in p.parts
]


def _rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


# --- No real orders --------------------------------------------------------

# Kite RPC names that move money. Only the broker wrapper may dispatch them.
_KITE_ORDER_RPCS = {"place_order", "modify_order", "cancel_order", "exit_order"}
_ORDER_RPC_ALLOWED = {"src/algotrading/broker/client.py"}


def test_kite_order_rpcs_only_dispatched_by_broker_wrapper() -> None:
    offenders = []
    for path in PY_SOURCES:
        if _rel(path) in _ORDER_RPC_ALLOWED:
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Constant) and node.value in _KITE_ORDER_RPCS:
                offenders.append(f"{_rel(path)}:{node.lineno} string {node.value!r}")
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in _KITE_ORDER_RPCS
            ):
                receiver = ast.unparse(node.func.value).lower()
                if "kite" in receiver or "client" in receiver or "broker" in receiver:
                    offenders.append(f"{_rel(path)}:{node.lineno} {ast.unparse(node.func)}()")
    assert not offenders, (
        "Real order endpoints may only be reached through LiveGateway (which stays "
        f"stubbed): {offenders}"
    )


def test_live_gateway_place_order_is_only_a_stub() -> None:
    tree = ast.parse((SRC / "execution" / "gateway.py").read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "LiveGateway")
    methods = {n.name: n for n in cls.body if isinstance(n, ast.FunctionDef)}
    assert set(methods) == {"place_order"}, "LiveGateway must stay a stub: no extra methods"
    body = [n for n in methods["place_order"].body if not isinstance(n, ast.Expr)]
    assert len(body) == 1 and isinstance(body[0], ast.Raise), (
        "LiveGateway.place_order must only raise. To add a live switch, wire it "
        "through execution.select_gateway instead."
    )
    assert "NotImplementedError" in ast.unparse(body[0])


def test_live_gateway_refuses_every_order_kind() -> None:
    from algotrading.domain import Side
    from algotrading.execution.gateway import LiveGateway, Order, OrderType

    now = datetime(2026, 1, 1, tzinfo=UTC)
    for side in Side:
        for kind in OrderType:
            limit = 100.0 if kind is OrderType.LIMIT else None
            order = Order(1, side, 1, kind, limit_price=limit, reference_price=100.0)
            with pytest.raises(NotImplementedError):
                LiveGateway().place_order(order, now=now)


def test_select_gateway_is_paper_unless_flag_and_mode_agree() -> None:
    from algotrading.execution.gateway import LiveGateway, PaperGateway, select_gateway

    assert isinstance(select_gateway("live", live_requested=True), LiveGateway)
    for mode, flag in [("live", False), ("paper", True), ("paper", False)]:
        assert isinstance(select_gateway(mode, live_requested=flag), PaperGateway)


def test_engines_default_to_paper_gateway() -> None:
    from algotrading.engine import MultiStrategyEngine, PaperTradingEngine
    from algotrading.execution.gateway import PaperGateway
    from algotrading.strategies.momentum import Momentum

    assert isinstance(PaperTradingEngine(Momentum(1)).gateway, PaperGateway)
    assert isinstance(MultiStrategyEngine().gateway, PaperGateway)


def test_settings_default_to_paper(monkeypatch: pytest.MonkeyPatch) -> None:
    from config.settings import Settings, TradingMode

    for var in ("TRADING_MODE", "KITE_ACCESS_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    s = Settings(_env_file=None, kite_api_key="k", kite_api_secret="s", database_url="x")
    assert s.trading_mode is TradingMode.paper


# --- Costs are mandatory: P&L is always net --------------------------------


def test_every_backtest_trade_is_net_of_costs() -> None:
    from algotrading.backtest.simulator import run
    from algotrading.domain import Bar
    from algotrading.strategies.momentum import Momentum

    closes = [100 + (i % 7) * 3 - (i % 11) for i in range(200)]
    bars = [
        Bar(1, datetime(2026, 1, 1, tzinfo=UTC).replace(day=1 + i // 375, minute=0), c, c, c, c)
        for i, c in enumerate(closes)
    ]
    result = run(Momentum(1, lookback=3), bars)
    assert result.trades, "fixture must produce trades"
    for t in result.trades:
        assert t.costs > 0, "a trade with zero costs means the cost stack was skipped"
        assert t.net_pnl == pytest.approx(t.gross_pnl - t.costs)


def test_paper_fills_always_carry_charges() -> None:
    from algotrading.domain import Side
    from algotrading.execution.gateway import Order, OrderStatus, PaperGateway

    fill = PaperGateway().place_order(Order(1, Side.BUY, 10, reference_price=100.0))
    assert fill.status is OrderStatus.FILLED and fill.charges > 0


# --- Kite rate limits ------------------------------------------------------


def test_throttle_stays_within_kite_limits() -> None:
    from algotrading.broker.throttle import _DEFAULT_LIMITS as DEFAULT_LIMITS
    from algotrading.broker.throttle import RateCategory

    rate, _ = DEFAULT_LIMITS[RateCategory.general]
    assert rate <= 10.0, "general GET endpoints: <= 10 req/s"
    rate, _ = DEFAULT_LIMITS[RateCategory.order]
    assert rate * 60 <= 200.0, "orders: <= 200/min"
    assert all(r <= 10.0 for r, _ in DEFAULT_LIMITS.values()), "SEBI retail: < 10 orders/s"


# --- Secrets never touch git -----------------------------------------------


@pytest.mark.parametrize(
    "path",
    [".env", ".env.local", "kite.token", "x.session", "secrets/kite_token.json", "dump.csv"],
)
def test_secret_and_data_paths_are_gitignored(path: str) -> None:
    res = subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT, check=False)
    assert res.returncode == 0, f"{path} must be gitignored"


def test_env_example_is_tracked_and_documents_every_setting() -> None:
    from config.settings import Settings

    res = subprocess.run(["git", "check-ignore", "-q", ".env.example"], cwd=ROOT, check=False)
    assert res.returncode != 0, ".env.example must stay committed"
    text = (ROOT / ".env.example").read_text()
    keys = set(re.findall(r"^([A-Z_]+)=", text, flags=re.M))
    missing = {f.upper() for f in Settings.model_fields} - keys
    assert not missing, f".env.example is missing {missing}"
    values = dict(re.findall(r"^([A-Z_]+)=(.*)$", text, flags=re.M))
    for secret in ("KITE_API_KEY", "KITE_API_SECRET", "KITE_ACCESS_TOKEN"):
        assert values[secret] == "", f"{secret} must be an empty placeholder"


# --- Dependencies: ask before adding ----------------------------------------

# The approved stack. Adding a package here requires the owner's explicit OK.
ALLOWED_DEPENDENCIES = {
    "kiteconnect",
    "sqlalchemy",
    "alembic",
    "pydantic",
    "pydantic-settings",
    "redis",
    "psycopg",
    "pandas",
    "numpy",
    "pandas-ta",
    "vectorbt",
    "fastapi",
    "uvicorn",
    "ruff",
    "pytest",
    "pre-commit",
}


def _dep_name(spec: str) -> str:
    return re.split(r"[\[<>=!~; ]", spec, maxsplit=1)[0].lower()


def test_no_unapproved_dependencies() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    specs = list(project["project"]["dependencies"])
    for group in project["project"].get("optional-dependencies", {}).values():
        specs += group
    for group in project.get("dependency-groups", {}).values():
        specs += [s for s in group if isinstance(s, str)]
    unapproved = {_dep_name(s) for s in specs} - ALLOWED_DEPENDENCIES
    assert not unapproved, f"Unapproved dependencies {unapproved}: ask the owner first."


# --- Personal use, local-first ----------------------------------------------


def test_branch_ruleset_requires_every_ci_job() -> None:
    import json

    ruleset = json.loads((ROOT / ".github" / "rulesets" / "main.json").read_text())
    checks = next(r for r in ruleset["rules"] if r["type"] == "required_status_checks")
    required = {c["context"] for c in checks["parameters"]["required_status_checks"]}
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    jobs = set(re.findall(r"^    name: (.+)$", ci, flags=re.M))
    assert required == jobs, f"ruleset {required} != CI jobs {jobs}"


def test_one_definition_of_done() -> None:
    """The Stop hook and humans run the same scripts/check.sh, so "done" can't drift."""
    check = (ROOT / "scripts" / "check.sh").read_text()
    for step in (
        "ruff check",
        "ruff format --check",
        "pytest",
        "tools/mutate.py",
        "alembic upgrade",
    ):
        assert step in check, f"scripts/check.sh no longer runs {step}"
    hook = (ROOT / ".claude" / "hooks" / "on-stop.sh").read_text()
    assert "scripts/check.sh" in hook and "exit 2" in hook


def test_agent_cannot_read_secrets_or_edit_its_own_checks() -> None:
    import json

    deny = set(json.loads((ROOT / ".claude" / "settings.json").read_text())["permissions"]["deny"])
    for rule in (
        "Read(/.env)",
        "Read(/secrets/**)",
        "Edit(/.claude/hooks/**)",
        "Edit(/scripts/check.sh)",
    ):
        assert rule in deny, f".claude/settings.json must deny {rule}"


def test_dashboard_api_is_read_only() -> None:
    from algotrading.api.app import create_app
    from algotrading.api.service import DashboardState
    from algotrading.execution.portfolio import Portfolio

    app = create_app(DashboardState(portfolio=Portfolio()))
    methods = {m for r in app.routes for m in (getattr(r, "methods", None) or set())}
    assert methods <= {"GET", "HEAD"}, f"dashboard must be read-only, found {methods}"


def test_dashboard_binds_to_localhost_by_default() -> None:
    src = (ROOT / "scripts" / "dashboard.py").read_text()
    assert re.search(r'"--host",\s*default="127\.0\.0\.1"', src)


def test_local_first_layout() -> None:
    assert not (ROOT / "Dockerfile").exists(), "no app container: the engine runs on the host"
    compose = (ROOT / "docker-compose.yml").read_text()
    services_block = compose.split("\nservices:\n", 1)[1].split("\nvolumes:", 1)[0]
    services = re.findall(r"^  ([a-z_]+):\s*$", services_block, flags=re.M)
    assert sorted(services) == ["redis", "timescaledb"], "only stateful services in compose"


# --- Tests alongside code ----------------------------------------------------


def test_every_module_is_exercised_by_a_test() -> None:
    """New modules ship with tests: each must be named (path or a public symbol) in tests/."""
    tests_text = "\n".join(p.read_text() for p in (ROOT / "tests").rglob("*.py"))
    words = set(re.findall(r"\w+", tests_text))
    untested = []
    for path in SRC.rglob("*.py"):
        if path.name == "__init__.py":
            continue
        dotted = ".".join(path.relative_to(SRC.parent).with_suffix("").parts)
        public = {
            n.name
            for n in ast.parse(path.read_text()).body
            if isinstance(n, ast.FunctionDef | ast.ClassDef) and not n.name.startswith("_")
        }
        if dotted not in tests_text and not (public & words):
            untested.append(dotted)
    assert not untested, f"modules with no test referencing them: {untested}"


def test_network_is_blocked_in_tests() -> None:
    with pytest.raises(RuntimeError, match="blocked in tests"):
        socket.create_connection(("api.kite.trade", 443), timeout=0.1)
