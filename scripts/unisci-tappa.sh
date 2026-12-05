#!/usr/bin/env bash
# Unisce una PR solo con 8 controlli su 8 verdi, poi riallinea main e pulisce branch e worktree uniti.
# Uso: scripts/unisci-tappa.sh <n>      (-h per l'aiuto). Da lanciare dal checkout principale (main).
# Non tocca mai worktree con modifiche non committate né branch non uniti in main.
set -uo pipefail
case "${1:-}" in
  "") echo "Uso: scripts/unisci-tappa.sh <n>  (merge squash se 8/8 verdi, pull ff-only di main, pulizia di branch e worktree uniti)"; exit 2 ;;
  -h|--help) echo "Uso: scripts/unisci-tappa.sh <n>  (merge squash se 8/8 verdi, pull ff-only di main, pulizia di branch e worktree uniti)"; exit 0 ;;
esac
n="$1"
st=$(gh pr view "$n" --json state --jq .state 2>/dev/null)
[ "$st" = "MERGED" ] && { echo "unisci: PR #$n già unita, niente da fare"; exit 0; }
[ "$st" = "OPEN" ] || { echo "unisci: PR #$n non aperta (stato ${st:-sconosciuto})"; exit 1; }
verdi=$(gh pr view "$n" --json statusCheckRollup --jq '[.statusCheckRollup[]? | select((.conclusion // .state) == "SUCCESS")] | length')
[ "${verdi:-0}" -eq 8 ] || { echo "unisci: PR #$n non verde, controlli verdi ${verdi:-0} su 8: non unita"; exit 1; }
head=$(gh pr view "$n" --json headRefName --jq .headRefName)
# Senza --delete-branch: fallisce se il branch è aperto in un worktree (e allora lo script si fermava a metà).
gh pr merge "$n" --squash || { echo "unisci: merge di #$n fallito"; exit 1; }
git push -q origin --delete "$head" 2>/dev/null || true
git fetch -q origin main
git checkout -q main
git pull -q --ff-only origin main || { echo "unisci: unita, ma pull ff-only di main fallito"; exit 1; }
wtr=0
# Col merge squash il branch non risulta «unito» a main: si toglie il worktree del branch della PR (unita su GitHub),
# ovunque sia (anche accanto al repo, errore J2-8), solo se pulito e mai il checkout principale (prima voce della
# lista); i worktree degli agenti sono bloccati, quindi serve -f -f.
while IFS= read -r wt; do
  br=$(git -C "$wt" rev-parse --abbrev-ref HEAD 2>/dev/null)
  [ "$br" = "$head" ] || continue
  [ -z "$(git -C "$wt" status --porcelain --untracked-files=no)" ] || { echo "unisci: $wt ha modifiche, lasciato"; continue; }
  # su Windows la cartella resta in uso finché l'agente che aspettava la CI è vivo (errore 651): si dice, non si tace
  git worktree remove -f -f "$wt" 2>/dev/null && wtr=$((wtr+1)) ||
    echo "unisci: $wt in uso, da togliere a fine blocco: git worktree remove -f -f \"$wt\" && git worktree prune"
done < <(git worktree list --porcelain | sed -n 's/^worktree //p' | tail -n +2)
git worktree list --porcelain | grep -qx "branch refs/heads/$head" || git branch -D "$head" >/dev/null 2>&1 || true
git worktree prune
brr=0
while IFS= read -r b; do
  [ "$b" = "main" ] && continue
  git branch -d "$b" >/dev/null 2>&1 && brr=$((brr+1))
done < <(git branch --merged main --format='%(refname:short)')
echo "unisci: PR #$n unita (8/8), main $(git rev-parse --short HEAD), worktree rimossi $wtr, branch locali cancellati $brr"
