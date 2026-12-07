#!/usr/bin/env bash
# Ambiente di prova del rifacimento grafico: porte 8010/5174 (mai la 8000 del backend reale), DB e log in
# DESIGN_DIR (fuori dal repo), solo dati finti. Uso: AUDIT_PASSWORD=... source scripts/design/env-design.sh
# Variabili: AUDIT_PASSWORD (obbligatoria: password dell'utente di prova e della cassaforte), REPO (radice del
# repo, default: quella di questo script), DESIGN_DIR (default: $TMPDIR/searchjob-design), AUDIT_DB (default design.db).
REPO="${REPO:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
DESIGN_DIR="${DESIGN_DIR:-${TMPDIR:-/tmp}/searchjob-design}"
mkdir -p "$DESIGN_DIR"
AUDIT_DIR="$(cd "$DESIGN_DIR" && pwd)"
AUDIT_DB="${AUDIT_DB:-design.db}"
AUDIT_WIN="$(cygpath -m "$AUDIT_DIR" 2>/dev/null || echo "$AUDIT_DIR")"
REPO_WIN="$(cygpath -m "$REPO" 2>/dev/null || echo "$REPO")"
export REPO AUDIT_DIR AUDIT_DB AUDIT_WIN REPO_WIN
export UV_SYSTEM_CERTS=1
export DATABASE_URL="sqlite:///${AUDIT_WIN}/${AUDIT_DB}"
export SECRET_KEY="${SECRET_KEY:-chiave-di-prova-non-segreta-0123456789abcdef}"
export FIRST_SUPERUSER="${FIRST_SUPERUSER:-mario.finti@esempio.it}"
export FIRST_SUPERUSER_PASSWORD="${AUDIT_PASSWORD:?imposta AUDIT_PASSWORD (password di prova, mai quella reale)}"
export VAULT_PASSWORD="${AUDIT_VAULT_PASSWORD:-$AUDIT_PASSWORD}"
export START_WORKER=false      # nessun task in coda eseguito (niente AI, niente invii)
export SCHEDULE_SEARCH=false   # niente ricerche pianificate
export ROUTING_ENABLED=false   # niente OSRM
export SOURCES_ONLINE=false    # niente letture vere delle fonti (EURES, Jobicy… accese di serie)
export SERVER_LOG=false        # niente file in data/logs
export SYSTEM_NOTICES=false    # niente avvisi veri del sistema sul PC
export API=http://localhost:8010
export WEB=http://localhost:5174
export FRONTEND_HOST="$WEB"
