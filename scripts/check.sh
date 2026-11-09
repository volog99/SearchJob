#!/usr/bin/env bash
# Controllo completo locale (le GitHub Actions non si usano): test backend, lint, build ed E2E.
# Uso: scripts/check.sh            (se il backend non risponde su :8000 lo avvia e lo ferma alla fine)
#      SKIP_E2E=1 scripts/check.sh
set -euo pipefail
cd "$(dirname "$0")/.."
export UV_SYSTEM_CERTS=1
(cd backend && uv run ruff check searchjob tests && uv run pytest -q)
(cd frontend && bun run lint >/dev/null && bun run build >/dev/null && echo "frontend: lint e build ok")
if [ -z "${SKIP_E2E:-}" ]; then
  health=http://localhost:8000/api/v1/utils/health-check/
  if ! curl -sf "$health" >/dev/null; then
    (cd backend && uv run alembic upgrade head >/dev/null 2>&1; uv run python searchjob/initial_data.py >/dev/null 2>&1)
    (cd backend && SCHEDULE_SEARCH=false exec uv run fastapi run searchjob/main.py --port 8000 >/tmp/searchjob-e2e-api.log 2>&1) &
    api_pid=$!
    trap 'kill $api_pid 2>/dev/null || true' EXIT
    for _ in $(seq 1 30); do curl -sf "$health" >/dev/null && break; sleep 1; done
  fi
  (cd frontend && PW_CHROMIUM="${PW_CHROMIUM:-/opt/pw-browsers/chromium}" bunx playwright test --trace off --reporter=line)
fi
