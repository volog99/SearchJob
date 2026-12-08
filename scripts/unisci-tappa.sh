#!/usr/bin/env bash
# Unisce una PR solo con i controlli verdi, poi riallinea main e pulisce branch e worktree uniti.
# Uso: scripts/unisci-tappa.sh <n>      (-h per l'aiuto). Da lanciare dal checkout principale (main).
# Non tocca mai worktree con modifiche non committate né branch non uniti in main.
# Verdi: 14 controlli pesanti su 14 (backend ed E2E: 3 giri su Linux, 1 su Windows) oppure, per una PR di soli documenti, job pesanti saltati dalla CI
# e «Documenti» verde. «Soli documenti» deve dirlo anche questo script (scripts/controlli_pr.py di main, sulla head
# dei controlli): una PR di codice con job saltati per errore non si unisce. Mai con controlli mancanti o in corso.
# Un solo controllo rosso e tutti gli altri verdi: un solo rilancio del job fallito (solo al tentativo 1 del run,
# quindi mai due nemmeno rieseguendo lo script) e si aspetta l'esito. Se torna verde il test è instabile: va in
# docs/ottimizzazione/instabili.md con un commit sul branch `instabili` (fatto senza toccare il checkout) e una PR di
# soli documenti, da unire con questo script. Un test che c'era già esce «da mettere nella stabilità»; si unisce lo stesso.
set -uo pipefail
uso="Uso: scripts/unisci-tappa.sh <n>  (merge squash se i controlli sono verdi, un rilancio se uno solo è rosso, pull ff-only di main, pulizia di branch e worktree uniti)"
case "${1:-}" in
  "") echo "$uso"; exit 2 ;;
  -h|--help) echo "$uso"; exit 0 ;;
esac
n="$1"
cpr="$(cd "$(dirname "$0")" && pwd)/controlli_pr.py"
if [ -n "${PYTHON:-}" ]; then py=("$PYTHON"); elif python3 -c '' 2>/dev/null; then py=(python3); else py=(py -3); fi
st=$(gh pr view "$n" --json state --jq .state 2>/dev/null)
[ "$st" = "MERGED" ] && { echo "unisci: PR #$n già unita, niente da fare"; exit 0; }
[ "$st" = "OPEN" ] || { echo "unisci: PR #$n non aperta (stato ${st:-sconosciuto})"; exit 1; }
# Tipo della PR calcolato qui; se qualcosa non torna (fetch, head diversa da quella dei controlli) è «codice»: 14/14.
tipo=codice
sha=$(gh pr view "$n" --json headRefOid --jq .headRefOid 2>/dev/null)
[ -n "$sha" ] || { echo "unisci: head della PR #$n non letta: non unita"; exit 1; }
if git fetch -q origin main 2>/dev/null && git fetch -q origin "refs/pull/$n/head" 2>/dev/null &&
   [ "$(git rev-parse FETCH_HEAD 2>/dev/null)" = "$sha" ]; then
  tipo=$("${py[@]}" -I "$cpr" tipo origin/main "$sha")
