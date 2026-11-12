#!/usr/bin/env bash
# Controllo prima della PR: niente residui di debug nel diff e rapporto contro i file davvero toccati.
# Uso: scripts/prepr.sh   (esce con errore se trova residui)
set -uo pipefail
cd "$(dirname "$0")/.."
git fetch -q origin main 2>/dev/null || true
git diff --stat origin/main...HEAD | tail -1
hits=$(git diff origin/main...HEAD -- backend/searchjob frontend/src frontend/tests backend/tests \
  | grep -nE '^\+.*(console\.log|debugger|\.only\(|breakpoint\(\)|pdb\.set_trace|\bprint\()' | head -10)
[ -z "$hits" ] && echo "prepr: nessun residuo" || { echo "prepr: residui nel diff:"; echo "$hits"; exit 1; }
"$(dirname "$0")/mypy.sh" || exit 1  # i tipi non peggiorano (base in backend/mypy-base.txt)
