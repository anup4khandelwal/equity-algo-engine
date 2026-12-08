"""Syntax-tree codemod: repoint imports of moved symbols to their new module.

Finds every ``from X import a, b`` (absolute or relative) with the ``ast`` module,
resolves X to an absolute module, and rewrites only those statements. Names that
moved go to their new home; the rest stay. Re-exports in ``__all__`` of the old
package are dropped, so there is exactly one import path afterwards.

    python tools/codemods/move_symbols.py   # then: ruff check --fix && ruff format
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

DOMAIN = {"Bar", "Side", "SignalType", "Signal", "Position"}
COSTS = {"Charges", "CostConfig", "Product", "charges_for_fill"}
# old module (or package that re-exported) -> {symbol: new module}
MOVES: dict[str, dict[str, str]] = {
    "algotrading.strategies.base": dict.fromkeys(DOMAIN, "algotrading.domain"),
    "algotrading.strategies": dict.fromkeys(DOMAIN, "algotrading.domain"),
    "algotrading.backtest.costs": dict.fromkeys(COSTS, "algotrading.costs"),
    "algotrading.backtest": dict.fromkeys(COSTS, "algotrading.costs"),
}
OLD_PACKAGES = {"algotrading.strategies": DOMAIN, "algotrading.backtest": COSTS}


def module_of(path: Path) -> str:
    rel = path.relative_to(ROOT / "src") if "src" in path.parts else path.relative_to(ROOT)
    parts = list(rel.with_suffix("").parts)
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def resolve(node: ast.ImportFrom, path: Path) -> str | None:
    if node.level == 0:
        return node.module
    pkg = module_of(path)
    if path.name != "__init__.py":
        pkg = pkg.rsplit(".", 1)[0]
    for _ in range(node.level - 1):
        pkg = pkg.rsplit(".", 1)[0]
    return f"{pkg}.{node.module}" if node.module else pkg


def render(module: str, names: list[ast.alias], indent: str) -> str:
    items = ", ".join(a.name if a.asname is None else f"{a.name} as {a.asname}" for a in names)
    return f"{indent}from {module} import {items}"


def rewrite(path: Path) -> bool:
    src = path.read_text()
    tree = ast.parse(src)
    lines = src.splitlines(keepends=True)
    edits: list[tuple[int, int, str]] = []
    is_old_pkg_init = path.name == "__init__.py" and module_of(path) in OLD_PACKAGES
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        mod = resolve(node, path)
        table = MOVES.get(mod or "")
        if not table:
            continue
        moved = [a for a in node.names if a.name in table]
        if not moved:
            continue
        keep = [a for a in node.names if a.name not in table]
        indent = lines[node.lineno - 1][: node.col_offset]
        last = lines[(node.end_lineno or node.lineno) - 1].rstrip("\n")
        tail = last[node.end_col_offset :] if node.end_col_offset is not None else ""
        comment = tail[tail.find("#") :] if "#" in tail else ""
        out = []
        if keep:
            out.append(render("." * node.level + (node.module or ""), keep, indent))
        if not is_old_pkg_init:  # the old package stops re-exporting
            by_target: dict[str, list[ast.alias]] = {}
            for a in moved:
                by_target.setdefault(table[a.name], []).append(a)
            out += [render(t, names, indent) for t, names in by_target.items()]
        if comment:
            out = [f"{line}  {comment}" for line in out]
        edits.append((node.lineno, node.end_lineno or node.lineno, "\n".join(out) + "\n"))
    if is_old_pkg_init:  # drop the moved names from __all__
        for node in tree.body:
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "__all__":
                drop = OLD_PACKAGES[module_of(path)]
                kept = [e.value for e in node.value.elts if e.value not in drop]
                body = "".join(f'    "{n}",\n' for n in kept)
                edits.append((node.lineno, node.end_lineno, f"__all__ = [\n{body}]\n"))
    if not edits:
        return False
    for start, end, text in sorted(edits, reverse=True):
        lines[start - 1 : end] = [text]
    path.write_text("".join(lines))
    return True


def main() -> int:
    files = [p for d in ("src", "scripts", "tests", "config") for p in (ROOT / d).rglob("*.py")]
    changed = [p for p in files if "__pycache__" not in p.parts and rewrite(p)]
    for p in changed:
        print(p.relative_to(ROOT))
    print(f"{len(changed)} files rewritten", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
