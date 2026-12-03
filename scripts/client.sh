#!/usr/bin/env bash
# Rigenera frontend/openapi.json dal backend e il client TypeScript (hey-api), poi lo formatta.
# Uso: scripts/client.sh            rigenera e mostra i file cambiati
#      scripts/client.sh --verifica  (prepr.sh) esce con errore se il client rigenerato è diverso da quello salvato
set -euo pipefail
cd "$(dirname "$0")/.."
check=false
[ "${1:-}" = "--verifica" ] && check=true
if $check && [ -n "$(git status --porcelain -- frontend/src/client)" ]; then
  echo "client: frontend/src/client ha modifiche non committate: committale prima della verifica"; exit 1
fi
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
changes=$(git status --porcelain -- src/client)  # relativo a frontend/ (con `git -C ..` non vedeva nulla: errore 310)
if $check; then
  if [ -n "$changes" ]; then
    echo "client: frontend/src/client NON era allineato all'API del backend. L'ho rigenerato: controlla e committa:"
    echo "$changes"; exit 1
  fi
  echo "client: allineato all'API del backend"
elif [ -n "$changes" ]; then
  echo "$changes"
fi
