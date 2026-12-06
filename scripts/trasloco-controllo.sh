#!/usr/bin/env bash
# Elenca i percorsi assoluti del PC rimasti nei file tracciati (hook, .claude/, script, AGENTS.md, ...): dopo lo
# spostamento in SearchJob-sviluppo vanno aggiornati o resi relativi. Checklist: docs/ottimizzazione/trasloco-sviluppo.md.
# Uso: scripts/trasloco-controllo.sh            file di codice, hook, script e regole (esclude docs/ e third_party/)
#      scripts/trasloco-controllo.sh --tutto    anche docs/ (piani e spec citano percorsi: di solito storia, da leggere)
#      scripts/trasloco-controllo.sh --nuovo <cartella>   segnala solo i percorsi che NON puntano alla cartella nuova
# Esce con 1 se trova qualcosa, 0 se è pulito. Non modifica nulla.
set -uo pipefail
cd "$(dirname "$0")/.."
tutto=0 nuovo=""
while [ $# -gt 0 ]; do
  case "$1" in
    --tutto) tutto=1 ;;
    --nuovo) shift; nuovo=${1:-} ;;
    *) echo "Argomento sconosciuto: $1"; exit 2 ;;
  esac
  shift
done
# Un percorso assoluto di questo PC: la cartella del progetto o il nome utente, in ogni forma (C:\, /c/, /mnt/c/).
# Nei soli file di regole e di avvio (.claude, scripts, AGENTS.md, CLAUDE.md) anche qualunque C:\Users\...: lì un
# percorso assoluto è sempre un problema; nei test sono invece percorsi finti di prova.
pat='Users[\\/]+volob|Desktop[\\/]+SearchJob|[\\/]volob[\\/]'
pat_regole='[A-Za-z]:[\\/]+Users[\\/]|/(mnt/)?[a-z]/Users/'
excl=(':!third_party' ':!scripts/trasloco-controllo.sh' ':!docs/ottimizzazione/trasloco-sviluppo.md'
      ':!backend/tests/scripts/test_trasloco.py' ':!*.lock' ':!*.lockb' ':!*.png' ':!*.svg' ':!*.woff2' ':!data-static/comuni.json')
if [ "$tutto" -eq 0 ]; then excl+=(':!docs'); fi
out=$(git grep -nIE "$pat" -- . "${excl[@]}" 2>/dev/null || true)
generico=$(git grep -nIE "$pat_regole" -- .claude scripts AGENTS.md CLAUDE.md "${excl[@]}" 2>/dev/null || true)
out=$(printf '%s\n%s\n' "$out" "$generico" | grep . | sort -u || true)
if [ -n "$nuovo" ]; then
  # con --nuovo i percorsi già nella cartella nuova (es. SearchJob-sviluppo) non sono un problema
  out=$(printf '%s\n' "$out" | grep -vE "$(printf '%s' "$nuovo" | sed 's/[][\.*^$/]/\\&/g')" || true)
fi
if [ -z "$out" ]; then echo "Nessun percorso assoluto rimasto."; exit 0; fi
printf '%s\n' "$out" | cut -c1-200
echo
echo "$(printf '%s\n' "$out" | grep -c .) righe con percorsi assoluti del PC (file: $(printf '%s\n' "$out" | cut -d: -f1 | sort -u | grep -c .))."
echo "Da sistemare: hook e impostazioni in .claude/, script in scripts/, regole in AGENTS.md. Vedi la checklist."
exit 1
