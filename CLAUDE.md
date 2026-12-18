# CLAUDE.md

Local-first, paper-only algo-trading engine for NSE/BSE equities on Zerodha Kite
Connect. Personal use.

Done means `scripts/check.sh` passes (`--quick` skips mutation testing while
you iterate). It runs lint, format, tests, migrations when `DATABASE_URL` is set,
and mutation testing. To show a change working in the app, use the `verify` skill.

The hard rules are executable: `tests/` (guardrails, architecture, strategy
contract, acceptance, no network), the ruff config, and `tools/mutate.py`. They
encode what the owner decided, so don't weaken one to make a change pass. Ask
instead.

## Judgment calls the checks can't make

- **Real money.** Anything that would let an order reach Zerodha goes through
  `LiveGateway`, which stays a stub. If asked to "go live", wire the switch,
  keep the stub, and say so. Enabling it needs the owner's explicit sign-off
  and a registered static IP, and a bug there loses real money.
- **SEBI retail framework.** Personal account only: no multi-user features,
  signal selling, auth-for-others or public feeds; never redistribute Kite
  market data outside this local app. Those need SEBI registration and break
  Kite's terms.
- **Backtest honesty.** A strategy that is only profitable gross is not
  profitable: on intraday NSE trades, charges and slippage often exceed the edge. Signals may use only bars already closed; prefer the
  `ExecutionModel` (next-open, tick size, circuits, volume caps) when judging
  an edge.
- **Kite realities.** The access token expires every morning
  (`scripts/refresh_token.py`); market data needs a paid subscription; respect
  the throttle in `broker/throttle.py` rather than bypassing it, since Kite
  bans API keys that exceed its rate limits.
