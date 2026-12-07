#!/usr/bin/env bash
# Misure di velocità (T4): build di produzione, preview su :5173 (origine ammessa dal CORS del backend), backend su :8000 se non risponde.
# Uso: scripts/misure.sh   (IDLE_MS=60000 di default; credenziali da .env). Stampa una riga JSON.
#      SCRIPT=scatti.mjs PAGES=/a,/b WIDTHS=390,1024 OUT=dir scripts/misure.sh   (schermate)
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
export UV_SYSTEM_CERTS=1 API=http://localhost:8000 WEB=http://localhost:5173
health=$API/api/v1/utils/health-check/
pids=()
trap 'for p in "${pids[@]}"; do kill "$p" 2>/dev/null || true; done' EXIT
if ! curl -sf "$health" >/dev/null; then
  (cd backend && uv run alembic upgrade head >/dev/null 2>&1; uv run python searchjob/initial_data.py >/dev/null 2>&1)
  (cd backend && SCHEDULE_SEARCH=false ROUTING_ENABLED=false SOURCES_ONLINE=false SYSTEM_NOTICES=false exec uv run fastapi run searchjob/main.py --port 8000 >/tmp/searchjob-misure-api.log 2>&1) &
  pids+=($!)
  for _ in $(seq 1 30); do curl -sf "$health" >/dev/null && break; sleep 1; done
fi
cd frontend
VITE_API_URL=$API bun run build 2>&1 | grep -E "error TS|^error" || true
(exec bunx vite preview --port 5173 --strictPort >/tmp/searchjob-misure-web.log 2>&1) &
pids+=($!)
for _ in $(seq 1 20); do curl -sf "$WEB" >/dev/null && break; sleep 0.5; done
# Chromium già installato (immagini Linux con /opt/pw-browsers); altrove quello scaricato da Playwright
if [ -z "${PW_CHROMIUM:-}" ] && [ -x /opt/pw-browsers/chromium ]; then export PW_CHROMIUM=/opt/pw-browsers/chromium; fi
timeout 300 node "../scripts/design/${SCRIPT:-misure.mjs}"
