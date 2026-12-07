# CLAUDE.md

Local-first, paper-only algo-trading engine for NSE/BSE equities on Zerodha Kite
Connect. Personal use.

```bash
uv sync --all-extras
uv run ruff check . && uv run ruff format --check .
uv run pytest
```

The hard rules are executable: `tests/test_guardrails.py`,
`tests/strategies/test_strategy_contract.py`, `tests/conftest.py` (no network)
and the ruff config. Never weaken them to make a change pass — ask the owner.
