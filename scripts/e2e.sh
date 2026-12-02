#!/usr/bin/env bash
# E2E Playwright: avvia il backend su :8000 se non risponde (e lo ferma alla fine), poi esegue i test.
# Uso: scripts/e2e.sh                       (tutti)
#      scripts/e2e.sh tests/search.spec.ts  (solo alcuni file)
set -euo pipefail
cd "$(dirname "$0")/.."
export UV_SYSTEM_CERTS=1
export VITE_API_URL="${VITE_API_URL:-http://localhost:8000}"  # senza, il frontend non trova il backend (errore 236)
health=http://localhost:8000/api/v1/utils/health-check/
if ! curl -sf "$health" >/dev/null; then
  (cd backend && uv run alembic upgrade head >/dev/null 2>&1; uv run python searchjob/initial_data.py >/dev/null 2>&1)
  (cd backend && SCHEDULE_SEARCH=false ROUTING_ENABLED=false exec uv run fastapi run searchjob/main.py --port 8000 >/tmp/searchjob-e2e-api.log 2>&1) &
  api_pid=$!
  # alla fine si ferma il backend e si aspetta che sia davvero spento: un'esecuzione subito dopo non deve
  # trovare un server che sta morendo (il login di setup fallirebbe a metà)
  trap 'kill $api_pid 2>/dev/null || true; pkill -f "fastapi run searchjob/main.py --port 8000" 2>/dev/null || true
        for _ in $(seq 1 40); do curl -sf "$health" >/dev/null || break; sleep 0.25; done' EXIT
  for _ in $(seq 1 30); do curl -sf "$health" >/dev/null && break; sleep 1; done
fi
# Chromium già installato (immagini Linux con /opt/pw-browsers); altrove quello scaricato da Playwright
if [ -z "${PW_CHROMIUM:-}" ] && [ -x /opt/pw-browsers/chromium ]; then export PW_CHROMIUM=/opt/pw-browsers/chromium; fi
cd frontend && bunx playwright test --trace off --reporter=line "$@"
