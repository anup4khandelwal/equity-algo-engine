# Agent-facing text inventory (pre-prune, commit `d369067`)

There is no `AGENTS.md`, `.cursorrules`, `.cursor/`, `.claude/` or skills directory.
The agent-facing text is:

| File | Bytes | Auto-loaded? |
|---|---:|---|
| `CLAUDE.md` | 3,674 | yes, every session |
| `CLAUDE_CODE_PROMPT.md` | 8,442 | no (linked from CLAUDE.md, README) |
| `docs/ARCHITECTURE.md` | 12,228 | no (linked from README) |
| `docs/RUNNING_LOCALLY.md` | 6,025 | no (linked from README) |
| `CONTRIBUTING.md` | 1,267 | no |
| `.github/pull_request_template.md` | 629 | no (used when opening PRs) |
| `README.md` | 9,681 | no; human-facing, kept the same in every eval condition |
| `frontend/README.md` | 1,231 | no; human-facing, kept the same in every eval condition |
| `docs/*.dot` (4 diagram sources) | 16,260 | no; sources for the README images, not instructions |

Categories: **R** = restates code, types or config (delete) · **E** = mechanically
enforceable (turned into a check, then deleted) · **J** = judgment call that no
check can make (keep only if the ablation shows it helps).

## CLAUDE.md / CLAUDE_CODE_PROMPT.md (CLAUDE.md is a condensed copy of the brief)

| Claim | Cat. | Where it lives now |
|---|---|---|
| What the project is, phase list, "status" | R | `pyproject.toml` description, README |
| Local-first: compose for stateful services only, no app Dockerfile | E | `test_local_first_layout` |
| Personal use: no multi-client, auth-for-others or public feeds | E + J | `test_dashboard_api_is_read_only`, `test_dashboard_binds_to_localhost_by_default`; no check can rule out "signal selling" → **J** |
| <10 orders/s, ~10 GET/s, 200 orders/min | E | `test_throttle_stays_within_kite_limits` |
| `.gitignore` covers `.env`, `*.token`, `*.session`, `secrets/`, data dumps | E | `test_secret_and_data_paths_are_gitignored` |
| `.env.example` documents every variable, with empty secrets | E | `test_env_example_is_tracked_and_documents_every_setting` |
| Secrets come only from pydantic-settings | R | `config/settings.py` |
| gitleaks + ruff on every commit and in CI | R | `.pre-commit-config.yaml`, `ci.yml` |
| Market data needs a paid subscription; live orders need a static IP | J | context for decisions |
| Access token expires every morning → `refresh_token.py` | R | `scripts/refresh_token.py`, `Settings.kite_access_token` docs |
| Never redistribute Kite market data | J | — |
| Costs mandatory; report net P&L | E | `test_every_backtest_trade_is_net_of_costs`, `test_paper_fills_always_carry_charges` |
| Brokerage ₹20 or 0.03%, ₹0 delivery, STT/GST/stamp… | R | `backtest/costs.py` + `tests/backtest/test_costs.py` |
| `LiveGateway` raises `NotImplementedError`; no real orders | E | `test_live_gateway_place_order_is_only_a_stub`, `test_live_gateway_refuses_every_order_kind` |
| Only `LiveGateway` touches order endpoints | E | `test_kite_order_rpcs_only_dispatched_by_broker_wrapper`; ruff `TID251` bans `kiteconnect` imports outside 3 files |
| Runs default to paper | E | `test_engines_default_to_paper_gateway`, `test_settings_default_to_paper` |
| Tech stack list | R | `pyproject.toml` |
| Ask before adding a dependency | E | `test_no_unapproved_dependencies` (allowlist) |
| Python 3.12 / uv | R | `pyproject.toml` |
| Type hints everywhere | E | ruff `ANN` (fixed 4 gaps) |
| Mock all Kite calls; no live API in tests | E | `tests/conftest.py` blocks non-loopback sockets |
| Tests alongside code | E | `test_every_module_is_exercised_by_a_test` (found 3 untested modules); `test_strategy_contract.py` |
| Strategy code shared by backtest and live; no drift | E | `test_strategy_contract.py`: reset-determinism, no lookahead, alternating signals (found the ORB/VWAP overnight bug) |
| One phase at a time; wait for go-ahead; PR per phase | R (stale) | every phase is done; general process |
| Small commits; ask when ambiguous | J (generic) | default agent behaviour; not specific to this project |
| Target repo structure tree | R | the tree itself; `tests/test_package_layout.py` |
| Common commands | R | README; cheap, so kept in the minimal root file |

## docs/ARCHITECTURE.md

| Claim | Cat. | Where it lives now |
|---|---|---|
| Principles (one Strategy codebase, net P&L, no real orders, secrets) | E | guardrail and contract tests |
| System / flow / deployment Mermaid diagrams | R | imports, `engine.py` docstring, `docker-compose.yml` |
| ER diagram | R | `data/models.py`, `migrations/` |
| Class diagram, layer table | R | the code and package docstrings |
| Safety boundaries | E | guardrail tests |

## docs/RUNNING_LOCALLY.md

CLI flags (R: argparse `--help`), env (R: `.env.example`), commands (R: README),
troubleshooting table (R: the error strings in `scripts/`). It is a human runbook,
not instructions for agents.

## CONTRIBUTING.md and the PR template

Workflow and checklist: every item is a CI job or guardrail test (E/R). Branch
protection: something an admin applies in GitHub settings, not text for an agent → moved to a ruleset file if kept.
