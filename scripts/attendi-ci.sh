#!/usr/bin/env bash
# Aspetta la CI di una PR: prima che GitHub registri i controlli dell'ultimo commit, poi `gh pr checks --watch`
# (che lanciato subito esce con «no checks reported»: errori 372 e 399).
# Uso: scripts/attendi-ci.sh <numero PR>      (ATTESA_GIRI e ATTESA_PAUSA per cambiare il limite)
set -euo pipefail
pr=${1:?uso: scripts/attendi-ci.sh <numero PR>}
sha=$(gh pr view "$pr" --json headRefOid -q .headRefOid)
for _ in $(seq 1 "${ATTESA_GIRI:-60}"); do
  if [ -n "$(gh run list --commit "$sha" --json databaseId -q '.[].databaseId')" ]; then
    # il giro esiste ma i controlli possono non essere ancora legati alla PR: si aspetta che compaiano
    for _ in $(seq 1 "${ATTESA_GIRI:-60}"); do
      [ "$(gh pr checks "$pr" --json bucket --jq 'length' 2>/dev/null || echo 0)" != "0" ] && break
      sleep "${ATTESA_PAUSA:-5}"
    done
    gh pr checks "$pr" --watch || true
    # l'uscita di --watch non basta (con un controllo rosso è uscito con 0): si rilegge l'esito di ogni controllo
    conta=$(gh pr checks "$pr" --json bucket --jq '[.[] | select(.bucket != "pass" and .bucket != "skipping")] | length')
    totale=$(gh pr checks "$pr" --json bucket --jq 'length')
    if [ "$conta" != "0" ] || [ "$totale" = "0" ]; then
      echo "attendi-ci: $conta controlli non verdi su $totale (rossi, annullati o in corso): non è un verde" >&2
      exit 1
    fi
    exit 0
  fi
  sleep "${ATTESA_PAUSA:-5}"
done
echo "attendi-ci: nessun giro di CI registrato per $sha (non è un verde)" >&2
exit 1
