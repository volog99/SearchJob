#!/usr/bin/env bash
# Scorciatoia per il registro dei task (skill executing-plans) senza ripetere percorsi lunghi.
# Uso: scripts/sdd.sh start N  |  scripts/sdd.sh done N BASE -- <comando di test>  |  scripts/sdd.sh note "testo"
# Il piano attivo si legge da .superpowers/sdd/ACTIVE (una riga: percorso del piano).
set -euo pipefail
cd "$(dirname "$0")/.."
SKILLS=$(dirname "$(dirname "$(dirname "$(ls /root/.claude/plugins/synced/*/*/skills/executing-plans/scripts/task-start 2>/dev/null | head -1)")")")
PLAN=$(cat .superpowers/sdd/ACTIVE)
LEDGER=".superpowers/sdd/$(basename "$PLAN" .md)/progress.md"
case "$1" in
  start) "$SKILLS/executing-plans/scripts/task-start" "$PLAN" "$2" | tail -1 ;;
  done) n=$2 base=$3; shift 4; "$SKILLS/executing-plans/scripts/task-done" "$PLAN" "$n" "$base" -- "$@" 2>&1 | tail -1 ;;
  note) shift; printf '%s\n' "$@" >> "$LEDGER" ;;
  *) echo "uso: start N | done N BASE -- cmd | note testo"; exit 2 ;;
esac
