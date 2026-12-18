# Review guide

For a code review of this repo, human or Claude. CI already runs ruff, the tests,
mutation testing and the secret scan (all of it is `scripts/check.sh` plus gitleaks).
Don't re-report what those catch. Skip `uv.lock`, `tests/acceptance/golden/` and other
generated files.

Look hardest for these, in order. Each one costs real money or creates a false belief
about an edge:

1. **A path for an order to reach Zerodha** other than through `execution.select_gateway`
   to `LiveGateway` (still a stub), or a default that isn't paper.
2. **Gross P&L presented as net**: a fill, report or backtest that skips `costs.py`.
3. **Lookahead**: a signal that uses the current bar's close/high/low to trade the same
   bar, or data that wasn't closed yet.
4. **A weakened check**: a test, golden file, ruleset, CI job, ruff rule or
   `# mutation: policy` marker loosened so a change passes. Name it even if the change
   looks fine.

Every finding needs a `file:line` and the input that breaks it. No evidence, no finding.
At most five nits, after the real findings.
