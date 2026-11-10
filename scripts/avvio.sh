#!/usr/bin/env bash
# Avvio da sorgente (non Docker) con riavvio automatico: dopo «Applica» o «Annulla» della modalità
# sviluppatore l'app esce con codice 3 e qui riparte con il codice nuovo (interfaccia ricompilata).
# Uso: scripts/avvio.sh   (PORT=8000 di default)
set -uo pipefail
cd "$(dirname "$0")/.."
# errori del server con i dettagli: data/logs/server.log (a rotazione, scritto dall'app)
trap 'echo "SearchJob spento alle $(date +%H:%M)."' EXIT
build_frontend() {
  # vite scrive già in backend/searchjob/frontend (outDir in vite.config.ts): niente copie
  (cd frontend && bun install --frozen-lockfile >/dev/null && bun run build >/dev/null) || return 1
  [ -f backend/searchjob/frontend/index.html ]
}
while true; do
  build_frontend || echo "Interfaccia non ricompilata: resta la versione precedente"
  (cd backend && uv run alembic upgrade head && uv run python searchjob/initial_data.py && \
    RESTART_ON_APPLY=true uv run fastapi run searchjob/main.py --port "${PORT:-8000}")
  code=$?
  if [ "$code" -ne 3 ]; then
    # la versione appena applicata non parte? si torna da soli al punto di ripristino e si riprova
    if (cd backend && uv run python -m searchjob.assistant.devmode.rollback); then
      echo "La personalizzazione non partiva: ripristinata la versione precedente"
      continue
    fi
    exit "$code"
  fi
  echo "SearchJob si riavvia con la personalizzazione applicata…"
done
