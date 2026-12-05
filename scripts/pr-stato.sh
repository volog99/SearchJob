#!/usr/bin/env bash
# Stato di una PR in una riga: head corta, stato, mergeable e controlli per esito.
# Uso: scripts/pr-stato.sh <n>
set -uo pipefail
case "${1:-}" in
  "") echo "Uso: scripts/pr-stato.sh <n>  (una riga: head, stato, mergeable, controlli verdi/rossi/in corso)"; exit 2 ;;
  -h|--help) echo "Uso: scripts/pr-stato.sh <n>  (una riga: head, stato, mergeable, controlli verdi/rossi/in corso)"; exit 0 ;;
esac
n="$1"
gh pr view "$n" --json headRefOid,state,mergeable,statusCheckRollup --jq '
  [.statusCheckRollup[]? | if .status == null then (if .state == "SUCCESS" then "ok" elif (.state == "PENDING" or .state == "EXPECTED") then "att" else "ko" end)
    elif .status != "COMPLETED" then "att"
    elif .conclusion == "SKIPPED" then "salt"
    elif (.conclusion == "SUCCESS" or .conclusion == "NEUTRAL") then "ok" else "ko" end] as $c
  | "PR #'"$n"' head \(.headRefOid[0:7]) \(.state) mergeable=\(.mergeable) controlli \($c|length): verdi \($c|map(select(.=="ok" or .=="salt"))|length) (saltati \($c|map(select(.=="salt"))|length)), rossi \($c|map(select(.=="ko"))|length), in corso \($c|map(select(.=="att"))|length)"'
