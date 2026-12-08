"""Minimal AST mutation tester (stdlib only): would the tests catch a bug?

For each target module, every comparison / arithmetic / boolean operator and
numeric constant is mutated one at a time; the module's tests run against each
mutant. A *surviving* mutant is a change no test notices.

Lines marked ``# mutation: policy`` hold deliberate tuning constants (risk
limits, default slippage): changing them is a policy decision, not a bug, so
they are not mutated. Keep that list short.

    uv run python tools/mutate.py                 # all targets
    uv run python tools/mutate.py costs           # one target
    uv run python tools/mutate.py --max-survivors 0   # CI gate
"""

from __future__ import annotations

import argparse
import ast
import copy
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "algotrading"

# module -> tests that exercise it (kept narrow so a run is fast)
TARGETS: dict[str, tuple[str, list[str]]] = {
    "costs": ("costs.py", ["tests/backtest", "tests/test_guardrails.py"]),
    "gateway": ("execution/gateway.py", ["tests/execution", "tests/test_guardrails.py"]),
    "portfolio": ("execution/portfolio.py", ["tests/execution"]),
    "order_manager": ("execution/order_manager.py", ["tests/execution"]),
    "risk": ("risk/manager.py", ["tests/risk", "tests/live"]),
}  # fmt: skip

_CMP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
        ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Is: ast.IsNot, ast.IsNot: ast.Is}  # fmt: skip
_BIN = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult}
_BOOL = {ast.And: ast.Or, ast.Or: ast.And}


def _sites(tree: ast.AST) -> Iterator[tuple[int, str]]:
    """Yield (node index, description) for every mutable site."""
    for i, node in enumerate(ast.walk(tree)):
        if isinstance(node, ast.Compare) and type(node.ops[0]) in _CMP:
            yield i, f"L{node.lineno}:{node.col_offset} {type(node.ops[0]).__name__}"
        elif isinstance(node, ast.BinOp) and type(node.op) in _BIN:
            yield i, f"L{node.lineno}:{node.col_offset} {type(node.op).__name__}"
        elif isinstance(node, ast.BoolOp):
            yield i, f"L{node.lineno}:{node.col_offset} {type(node.op).__name__}"
        elif (
            isinstance(node, ast.Constant)
            and type(node.value) in (int, float)
            and not isinstance(node.value, bool)
        ):
            yield i, f"L{node.lineno}:{node.col_offset} const {node.value!r}"


def _mutant(tree: ast.AST, index: int) -> ast.AST:
    mutant = copy.deepcopy(tree)
    node = list(ast.walk(mutant))[index]
    if isinstance(node, ast.Compare):
        node.ops[0] = _CMP[type(node.ops[0])]()
    elif isinstance(node, ast.BinOp):
        node.op = _BIN[type(node.op)]()
    elif isinstance(node, ast.BoolOp):
        node.op = _BOOL[type(node.op)]()
    elif isinstance(node, ast.Constant):
        node.value = node.value + 1 if node.value == 0 else node.value * 2
    return mutant


def _docstring_lines(tree: ast.AST) -> set[int]:
    lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            lines.update(range(node.lineno, (node.end_lineno or node.lineno) + 1))
    return lines


def run_target(name: str) -> list[str]:
    rel, tests = TARGETS[name]
    path = SRC / rel
    original = path.read_text()
    tree = ast.parse(original)
    policy = {i for i, line in enumerate(original.splitlines(), 1) if "# mutation: policy" in line}
    skip = _docstring_lines(tree) | policy
    survivors, total = [], 0
    try:
        for index, desc in _sites(tree):
            if int(desc.split()[0][1:].split(":")[0]) in skip:
                continue
            total += 1
            path.write_text(ast.unparse(_mutant(tree, index)))
            res = subprocess.run(
                # -B: never reuse bytecode. A same-size mutant written within the
                # same second as the last one would otherwise load a stale .pyc.
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "pytest",
                    "-x",
                    "-q",
                    "-p",
                    "no:cacheprovider",
                    *tests,
                ],
                cwd=ROOT,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                capture_output=True,
                timeout=120,
                check=False,
            )
            if res.returncode == 0:
                survivors.append(f"{rel} {desc}")
    finally:
        path.write_text(original)
    killed = total - len(survivors)
    print(f"{name:14} {killed}/{total} mutants killed ({100 * killed / max(total, 1):.0f}%)")
    return survivors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("targets", nargs="*", default=list(TARGETS))
    ap.add_argument("--max-survivors", type=int, default=None)
    args = ap.parse_args()
    survivors = [s for t in args.targets for s in run_target(t)]
    for s in survivors:
        print("  survived:", s)
    if args.max_survivors is not None and len(survivors) > args.max_survivors:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
