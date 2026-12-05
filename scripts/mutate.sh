#!/usr/bin/env bash
# Prova di mutazione sicura: applica una sostituzione, esegue i test (che DEVONO fallire), ripristina
# sempre il file originale e controlla che sia identico.
# Uso: scripts/mutate.sh <file> <testo-originale> <testo-mutato> -- <comando di test...>
set -uo pipefail
file=$1 old=$2 new=$3; shift 4
backup=$(mktemp); cp "$file" "$backup"
trap 'cp "$backup" "$file"; cmp -s "$backup" "$file" || echo "ATTENZIONE: ripristino fallito di $file"; rm -f "$backup"' EXIT
# python3 su Linux; su Windows spesso c'è solo il lanciatore `py` (e `python3` è il segnaposto dello Store)
py=python3; python3 -c '' 2>/dev/null || py="py -3"
# prima il comando sul file originale: un comando sbagliato (es. solo il percorso del test) fallirebbe sempre e
# la mutazione sembrerebbe «rilevata» (errori-P4bis)
if ! "$@" > /dev/null 2>&1; then echo "mutazione: i test falliscono già sul file originale (comando giusto?)"; exit 3; fi
$py -I - "$file" "$old" "$new" <<'PY' || { echo "mutazione: testo originale non trovato"; exit 2; }
import sys, pathlib
p = pathlib.Path(sys.argv[1]); s = p.read_bytes().decode("utf-8")
assert s.count(sys.argv[2]) == 1, "il testo deve comparire una sola volta"
p.write_bytes(s.replace(sys.argv[2], sys.argv[3]).encode("utf-8"))
PY
if "$@" > /dev/null 2>&1; then echo "MUTAZIONE NON RILEVATA: i test passano ancora"; exit 1; fi
echo "mutazione rilevata (i test falliscono), file ripristinato"
