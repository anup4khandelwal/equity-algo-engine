#!/usr/bin/env bash
# Stop hook: Claude may not end its turn with failing checks.
# Exit 0 lets it stop; exit 2 blocks the stop and feeds stderr back to Claude.
# Locally, hooks run outside the sandbox, so this only runs in cloud sessions
# unless you opt in with ALGO_STOP_CHECKS=1.
set -uo pipefail
cd "${CLAUDE_PROJECT_DIR:-$(dirname "$0")/../..}" || exit 0

if [[ "${CLAUDE_CODE_REMOTE:-}" != "true" && "${ALGO_STOP_CHECKS:-}" != "1" ]]; then
  exit 0
fi

# Nothing changed since the last commit and nothing untracked: nothing to check.
if git diff --quiet HEAD -- 2>/dev/null && [[ -z "$(git ls-files --others --exclude-standard)" ]]; then
  exit 0
fi

counter="${TMPDIR:-/tmp}/algo-stop-hook-$(git rev-parse --show-toplevel | cksum | cut -d' ' -f1)"
attempts=$(( $(cat "$counter" 2>/dev/null || echo 0) + 1 ))

if output=$(scripts/check.sh --quick 2>&1); then
  rm -f "$counter"
  exit 0
fi

if (( attempts >= 3 )); then
  rm -f "$counter"
  echo '{"systemMessage": "scripts/check.sh --quick still fails after 3 attempts; stopping anyway. Tell the user what is failing."}'
  exit 0
fi

echo "$attempts" > "$counter"
{
  echo "scripts/check.sh --quick failed (attempt $attempts of 3). Fix it before stopping; do not weaken a check to pass."
  echo "$output" | tail -n 40
} >&2
exit 2
