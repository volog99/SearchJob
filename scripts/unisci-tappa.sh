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
gh pr merge "$n" --squash --delete-branch || { echo "unisci: merge di #$n fallito"; exit 1; }
git fetch -q origin main
git checkout -q main
git pull -q --ff-only origin main || { echo "unisci: unita, ma pull ff-only di main fallito"; exit 1; }
wtr=0
# Worktree agent-*: solo se il branch è unito in main e il worktree è pulito.
while IFS= read -r wt; do
  br=$(git -C "$wt" rev-parse --abbrev-ref HEAD 2>/dev/null)
  { [ -z "$br" ] || [ "$br" = "HEAD" ]; } && continue
  git merge-base --is-ancestor "$br" main 2>/dev/null || git branch --merged main --format='%(refname:short)' | grep -qx "$br" || continue
  [ -z "$(git -C "$wt" status --porcelain)" ] || continue
  git worktree remove "$wt" 2>/dev/null && wtr=$((wtr+1))
done < <(git worktree list --porcelain | sed -n 's/^worktree //p' | grep '/\.claude/worktrees/agent-')
git worktree prune
brr=0
while IFS= read -r b; do
  [ "$b" = "main" ] && continue
  git branch -d "$b" >/dev/null 2>&1 && brr=$((brr+1))
done < <(git branch --merged main --format='%(refname:short)')
echo "unisci: PR #$n unita (8/8), main $(git rev-parse --short HEAD), worktree rimossi $wtr, branch locali cancellati $brr"
