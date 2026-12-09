#!/usr/bin/env bash
# E2E Playwright su un backend tutto loro: porta propria (8010), database e cartella dati temporanei, credenziali
# finte. Mai l'app vera su :8000/:5173, anche se è accesa: prima la si riusava e le prove scrivevano profili nei
# dati dell'utente (stabilizzazione S3).
# Interfaccia: quella compilata (`vite build`, una volta per esecuzione) servita dal backend stesso, come nell'app
# vera (main.py, `app.frontend`): il server di sviluppo di Vite su Windows rifiutava ogni tanto uno dei centinaia
# di moduli di una pagina, che restava vuota (errori 420 e 424).
# Uso: scripts/e2e.sh                        (tutti)
#      scripts/e2e.sh tests/search.spec.ts   (solo alcuni file)
#      scripts/e2e.sh --dev tests/x.spec.ts  (interfaccia dal server di sviluppo di Vite su :5180, senza build:
#                                             utile mentre si scrive un test, ma in CI gira la build)
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
export UV_SYSTEM_CERTS=1
dev=false
if [ "${1:-}" = "--dev" ]; then dev=true; shift; fi
api_port="${E2E_API_PORT:-8010}"
health="http://localhost:$api_port/api/v1/utils/health-check/"
if curl -sf "$health" >/dev/null; then
  echo "Porta $api_port già occupata: chiudi l'altra esecuzione degli E2E o scegli E2E_API_PORT." >&2
  exit 1
fi
work=$(mktemp -d)
native=$(cygpath -m "$work" 2>/dev/null || echo "$work")  # Git Bash: Python su Windows non capisce /tmp/...
# valori di prova: le variabili d'ambiente vincono sul .env, quindi nessun dato vero entra nelle prove
export SEARCHJOB_DATA_DIR="$native/data" DATABASE_URL="sqlite:///$native/e2e.db"
export SECRET_KEY="chiave-di-prova-per-gli-e2e-0123456789abcdef"
export FIRST_SUPERUSER="admin@example.com" FIRST_SUPERUSER_PASSWORD="password-di-prova-123"
# collaudo (agganci solo di prova): voci e missioni in una copia che i test riscrivono (il repo non si tocca) e git
# finto, perché il checkout della CI è a profondità 1 e nessuna PR risulterebbe «qui»
cp -r docs/collaudo "$work/collaudo-docs"
echo '{"unite": {}, "novita": 0}' >"$work/git-finto.json"
export SEARCHJOB_COLLAUDO_DOCS_DIR="$native/collaudo-docs" SEARCHJOB_COLLAUDO_GIT_FINTO="$native/git-finto.json"
export VITE_API_URL="http://localhost:$api_port"  # per le chiamate all'API dei test e per Vite di sviluppo (errore 236)
if $dev; then
  export E2E_WEB_PORT="${E2E_WEB_PORT:-5180}"  # playwright.config.ts avvia Vite su questa porta
  export FRONTEND_HOST="http://localhost:$E2E_WEB_PORT"
else
  # build come quella dell'app vera: senza VITE_API_URL l'interfaccia chiama la propria origine, cioè il backend.
  # Scrive in backend/searchjob/frontend (outDir in vite.config.ts), come avvio.sh e check.sh; va fatta prima di
  # avviare il backend, che serve la cartella solo se esiste quando parte
  (cd frontend && env -u VITE_API_URL bunx vite build >"$work/build.log" 2>&1) ||
    { echo "Build dell'interfaccia per gli E2E non riuscita:" >&2; tail -20 "$work/build.log" >&2; exit 1; }
  export PLAYWRIGHT_BASE_URL="http://localhost:$api_port"  # così playwright.config.ts non avvia Vite
  export FRONTEND_HOST="$PLAYWRIGHT_BASE_URL"
fi
(cd backend && uv run alembic upgrade head >/dev/null && uv run python searchjob/initial_data.py >/dev/null)
# FASTAPI_ENV=development: la rotta /private serve ai test «classici» per creare gli utenti (errore 307)
# SOURCES_ONLINE=false: EURES e le fonti remote sono accese di serie, ma una ricerca delle prove non esce in rete
# SYSTEM_NOTICES=false: le notifiche delle prove non aprono avvisi veri sul PC (PowerShell, notify-send)
(cd backend && SCHEDULE_SEARCH=false ROUTING_ENABLED=false SOURCES_ONLINE=false SYSTEM_NOTICES=false FASTAPI_ENV=development \
  exec uv run fastapi run searchjob/main.py --port "$api_port" >"$work/api.log" 2>&1) &
api_pid=$!
# alla fine si ferma il backend e si aspetta che sia davvero spento: un'esecuzione subito dopo non deve
# trovare un server che sta morendo (il login di setup fallirebbe a metà). Se il giro fallisce, i log del backend
# (solo dati finti) vanno in frontend/test-results/backend, che la CI carica tra gli artefatti (SE-4, caso F)
trap 'rc=$?; kill $api_pid 2>/dev/null || true; pkill -f "fastapi run searchjob/main.py --port $api_port" 2>/dev/null || true
      for _ in $(seq 1 40); do curl -sf "$health" >/dev/null || break; sleep 0.25; done
      if [ "$rc" -ne 0 ]; then mkdir -p "$root/frontend/test-results/backend"
        cp "$work/api.log" "$work"/data/logs/server.log* "$root/frontend/test-results/backend/" 2>/dev/null || true; fi
      rm -rf "$work"' EXIT
for _ in $(seq 1 30); do curl -sf "$health" >/dev/null && break; sleep 1; done
curl -sf "$health" >/dev/null || { echo "Il backend degli E2E non parte: $work/api.log" >&2; tail -20 "$work/api.log" >&2; exit 1; }
# Chromium già installato (immagini Linux con /opt/pw-browsers); altrove quello scaricato da Playwright
if [ -z "${PW_CHROMIUM:-}" ] && [ -x /opt/pw-browsers/chromium ]; then export PW_CHROMIUM=/opt/pw-browsers/chromium; fi
# la traccia la decide playwright.config.ts (spenta, errore 424); niente `--trace` fisso qui, che la sovrascriverebbe
# senza dirlo (errore 423). Per una diagnosi: scripts/e2e.sh --trace retain-on-failure
cd frontend && bunx playwright test --reporter=line "$@"
