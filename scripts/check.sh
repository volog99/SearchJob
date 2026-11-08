#!/usr/bin/env bash
# Controllo completo locale (le GitHub Actions non si usano): test backend, lint, build ed E2E.
# Uso: scripts/check.sh            (E2E richiede il backend avviato su :8000)
#      SKIP_E2E=1 scripts/check.sh
set -euo pipefail
cd "$(dirname "$0")/.."
export UV_SYSTEM_CERTS=1
(cd backend && uv run ruff check searchjob tests && uv run pytest -q)
(cd frontend && bun run lint >/dev/null && bun run build >/dev/null && echo "frontend: lint e build ok")
if [ -z "${SKIP_E2E:-}" ]; then
  (cd frontend && PW_CHROMIUM="${PW_CHROMIUM:-/opt/pw-browsers/chromium}" bunx playwright test --trace off --reporter=line)
fi
