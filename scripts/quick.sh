#!/usr/bin/env bash
# Controllo rapido (secondi): lint + test del backend, lint + tipi + test unitari + build del frontend. Niente E2E.
# Da usare dopo ogni modifica; scripts/check.sh (con E2E) una sola volta a fine task.
set -euo pipefail
cd "$(dirname "$0")/.."
export UV_SYSTEM_CERTS=1
(cd backend && uv run ruff check --fix -q searchjob tests && uv run ruff check -q searchjob tests && uv run pytest -q -x -m "not browser" 2>&1 | tail -3)  # browser: in check.sh
scripts/e2e-schemi.sh  # schemi E2E fragili (errori 319-320)
# lint del frontend: se fallisce si mostrano gli errori e lo script esce con errore (regola 55)
(cd frontend && if ! bun run lint >/dev/null 2>&1; then bun run lint 2>&1 | grep -E "━|×" | head -10; exit 1; fi
 if ! bun run typecheck >/dev/null 2>&1; then bun run typecheck 2>&1 | grep "error TS" | head -10; exit 1; fi  # anche tests/
 # test unitari in ordine casuale: se uno fallisce si rilancia con il --seed stampato (errore 293)
 if ! out=$(bun run test:unit 2>&1); then echo "$out" | grep -E "^\(fail\)|seed|^error" | head -10; exit 1; fi
 echo "$out" | grep -E "^ *[0-9]+ pass"
 bun run build 2>&1 | grep -E "error TS|^error|✓ built")
