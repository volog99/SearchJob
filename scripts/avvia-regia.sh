#!/usr/bin/env bash
# Avvia una sessione di regia in background: brief + riga vuota + docs/ottimizzazione/regia.md (regole comuni).
# Uso: scripts/avvia-regia.sh [--dry-run] <nome> <brief.md>   (-h per l'aiuto)
# Stampa solo l'id della sessione; con --dry-run stampa il testo e non lancia nulla.
set -uo pipefail
uso="Uso: scripts/avvia-regia.sh [--dry-run] <nome> <brief.md>  (sessione di regia in background, stampa l'id)"
dry=0
[ "${1:-}" = "--dry-run" ] && { dry=1; shift; }
case "${1:-}" in
  -h|--help) echo "$uso"; exit 0 ;;
esac
[ $# -eq 2 ] || { echo "$uso"; exit 2; }
nome="$1"; brief="$2"
regole="$(cd "$(dirname "$0")/.." && pwd)/docs/ottimizzazione/regia.md"
[ -f "$brief" ] || { echo "avvia-regia: il brief $brief non esiste" >&2; exit 1; }
[ -f "$regole" ] || { echo "avvia-regia: manca $regole" >&2; exit 1; }
righe=$(wc -l < "$brief" | tr -d ' ')
[ "$righe" -le 25 ] || echo "avvia-regia: il brief ha $righe righe (consigliate al massimo 25), avvio comunque" >&2
testo="$(cat "$brief")"$'\n\n'"$(cat "$regole")"
[ "$dry" -eq 1 ] && { printf '%s\n' "$testo"; exit 0; }
out=$(claude --bg -n "$nome" --permission-mode auto "$testo" 2>&1)
rc=$?
[ "$rc" -eq 0 ] || { echo "avvia-regia: avvio fallito: $out" >&2; exit "$rc"; }
# l'id corto di `claude --bg` è di 8 cifre esadecimali (come in `claude agents --json`)
id=$(printf '%s\n' "$out" | tr -c '0-9a-f' '\n' | grep -xE '[0-9a-f]{8}' | tail -n 1)
[ -n "$id" ] || { echo "avvia-regia: id della sessione non trovato in: $out" >&2; exit 1; }
echo "$id"
