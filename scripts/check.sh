#!/usr/bin/env bash
# The one definition of "done": every pre-PR check, in the order a failure is
# cheapest to find. CI, the Stop hook and cloud sessions all run this file.
#
#   scripts/check.sh           # everything (~1.5 min; mutation testing is the slow part)
#   scripts/check.sh --quick   # skip mutation testing (Stop hook)
#
# Exits non-zero on the first failing stage and names it.
set -uo pipefail
cd "$(dirname "$0")/.."

quick=false
[[ "${1:-}" == "--quick" ]] && quick=true

fail() { echo "check.sh: FAILED — $1" >&2; exit 1; }

uv sync --locked --all-extras --dev -q || fail "uv sync --locked (uv.lock out of date?)"
uv run ruff check . -q || fail "ruff check"
uv run ruff format --check . -q || fail "ruff format --check (run: uv run ruff format .)"
if [[ -n "${DATABASE_URL:-}" ]]; then
  uv run alembic upgrade head || fail "alembic upgrade head"
fi
uv run pytest -q -p no:cacheprovider || fail "pytest"
if [[ "$quick" == false ]]; then
  uv run python tools/mutate.py --max-survivors 0 || fail "mutation testing (a test gap: see survivors)"
fi
echo "check.sh: all checks passed$([[ "$quick" == true ]] && echo ' (quick)')"
