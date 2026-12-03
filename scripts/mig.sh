#!/usr/bin/env bash
# Nuova migrazione provata su DB vuoto: autogenerate → up → down → up → alembic check (solo l'esito).
# Uso: scripts/mig.sh 0024 nome_breve
set -euo pipefail
cd "$(dirname "$0")/../backend"
db=$(mktemp -u --suffix=.db)
# su Windows Python non capisce /tmp/… dentro DATABASE_URL (Git Bash non lo converte): percorso C:/… (errore 380)
if command -v cygpath >/dev/null; then db=$(cygpath -m "$db"); fi
export DATABASE_URL="sqlite:///$db"
# senza .env (container nuovo) le impostazioni obbligatorie mancano e alembic fallisce in silenzio: valori di prova
export SECRET_KEY="${SECRET_KEY:-chiave-di-prova-per-le-migrazioni-0123456789}"
export FIRST_SUPERUSER="${FIRST_SUPERUSER:-admin@example.com}" FIRST_SUPERUSER_PASSWORD="${FIRST_SUPERUSER_PASSWORD:-password-di-prova-123}"
prev=$(uv run alembic heads 2>/dev/null | awk '{print $1}')
uv run alembic upgrade head >/dev/null 2>&1
uv run alembic revision --autogenerate -m "$2" --rev-id "$1" 2>&1 | grep -E "Detected" || true
f=$(ls searchjob/alembic/versions/"$1"_*.py)
grep -n "nullable=False" "$f" | grep -v "server_default\|create_table\|sa.Column('id'" | grep "add_column" \
  && echo "ATTENZIONE: colonne NOT NULL senza server_default in $f"
grep -n "constraint name is None\|(None," "$f" && echo "ATTENZIONE: vincolo senza nome in $f"
rm -f "$db"
uv run alembic upgrade head >/dev/null 2>&1 && uv run alembic downgrade "$prev" >/dev/null 2>&1 \
  && uv run alembic upgrade head >/dev/null 2>&1 && uv run alembic check 2>&1 | tail -1
rm -f "$db"
