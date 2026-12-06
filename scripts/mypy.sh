#!/usr/bin/env bash
# mypy a cricchetto: gli errori non possono crescere rispetto a backend/mypy-base.txt (273 il 02/12/2026, quasi
# tutti di stile; il codice adattato `documents/mrz` è escluso in pyproject). Stesso numero su Windows e Linux:
# il codice per una sola piattaforma usa `sys.platform`, che mypy capisce. Un errore nuovo ferma il controllo; se il numero
# scende, `scripts/mypy.sh --aggiorna` abbassa la base. Il codice nuovo deve essere pulito.
set -uo pipefail
cd "$(dirname "$0")/../backend"
unset UV_NATIVE_TLS
export UV_SYSTEM_CERTS=1
base_file=mypy-base.txt
base=$(cat "$base_file" 2>/dev/null || echo 0)
out=$(uv run mypy searchjob 2>&1 | sed 's#\\#/#g')  # su Windows mypy stampa i percorsi con la barra rovesciata
now=$(echo "$out" | grep -oE "Found [0-9]+ errors" | grep -oE "[0-9]+" || echo 0)
if [ "${1:-}" = "--aggiorna" ]; then echo "$now" > "$base_file"; echo "mypy: base aggiornata a $now"; exit 0; fi
if [ "$now" -gt "$base" ]; then
  echo "mypy: $now errori, la base è $base. Nuovi (file toccati di recente):"
  echo "$out" | grep -E "^searchjob/.*error" | grep -F -f <(git diff --name-only origin/main...HEAD -- searchjob | sed 's#^backend/##') | head -15; echo "$out" | grep -E "^searchjob/.*error" | sed "s#^#SONDA #"
  exit 1
fi
echo "mypy: $now errori (base $base)$([ "$now" -lt "$base" ] && echo ' — migliorato: scripts/mypy.sh --aggiorna')"
