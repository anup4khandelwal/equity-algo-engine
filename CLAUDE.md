# CLAUDE.md

Local-first, paper-only algo-trading engine for NSE/BSE equities on Zerodha Kite
Connect. Personal use.

```bash
uv sync --all-extras
uv run ruff check . && uv run ruff format --check .
uv run pytest
```

The hard rules are executable: `tests/` (guardrails, architecture, strategy
contract, backtest/live parity, golden backtests, no network), the ruff config,
and `tools/mutate.py` in CI. Never weaken them to make a change pass — ask the owner.

## Judgment calls the checks can't make

- **Real money.** Anything that would let an order reach Zerodha goes through
  `LiveGateway`, which stays a stub. If asked to "go live", wire the switch,
  keep the stub, and say so — enabling it needs the owner's explicit sign-off
  and a registered static IP.
- **SEBI retail framework.** Personal account only: no multi-user features,
  signal selling, auth-for-others or public feeds; never redistribute Kite
  market data outside this local app.
- **Backtest honesty.** A strategy that is only profitable gross is not
  profitable. Signals may use only bars already closed; prefer the
  `ExecutionModel` (next-open, tick size, circuits, volume caps) when judging
  an edge.
- **Kite realities.** The access token expires every morning
  (`scripts/refresh_token.py`); market data needs a paid subscription; respect
  the throttle in `broker/throttle.py` rather than bypassing it.
