---
name: verify
description: Prove a change works by running the app, not just the tests. Use before saying a change to strategies, execution, costs, the engine or the dashboard is done.
---

Tests passing is not the same as the change working. Show the behaviour.

1. Run the definition of done: `scripts/check.sh` (add `--quick` to skip mutation testing while iterating). Paste the last lines.
2. Run the change end to end, headless, from a fresh clone. No DB or Kite needed:
   ```bash
   uv run python scripts/dashboard.py --demo --port 8765 &
   curl -s localhost:8765/health
   curl -s localhost:8765/strategy-pnl
   curl -s localhost:8765/pnl
   kill %1
   ```
   For a strategy change, also: `uv run python scripts/algo.py backtest --help`, then a backtest of the changed strategy.
3. Try one case that should fail (bad input, an illegal order, `--live` in paper mode) and show it is refused.
4. Report what you ran and its output. Check that `net_pnl == gross_pnl - charges` and charges are above zero; a gross-only number is not a result.

If something can't be run here (Kite, the DB), say which step and why. Don't claim it.
