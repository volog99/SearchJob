#!/usr/bin/env bash
# Prova di mutazione sicura: applica una sostituzione, esegue i test (che DEVONO fallire), ripristina
# sempre il file originale e controlla che sia identico.
# Uso: scripts/mutate.sh <file> <testo-originale> <testo-mutato> -- <comando di test...>
set -uo pipefail
file=$1 old=$2 new=$3; shift 4
backup=$(mktemp); cp "$file" "$backup"
trap 'cp "$backup" "$file"; cmp -s "$backup" "$file" || echo "ATTENZIONE: ripristino fallito di $file"; rm -f "$backup"' EXIT
python3 - "$file" "$old" "$new" <<'PY' || { echo "mutazione: testo originale non trovato"; exit 2; }
import sys, pathlib
p = pathlib.Path(sys.argv[1]); s = p.read_text()
assert s.count(sys.argv[2]) == 1, "il testo deve comparire una sola volta"
p.write_text(s.replace(sys.argv[2], sys.argv[3]))
PY
if "$@" > /dev/null 2>&1; then echo "MUTAZIONE NON RILEVATA: i test passano ancora"; exit 1; fi
echo "mutazione rilevata (i test falliscono), file ripristinato"
