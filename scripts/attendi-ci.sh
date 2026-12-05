#!/usr/bin/env bash
# Aspetta la CI di una PR: prima che GitHub registri i controlli dell'ultimo commit, poi `gh pr checks --watch`
# (che lanciato subito esce con «no checks reported»: errori 372 e 399).
# Uso: scripts/attendi-ci.sh <numero PR>      (ATTESA_GIRI e ATTESA_PAUSA per cambiare il limite)
set -euo pipefail
pr=${1:?uso: scripts/attendi-ci.sh <numero PR>}
sha=$(gh pr view "$pr" --json headRefOid -q .headRefOid)
for _ in $(seq 1 "${ATTESA_GIRI:-60}"); do
  if [ -n "$(gh run list --commit "$sha" --json databaseId -q '.[].databaseId')" ]; then
    exec gh pr checks "$pr" --watch
  fi
  sleep "${ATTESA_PAUSA:-5}"
done
echo "attendi-ci: nessun giro di CI registrato per $sha (non è un verde)" >&2
exit 1
