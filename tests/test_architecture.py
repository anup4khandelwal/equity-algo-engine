"""Module boundaries and dead code, checked on the syntax tree.

The layering keeps strategies pure (identical in backtest and live), keeps Kite
behind ``broker``/``live``, and stops cycles from creeping back in.
"""

from __future__ import annotations

import ast
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "src" / "algotrading"

# layer -> layers it may import. Anything not listed is a violation.
ALLOWED: dict[str, set[str]] = {
    "domain": set(),
    "costs": {"domain"},
    "risk": {"domain"},
    "strategies": {"domain", "risk"},
    "ml": {"domain", "strategies"},
    "execution": {"domain", "costs"},
    "broker": {"config"},
    "data": {"config", "domain", "execution"},
    "live": {"domain", "execution"},
    "backtest": {"domain", "costs", "execution", "risk", "strategies"},
    "engine": {"domain", "costs", "execution", "live", "risk", "strategies"},
    "api": {"domain", "engine", "execution", "strategies"},
    "cli": set(),
}


def _layer(path: Path) -> str:
    return path.relative_to(PKG).parts[0].removesuffix(".py")


def _imports(path: Path) -> set[str]:
    rel = path.relative_to(PKG).parts
    out: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                names = [node.module or ""]
            else:  # resolve relative to algotrading
                anchor = list(rel[:-1])[: len(rel) - node.level]
                names = [".".join(["algotrading", *anchor, node.module or ""]).rstrip(".")]
        for name in names:
            parts = name.split(".")
            if parts[0] == "algotrading" and len(parts) > 1:
                out.add(parts[1])
            elif parts[0] == "config":
                out.add("config")
    return out


def _graph() -> dict[str, set[str]]:
    graph: dict[str, set[str]] = defaultdict(set)
    for path in PKG.rglob("*.py"):
        if path == PKG / "__init__.py":
            continue
        me = _layer(path)
        graph[me] |= _imports(path) - {me}
    return graph


def test_every_layer_is_declared() -> None:
    assert set(_graph()) <= set(ALLOWED), f"declare {set(_graph()) - set(ALLOWED)} in ALLOWED"


def test_layers_only_import_what_they_may() -> None:
    bad = {k: v - ALLOWED[k] for k, v in _graph().items() if v - ALLOWED.get(k, set())}
    assert not bad, f"forbidden imports (layer -> targets): {bad}"


def test_no_import_cycles_between_layers() -> None:
    graph = _graph()
    state: dict[str, int] = {}

    def visit(node: str, stack: list[str]) -> None:
        state[node] = 1
        for nxt in graph.get(node, ()):
            assert state.get(nxt) != 1, f"cycle: {' -> '.join([*stack, node, nxt])}"
            if nxt not in state:
                visit(nxt, [*stack, node])
        state[node] = 2

    for n in list(graph):
        if n not in state:
            visit(n, [])


def test_no_dead_public_code() -> None:
    """A public top-level def must be used in src/scripts or exported via __all__."""
    files = [
        p
        for d in ("src", "scripts", "config")
        for p in (ROOT / d).rglob("*.py")
        if "__pycache__" not in p.parts
    ]
    texts = {p: p.read_text() for p in files}
    exported = set()
    for p in PKG.rglob("__init__.py"):
        exported |= set(re.findall(r'^\s+"(\w+)",$', texts.get(p, p.read_text()), flags=re.M))
    usage = "\n".join(t for p, t in texts.items() if p.name != "__init__.py")
    dead = []
    for p, text in texts.items():
        if p.name == "__init__.py":
            continue
        for node in ast.parse(text).body:
            if not isinstance(node, ast.FunctionDef | ast.ClassDef) or node.name.startswith("_"):
                continue
            if node.name in exported or node.name == "main":
                continue
            if len(re.findall(rf"\b{node.name}\b", usage)) <= 1:
                dead.append(f"{p.relative_to(ROOT)}:{node.lineno} {node.name}")
    assert not dead, f"unused public code — delete it or export it deliberately: {dead}"
