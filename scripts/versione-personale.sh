#!/usr/bin/env bash
# Versione personale di SearchJob (spec pulizia §2): dal repo di sviluppo genera la copia d'uso con i soli file del
# runtime (scripts/versione-personale.manifest), senza commenti, docstring e note di provenienza; la controlla e, solo
# se ogni controllo è verde, sostituisce quella in uso. data/ e .env non si toccano mai; la versione tolta va in
# <cartella>.precedente. Con SearchJob aperto aspetta e non scrive.
#
# Uso: scripts/versione-personale.sh [--destinazione DIR] [--ref REF]   prepara, controlla, sostituisce
#      scripts/versione-personale.sh --ripristina [--destinazione DIR]  rimette la versione precedente
#      scripts/versione-personale.sh --prova DIR [--ref REF]            prepara e controlla in DIR, non sostituisce
# Controlli: manifest e nomi estranei (pulizia_controlli.py), test del backend e mypy sulla copia (i test del repo
# su una cartella temporanea), build del frontend della copia e test unitari, avvio con health-check.
# VP_CONTROLLI=<script bash> sostituisce i controlli (solo per i test dello script); VP_ATTESA: secondi di attesa
# se SearchJob è aperto (1800). PYTHON: interprete con pyyaml e jinja2 (di base quello del backend, con uv).
set -euo pipefail
export PYTHONUTF8=1  # messaggi con le lettere accentate anche quando l'uscita va in un file o in una pipe
# Lanciato da «Aggiorna» dell'app eredita da avvia.ps1 le variabili del riavvio: pytest e il backend di prova le
# vedrebbero (un test della modalità sviluppatore fallisce e `exit_later` chiude pytest). Qui non servono mai.
unset RESTART_ON_APPLY UPDATE_ON_EXIT
repo=$(cd "$(dirname "$0")/.." && pwd)
dest="$HOME/Desktop/SearchJob"
ref=main
mode=aggiorna
work=""
while [ $# -gt 0 ]; do
  case "$1" in
    --destinazione) dest="$2"; shift 2 ;;
    --ref) ref="$2"; shift 2 ;;
    --ripristina) mode=ripristina; shift ;;
    --prova) mode=prova; work="$2"; shift 2 ;;
    *) echo "Opzione sconosciuta: $1 (vedi l'uso in cima a scripts/versione-personale.sh)"; exit 2 ;;
  esac
done
native() { if command -v cygpath >/dev/null 2>&1; then cygpath -m "$1"; else printf '%s\n' "$1"; fi; }
if [ -n "${PYTHON:-}" ]; then py=("$PYTHON"); else py=(uv run --project "$(native "$repo/backend")" --quiet python); fi
run_py() { "${py[@]}" "$(native "$repo/scripts/$1")" "${@:2}"; }
dest=$(native "$dest")

# Blocco contro due giri insieme (aggiornamento o ripristino), con il numero del processo: se quel processo non c'è
# più (corrente staccata, finestra chiusa: il trap non è girato) il blocco è scaduto e si riprende.
lock="$dest.aggiornamento"
take_lock() {
  if ! mkdir "$lock" 2>/dev/null; then
    owner=$(cat "$lock/pid" 2>/dev/null || true)
    if [ -n "$owner" ] && kill -0 "$owner" 2>/dev/null; then
      echo "Un aggiornamento della versione personale è già in corso: aspetta che finisca."; exit 2
    fi
    echo "Tolgo il blocco lasciato da un giro interrotto."
    rm -rf "$lock"
    mkdir "$lock" 2>/dev/null || { echo "Un altro giro è partito adesso: riprova tra poco."; exit 2; }
  fi
  echo "$$" > "$lock/pid"
}

if [ "$mode" = ripristina ]; then
  take_lock
  trap 'rm -rf "$lock"' EXIT
  run_py pulizia_copia.py ripristina --destinazione "$dest" --attesa "${VP_ATTESA:-1800}"
  exit $?
fi

if [ "$mode" = aggiorna ]; then
  take_lock
  trap 'rm -rf "$lock"' EXIT
  # un giro interrotto si rimette a posto per primo: i suoi file possono essere ancora nella `.nuova`
  run_py pulizia_copia.py recupera --destinazione "$dest" --attesa "${VP_ATTESA:-1800}"
  work=$(mktemp -d)
  # la copia nuova accanto a quella in uso: stessa unità, così la sostituzione è uno spostamento (os.replace)
  new="$dest.nuova"
  if [ -e "$new/data" ] || [ -e "$new/.env" ] || [ -e "$new/.git" ]; then
    echo "$new contiene dati o un repository: non la tocco."; rm -rf "$work"; exit 2
  fi
  rm -rf "$new"
  trap 'rm -rf "$work" "$new" "$lock"' EXIT
