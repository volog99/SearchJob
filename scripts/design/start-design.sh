#!/usr/bin/env bash
# Avvia backend (:8010) e frontend dev (:5174) sul DB di prova di env-design.sh, in background, con i log in
# DESIGN_DIR. Uso: AUDIT_PASSWORD=... bash scripts/design/start-design.sh [--fresh] > start.log 2>&1
# Mai in pipe con `| tail`: i server tengono aperta la pipe e il comando non torna (errori.md, regola 192).
set -euo pipefail
source "$(dirname "$0")/env-design.sh"
cd "$AUDIT_DIR"
if [ "${1:-}" = "--fresh" ]; then rm -f "$AUDIT_DB" "$AUDIT_DB"-*; fi
PY="$REPO/backend/.venv/Scripts/python.exe"
[ -x "$PY" ] || PY="$REPO/backend/.venv/bin/python"
[ -x "$PY" ] || (cd "$REPO/backend" && uv sync --frozen -q)
(cd "$REPO/backend" && "$PY" -m alembic upgrade head >"$AUDIT_DIR/alembic.log" 2>&1 \
  && "$PY" searchjob/initial_data.py >>"$AUDIT_DIR/alembic.log" 2>&1) \
  || { echo "Migrazioni fallite:"; tail -5 "$AUDIT_DIR/alembic.log"; exit 1; }
# Avvio staccato con Start-Process: da Git Bash, con nohup la console resta agganciata e il comando non torna.
# Il backend esce verso internet solo attraverso un proxy inesistente: nessuna chiamata esterna possibile.
W() { cygpath -w "$1"; }
LOGS="$(W "$AUDIT_DIR")"
PS_API="Start-Process -FilePath '$(W "$PY")' -ArgumentList '-m','uvicorn','searchjob.main:app','--host','127.0.0.1','--port','8010' -WorkingDirectory '$(W "$REPO/backend")' -WindowStyle Hidden -RedirectStandardOutput '$LOGS\\api.out.log' -RedirectStandardError '$LOGS\\api.log'"
PS_WEB="Start-Process -FilePath '$(W "$(command -v bun)")' -ArgumentList 'run','dev','--port','5174','--strictPort','--host','localhost' -WorkingDirectory '$(W "$REPO/frontend")' -WindowStyle Hidden -RedirectStandardOutput '$LOGS\\web.log' -RedirectStandardError '$LOGS\\web.err.log'"
HTTP_PROXY=http://127.0.0.1:9 HTTPS_PROXY=http://127.0.0.1:9 NO_PROXY=localhost,127.0.0.1 \
  powershell.exe -NoProfile -Command "$PS_API" </dev/null
VITE_API_URL="$API" powershell.exe -NoProfile -Command "$PS_WEB" </dev/null
for _ in $(seq 1 60); do
  curl -sf "$API/api/v1/utils/health-check/" >/dev/null && curl -sf "$WEB/" >/dev/null && { echo "pronto: $WEB (API $API)"; exit 0; }
  sleep 1
done
echo "Avvio non riuscito"; tail -5 "$AUDIT_DIR/api.log"; tail -5 "$AUDIT_DIR/web.log"; exit 1
