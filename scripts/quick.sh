#!/usr/bin/env bash
# Controllo rapido (secondi): lint + test del backend, lint + build del frontend. Niente E2E.
# Da usare dopo ogni modifica; scripts/check.sh (con E2E) una sola volta a fine task.
set -euo pipefail
cd "$(dirname "$0")/.."
export UV_SYSTEM_CERTS=1
(cd backend && uv run ruff check --fix -q searchjob tests && uv run ruff check -q searchjob tests && uv run pytest -q -x -m "not browser" 2>&1 | tail -3)  # browser: in check.sh
(cd frontend && bun run lint >/dev/null 2>&1 || bun run lint 2>&1 | grep -E "━|×" | head -10; bun run build 2>&1 | grep -E "error|✓ built")