else
  [ -e "$work" ] && { echo "La cartella di prova $work esiste già: scegline una nuova."; exit 2; }
  mkdir -p "$work"
  new="$work/nuova"
fi
commit=$(git -C "$repo" rev-parse --verify --quiet "$ref^{commit}") || { echo "Non trovo la versione «$ref» nel repo di sviluppo."; exit 2; }
fail() { echo "Controllo non superato: $1. La copia in uso non è stata toccata (dettagli sopra)."; exit 1; }
step() { echo; echo "== $1"; }

step "Preparo la copia di $ref (${commit:0:7})"
mkdir -p "$work/sorgente"
git -C "$repo" archive "$commit" | tar -x -C "$work/sorgente"
run_py pulizia_copia.py copia --sorgente "$(native "$work/sorgente")" --destinazione "$(native "$new")" \
  --commit "$commit" --ref "$ref" --origine "$(native "$repo")"

if [ -n "${VP_CONTROLLI:-}" ]; then
  step "Controlli (sostituiti da VP_CONTROLLI)"
  bash "$VP_CONTROLLI" "$work/sorgente" "$new" || fail "controlli"
else
  step "Manifest e nomi estranei"
  run_py pulizia_controlli.py controlla --sorgente "$(native "$work/sorgente")" --copia "$(native "$new")" \
    || fail "manifest o nomi estranei"
  # Il repo con i file del runtime puliti: i test del repo girano sul codice della copia.
  cp -r "$work/sorgente" "$work/verifica"
  cp -r "$new/." "$work/verifica/"
  rm -f "$work/verifica/.versione-personale.json"
  # repo git locale: alcuni test del repo leggono `git ls-files` (nomi dei file, caratteri di controllo)
  git -C "$work/verifica" init -q
  git -C "$work/verifica" add -A
  git -C "$work/verifica" -c user.name=SearchJob -c user.email=searchjob@localhost -c commit.gpgsign=false \
    commit -q -m "Copia da verificare"
  export UV_SYSTEM_CERTS=1
  step "Test del backend sulla copia"
  skip=$(run_py pulizia_controlli.py test-esclusi --sorgente "$(native "$work/sorgente")" | tr -d '\r')
  # shellcheck disable=SC2086  # un argomento --deselect=... per riga, senza spazi
  (cd "$work/verifica/backend" && uv sync --frozen --quiet && uv run pytest -q -p no:cacheprovider -n auto --dist loadfile \
    -m "not browser" $skip 2>&1 | tail -5; exit "${PIPESTATUS[0]}") || fail "test del backend"
  step "Tipi (mypy) sulla copia"
  (cd "$work/verifica" && scripts/mypy.sh) || fail "mypy"
  step "Frontend della copia: build e test unitari"
  (cd "$new/frontend" && bun install --frozen-lockfile >/dev/null && bun run build >/dev/null) || fail "build del frontend"
  only=$(run_py pulizia_controlli.py test-esclusi --frontend --sorgente "$(native "$work/sorgente")" | tr -d '\r')
  (cd "$work/verifica/frontend" && bun install --frozen-lockfile >/dev/null \
   && bun test --randomize ./tests/unit -t "$only" 2>&1 | grep -E "^\(fail\)|^ *[0-9]+ (pass|fail)|^error"
   exit "${PIPESTATUS[0]}") || fail "test unitari del frontend"
  step "Avvio della copia e health-check"
  # il codice della copia con l'ambiente Python della verifica (stesse dipendenze, uv.lock invariato)
  vpy="$work/verifica/backend/.venv/Scripts/python.exe"; [ -x "$vpy" ] || vpy="$work/verifica/backend/.venv/bin/python"
  run_py pulizia_controlli.py avvio --backend "$(native "$new/backend")" --python "$(native "$vpy")" \
    --dati "$(native "$work/dati")" || fail "avvio della copia"
fi

if [ "$mode" = prova ]; then
  echo; echo "Prova completata: ogni controllo è verde. Copia in $new (nessuna sostituzione)."
  exit 0
fi
step "Sostituisco la copia in uso ($dest)"
run_py pulizia_copia.py sostituisci --nuova "$(native "$new")" --destinazione "$dest" --attesa "${VP_ATTESA:-1800}"
