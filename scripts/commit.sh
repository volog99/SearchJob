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
branch=$(git branch --show-current)
# dopo un'unione con squash il branch remoto ha la storia vecchia: si unisce tenendo il nostro albero (niente force)
if [ "${NO_PUSH:-}" != 1 ] && git fetch -q origin "$branch" 2>/dev/null && ! git merge-base --is-ancestor "origin/$branch" HEAD; then
  git merge -q -s ours --no-edit "origin/$branch" -m "Storia remota del branch già unita in main"
fi
pushed=0
[ "${NO_PUSH:-}" = 1 ] || for i in 1 2 3 4; do git push -q origin "$branch" 2>/dev/null && { pushed=1; break; } || sleep $((2**i)); done
[ "${NO_PUSH:-}" = 1 ] || [ $pushed = 1 ] || echo "commit.sh: PUSH NON RIUSCITO su $branch (controlla con git status -sb)" >&2
git log --oneline -1