fi
# Il JSON dei controlli si legge una volta per giro e serve sia a `esito` sia al ricontrollo degli E2E «aggiornamento
# pulito»: se la lettura fallisce il file resta vuoto e `esito` dà «no», quindi non si unisce.
roll=$(mktemp); trap 'rm -f "$roll"' EXIT
esito() { gh pr view "$n" --json statusCheckRollup,isDraft,headRefOid > "$roll" 2>/dev/null || : > "$roll"; "${py[@]}" -I "$cpr" esito "$tipo" < "$roll"; }
v=$(esito)
if [ "${v%% *}" = rilancia ]; then
  rest=${v#rilancia }; run=${rest%% *}; rosso=${rest#* }
  att=$(gh run view "$run" --json attempt --jq .attempt 2>/dev/null)
  [ "${att:-0}" = 1 ] || { echo "unisci: PR #$n con «$rosso» rosso e run $run già rilanciato (tentativo ${att:-?}): non unita"; exit 1; }
  echo "unisci: «$rosso» rosso e tutti gli altri verdi: rilancio del job (una volta sola) e attesa dell'esito"
  gh run rerun "$run" --failed || { echo "unisci: rilancio del run $run non riuscito: non unita"; exit 1; }
  # Un watch partito prima che il rilancio sia registrato vedrebbe il tentativo 1, già finito: si aspetta il
  # tentativo 2 (al più 2 minuti), poi il watch segue il run fino alla fine (gli E2E hanno 40 minuti di timeout).
  for _ in $(seq 1 "${UNISCI_ATTESA:-40}"); do
    att=$(gh run view "$run" --json attempt --jq .attempt 2>/dev/null)
    [ "${att:-0}" -gt 1 ] 2>/dev/null && break
    sleep 3
  done
  [ "${att:-0}" -gt 1 ] 2>/dev/null ||
    { echo "unisci: rilancio del run $run non ancora partito: rilancia lo script tra qualche minuto"; exit 1; }
  timeout 3000 gh run watch "$run" --exit-status --interval 30 >/dev/null 2>&1
  v=$(esito)
  [ "${v%% *}" = rilancia ] && v="no «$rosso» ancora rosso dopo il rilancio"
fi
[ "${v%% *}" = unisci ] || { echo "unisci: PR #$n non verde (${v#no }): non unita"; exit 1; }
# E2E «1 giro, aggiornamento pulito» (decisione del capo, 07/12/2026): il nome lo scrive il workflow, quindi qui si
# rifà il calcolo con questo script: la head deve essere un'unione di git di main, senza conflitti né modifiche a
# mano, di una head che ha già passato gli E2E «3 giri». Altrimenti non si unisce.
if grep -q "aggiornamento pulito" "$roll"; then
  git fetch -q origin main "refs/pull/$n/head" 2>/dev/null || true
  [ "$("${py[@]}" -I "$cpr" giri origin/main "$sha")" = 1 ] ||
    { echo "unisci: PR #$n con E2E «aggiornamento pulito» ma la head non è un'unione pulita di main dopo i 3 giri: non unita"; exit 1; }
fi
# Test instabili: i job rossi nei tentativi precedenti dei run dei controlli, ora verdi. Si leggono dai run e non da
# questo giro, così vengono annotati anche se il rilancio è partito in un giro precedente dello script (o a mano).
rossi=() nomis=()
while IFS= read -r r; do
  a=$(gh run view "$r" --json attempt --jq .attempt 2>/dev/null)
  [ "${a:-1}" -gt 1 ] 2>/dev/null || continue
  for ((k = 1; k < a; k++)); do
    j=$(gh run view "$r" --attempt "$k" --json jobs \
      --jq '[.jobs[] | select(.conclusion == "failure" or .conclusion == "timed_out") | .name] | join(", ")' 2>/dev/null)
    [ -n "$j" ] || continue
    rossi+=("$j")
    nomis+=("$(timeout 120 gh run view "$r" --attempt "$k" --log-failed 2>/dev/null | "${py[@]}" -I "$cpr" nomi)")
  done
done < <(gh pr view "$n" --json statusCheckRollup,isDraft 2>/dev/null | "${py[@]}" -I "$cpr" runs)
come="${v#unisci }"
[ ${#rossi[@]} -eq 0 ] || come="$come dopo un rilancio"

# Righe in instabili.md sul branch `instabili`, con un indice temporaneo e commit-tree: né il checkout né main
# cambiano, il pull --ff-only resta libero, mai push su main. Base: origin/instabili solo se ha una PR aperta
# (altrimenti è un resto già unito o chiuso) e allora la PR c'è già; se no origin/main e una PR nuova.
annota_instabili() {
  local br=instabili base=origin/main tmp blob tree c again="" k aperte
  aperte=$(gh pr list --head "$br" --state open --json number --jq length 2>/dev/null)
  if [ "${aperte:-0}" -gt 0 ] 2>/dev/null; then
    git fetch -q origin "+refs/heads/$br:refs/remotes/origin/$br" && base="origin/$br" || return 1
  fi
  tmp="$(git rev-parse --absolute-git-dir)/instabili-tmp"
  rm -rf "$tmp" && mkdir -p "$tmp" || return 1
  git show "$base:docs/ottimizzazione/instabili.md" > "$tmp/instabili.md" 2>/dev/null || : > "$tmp/instabili.md"
  for k in "${!rossi[@]}"; do
    again+=$(printf '%s\n' "${nomis[$k]}" | "${py[@]}" -I "$cpr" annota "$tmp/instabili.md" "$(date +%d/%m/%Y)" "${rossi[$k]}")$'\n' ||
      { rm -rf "$tmp"; return 1; }
  done
  blob=$(git hash-object -w "$tmp/instabili.md") &&
    GIT_INDEX_FILE="$tmp/index" git read-tree "$base" &&
    GIT_INDEX_FILE="$tmp/index" git update-index --add --cacheinfo "100644,$blob,docs/ottimizzazione/instabili.md" &&
    tree=$(GIT_INDEX_FILE="$tmp/index" git write-tree) &&
    c=$(git commit-tree "$tree" -p "$base" -m "Test instabili della PR #$n") &&
    git push -q origin "+$c:refs/heads/$br" || { rm -rf "$tmp"; return 1; }
  rm -rf "$tmp"
  [ "${aperte:-0}" -gt 0 ] 2>/dev/null ||
    gh pr create --base main --head "$br" --title "Registro dei test instabili" \
      --body "Test instabili annotati da scripts/unisci-tappa.sh (un rilancio verde). Solo documenti." >/dev/null
  echo "unisci: test instabili annotati sul branch $br (PR «Registro dei test instabili»)"
  while IFS= read -r t; do [ -z "$t" ] || echo "unisci: da mettere nella stabilità: $t"; done <<< "$again"
  return 0
}
head=$(gh pr view "$n" --json headRefName --jq .headRefName)
# Senza --delete-branch: fallisce se il branch è aperto in un worktree (e allora lo script si fermava a metà).
# --match-head-commit: se qualcuno ha spinto commit dopo il controllo, GitHub rifiuta il merge.
gh pr merge "$n" --squash --match-head-commit "$sha" || { echo "unisci: merge di #$n fallito"; exit 1; }
git push -q origin --delete "$head" 2>/dev/null || true
# Il main da aggiornare è quello del worktree PRINCIPALE, non la cartella o il branch di chi lancia lo script (prima
# `checkout main` + `pull` giravano lì: da un worktree falliva e il pull andava sul branch sbagliato, «non
# fast-forward»). Un'altra regia può aver unito nel frattempo: si rilegge origin/main. Mai reset: solo ff-only, così
# un commit locale non si perde; l'unione è già avvenuta, quindi niente errore di uscita.
main_dir=$(git worktree list --porcelain | sed -n 's/^worktree //p' | head -n 1)
git -C "$main_dir" fetch -q origin main 2>/dev/null
if [ "$(git -C "$main_dir" rev-parse --abbrev-ref HEAD 2>/dev/null)" != main ]; then
  echo "unisci: PR #$n unita, ma il checkout principale ($main_dir) non è su main: main locale non aggiornato (git switch main && git pull --ff-only)"
elif [ "$(git -C "$main_dir" rev-list --count origin/main..main 2>/dev/null)" != 0 ]; then
  echo "unisci: PR #$n unita, ma il main locale ha commit propri (non in origin/main): non toccato, aggiornalo a mano (git pull --rebase)"
elif ! git -C "$main_dir" merge -q --ff-only origin/main 2>/dev/null; then
  echo "unisci: PR #$n unita, ma main locale non aggiornabile (modifiche locali in conflitto?): git -C \"$main_dir\" pull --ff-only"
fi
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
git worktree list --porcelain | grep -qx "branch refs/heads/$head" || git -C "$main_dir" branch -D "$head" >/dev/null 2>&1 || true
git -C "$main_dir" worktree prune
brr=0
while IFS= read -r b; do
  [ "$b" = "main" ] && continue
  git -C "$main_dir" branch -d "$b" >/dev/null 2>&1 && brr=$((brr+1))
done < <(git -C "$main_dir" branch --merged main --format='%(refname:short)')
echo "unisci: PR #$n unita ($come), main $(git -C "$main_dir" rev-parse --short main), worktree rimossi $wtr, branch locali cancellati $brr"
if [ ${#rossi[@]} -gt 0 ]; then
  annota_instabili || echo "unisci: annotazione dei test instabili non riuscita ($(date +%d/%m/%Y): ${rossi[*]}; ${nomis[*]}): scrivila a mano"
fi
