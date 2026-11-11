#!/usr/bin/env bash
# Commit + push con il trailer della sessione (letto da .git/searchjob-trailer, mai committato).
# Uso: scripts/commit.sh "messaggio" [percorsi...]   (senza percorsi: tutto il repository, .gitignore escluso)
#      NO_PUSH=1 scripts/commit.sh …                 (solo commit, quando la tappa non pubblica)
set -euo pipefail
cd "$(dirname "$0")/.."
msg=$1; shift
paths=("$@"); [ ${#paths[@]} -eq 0 ] && paths=(.)  # tutto: .gitignore esclude data/, .env e i segreti
git add -A "${paths[@]}" 2>/dev/null || true
trailer=$(cat .git/searchjob-trailer 2>/dev/null || true)
git commit -q -m "$msg" ${trailer:+-m "$trailer"}
[ "${NO_PUSH:-}" = 1 ] || for i in 1 2 3 4; do git push -q origin "$(git branch --show-current)" 2>/dev/null && break || sleep $((2**i)); done
git log --oneline -1
