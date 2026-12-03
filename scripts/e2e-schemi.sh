#!/usr/bin/env bash
# Schemi E2E che falliscono a caso su un PC lento (runner Windows): li trova prima che arrivino in CI.
# Gira in quick.sh e check.sh (anche in CI). Uso: scripts/e2e-schemi.sh [file…]   (senza argomenti: tutti gli E2E)
# 1. dopo goto/reload (o una finestra nuova, waitForEvent("page")) la prima attesa è un expect (5 s): l'interfaccia
#    in sviluppo può comparire dopo più di 5 s.
#    Il primo controllo aspetta il caricamento con locator.waitFor() o page.waitForURL() (errore 320).
# 2. setTimeout o waitForTimeout nei test: finestre a tempo che scadono prima o dopo a seconda del PC.
#    Si tiene in sospeso l'API con holdApi (tests/utils/held.ts) (errore 319).
# 3. timeout più corto dei 5 s di default: su un PC lento scade prima che la pagina risponda (errore 319).
# Eccezione motivata: un commento «e2e-schemi: ok, <motivo>» sulla riga.
set -euo pipefail
cd "$(dirname "$0")/../frontend"
if [ $# -eq 0 ]; then set -- tests/*.ts tests/utils/*.ts; fi
awk '
  FNR == 1 { g = 0 }
  /^[[:space:]]*\/\// || /e2e-schemi: ok/ { next }
  /page\.(goto|reload)\(|waitForEvent\("page"\)/ { g = 1; gl = FNR }
  g && /await / && !/page\.(goto|reload)\(/ {
    if ($0 ~ /await expect\(/ && $0 !~ /expect\.poll/) {
      print FILENAME ":" FNR ": expect subito dopo goto/reload (riga " gl "): prima locator.waitFor() o page.waitForURL() (errore 320)"; n++
    }
    g = 0
  }
  /setTimeout\(|waitForTimeout\(/ && FILENAME !~ /held\.ts$/ {
    print FILENAME ":" FNR ": attesa a tempo nel test: usa holdApi (tests/utils/held.ts) o un locator che aspetta (errore 319)"; n++
  }
  match($0, /timeout: *[0-9_]+/) {
    v = substr($0, RSTART, RLENGTH); gsub(/[^0-9]/, "", v)
    if (v + 0 < 5000) { print FILENAME ":" FNR ": timeout di " v " ms, più corto del default: scade su un PC lento (errore 319)"; n++ }
  }
  END { if (n) { print n " schemi E2E fragili"; exit 1 } }
' "$@"
