#!/usr/bin/env bash
# Controllo completo: test backend, lint, build ed E2E. Gira anche su GitHub Actions, Linux e Windows
# (.github/workflows/check.yml), a ogni PR verso main.
# Uso: scripts/check.sh            (gli E2E hanno un backend e dati temporanei loro: vedi scripts/e2e.sh)
#      SKIP_E2E=1 scripts/check.sh
set -euo pipefail
cd "$(dirname "$0")/.."
export UV_SYSTEM_CERTS=1
# File di codice o di regole esclusi per sbaglio da .gitignore (errore 49)
ign=$(git status --porcelain --ignored backend/searchjob roles frontend/src | grep '^!!' | grep -v -e __pycache__ -e 'searchjob/frontend/' || true)
if [ -n "$ign" ]; then echo "File del codice ignorati da git:"; echo "$ign"; exit 1; fi
# Registro degli errori: 5 colonne, regola e gravità Banale/Medio/Grave/Critico (python3 su Linux, `py` su Windows)
py=python3; python3 -c '' 2>/dev/null || py="py -3"
# SOLO_WINDOWS=1 (job «codice-win» della CI, 07/12/2026): niente controlli identici su ogni sistema, già fatti su Linux
# (registro e mappa, ruff, schemi E2E, colori, contrasti, lint e tipi del frontend). Restano test unitari e build.
[ -n "${SOLO_WINDOWS:-}" ] || $py -I scripts/controlla_errori.py
# MAPPA.md: ogni file del runtime ha la sua voce (spec pulizia §3). Avviso finché le PR del ridisegno sono in corso:
# quando R10 chiude (tappa 4b del piano di pulizia) mettere MAPPA_OPZIONI="--blocca" e basta.
MAPPA_OPZIONI=""
[ -n "${SOLO_WINDOWS:-}" ] || $py -I scripts/controlla_mappa.py $MAPPA_OPZIONI
# pytest in parallelo (pytest-xdist): un processo per CPU, ognuno con la sua cartella e il suo database (conftest.py).
# loadfile: i test di un file restano nello stesso processo e nel loro ordine, come in serie (fixture di modulo).
# --durations e faulthandler_timeout: i 5 test più lenti e lo stack di un test fermo da più di 2 minuti.
# SKIP_PYTEST=1 e SKIP_MUTAZIONI=1: la CI li fa in job a parte, in parti (PYTEST_PARTE, MUTAZIONI_PARTE)
[ -n "${SOLO_WINDOWS:-}" ] || (cd backend && uv run ruff check searchjob tests)
if [ -z "${SKIP_PYTEST:-}" ]; then
  (cd backend && uv run pytest -q -n auto --dist loadfile --durations=5 -o faulthandler_timeout=120)
fi
# guardie di sicurezza tolte apposta: il loro test deve fallire (errori 8, 48, 642). Dopo pytest: modifica i sorgenti
if [ -z "${SKIP_MUTAZIONI:-}" ]; then
  (cd backend && uv run python ../scripts/mutazioni.py)
fi
scripts/mypy.sh  # errori di tipo: mai più di backend/mypy-base.txt. Anche su Windows: i rami win32 (msvcrt, DPAPI) li vede solo lì
if [ -z "${SOLO_WINDOWS:-}" ]; then
  scripts/e2e-schemi.sh  # schemi E2E fragili (errori 319-320)
  node scripts/design/colori.mjs --conta  # colori scritti nei componenti: il numero non cresce (spec ridisegno §2.5)
  node scripts/design/contrasti.mjs >/dev/null  # contrasti delle coppie di tokens.css
  (cd frontend && bun run lint >/dev/null && bun run typecheck >/dev/null)
fi
(cd frontend && bun run test:unit 2>&1 | grep -E "^ *[0-9]+ (pass|fail)|seed|^\(fail\)" && bun run build >/dev/null && echo "frontend: lint, tipi, test unitari e build ok")
if [ -z "${SKIP_E2E:-}" ]; then
  scripts/e2e.sh
fi
