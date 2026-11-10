#!/usr/bin/env bash
# Rigenera frontend/openapi.json dal backend e il client TypeScript (hey-api), poi lo formatta.
set -euo pipefail
cd "$(dirname "$0")/.."
# Valori finti per i worktree senza .env (regola 79): servono solo a generare lo schema, nessun dato viene toccato.
export FASTAPI_ENV="${FASTAPI_ENV:-development}" PYTHONUTF8=1
export SECRET_KEY="${SECRET_KEY:-client-sh-finta}" FIRST_SUPERUSER="${FIRST_SUPERUSER:-admin@example.com}"
export FIRST_SUPERUSER_PASSWORD="${FIRST_SUPERUSER_PASSWORD:-client-sh-finta}"
(cd backend && SCHEDULE_SEARCH=false START_WORKER=false uv run python -c \
  "import json; from searchjob.main import app; print(json.dumps(app.openapi(), ensure_ascii=False))") \
  > frontend/openapi.json
cd frontend
bunx biome format --write openapi.json >/dev/null
bun run generate-client >/dev/null
bunx biome check --write src/client >/dev/null 2>&1 || true
git -C .. status --short openapi.json src/client
