#!/usr/bin/env bash
# Controllo prima della PR: niente residui di debug nel diff e rapporto contro i file davvero toccati.
# Uso: scripts/prepr.sh   (esce con errore se trova residui)
set -uo pipefail
cd "$(dirname "$0")/.."
git fetch -q origin main 2>/dev/null || true
git diff --stat origin/main...HEAD | tail -1
hits=$(git diff origin/main...HEAD -- backend/searchjob frontend/src frontend/tests backend/tests \
  | grep -nE '^\+.*(console\.log|debugger|\.only\(|breakpoint\(\)|pdb\.set_trace|\bprint\()' \
  | grep -v 'prepr: ok' | head -10)  # «# prepr: ok, <motivo>» sulla riga: uso voluto (es. codice di un processo figlio)
[ -z "$hits" ] && echo "prepr: nessun residuo" || { echo "prepr: residui nel diff:"; echo "$hits"; exit 1; }
git diff --quiet origin/main...HEAD -- backend/searchjob frontend/src roles \
  || ! git diff --quiet origin/main...HEAD -- docs/roadmap.md \
  || echo "prepr: avviso, codice cambiato ma docs/roadmap.md no (aggiornalo se cambia lo stato)"
"$(dirname "$0")/client.sh" --verifica || exit 1  # il client TypeScript segue l'API del backend (S4)
"$(dirname "$0")/mypy.sh" || exit 1  # i tipi non peggiorano (base in backend/mypy-base.txt)
