#!/usr/bin/env bash
# Ferma backend e frontend dell'ambiente di prova (porte 8010/5174) e il Chromium di screenshot.mjs.
# Uso: AUDIT_PASSWORD=... bash scripts/design/stop-design.sh
source "$(dirname "$0")/env-design.sh"
WT="$(basename "$REPO")"
# 1) processi con le porte 8010/5174 (qualsiasi stato), 2) uvicorn/vite/bun/chromium lanciati da questo repo
pids=$(netstat -ano | awk '$2 ~ /[:.](8010|5174)$/ && $NF != 0 {print $NF}' | sort -u)
PS="Get-CimInstance Win32_Process | Where-Object { \$c = \$_.CommandLine; \$c -and \$_.Name -match 'python|node|bun|chrome|headless' -and (\$c -like '*$WT*' -or \$c -like '*--port 5174*' -or \$c -like '*--port 8010*') } | ForEach-Object { \$_.ProcessId }"
pids="$pids $(powershell.exe -NoProfile -Command "$PS" | tr -d '\r')"
for pid in $(echo "$pids" | tr ' ' '\n' | sort -u); do
  [ -n "$pid" ] && taskkill //F //T //PID "$pid" >/dev/null 2>&1 && echo "fermato pid $pid"
done
sleep 1
# il plugin del router riscrive routeTree.gen.ts (solo fine riga): si riporta allo stato del repo
(cd "$REPO" && git checkout -q -- frontend/src/routeTree.gen.ts 2>/dev/null) || true
if netstat -ano | awk '$2 ~ /[:.](8010|5174)$/ && $4 ~ /LISTEN/' | grep -q .; then echo "ATTENZIONE: porta ancora occupata"; else echo "porte 8010 e 5174 libere"; fi
