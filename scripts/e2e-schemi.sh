#!/usr/bin/env bash
# Schemi E2E che falliscono a caso su un PC lento (runner Windows): li trova prima che arrivino in CI.
# Gira in quick.sh e check.sh (anche in CI). Uso: scripts/e2e-schemi.sh [file…]   (senza argomenti: tutti gli E2E)
# 1. dopo goto/reload (o una finestra nuova, waitForEvent("page")) la prima attesa è un expect (5 s): l'interfaccia
#    in sviluppo può comparire dopo più di 5 s.
#    Il primo controllo aspetta il caricamento con locator.waitFor() o page.waitForURL() (errore 320).
#    Vale anche per una lettura che non aspetta (evaluate, boundingBox, getAttribute, textContent, innerText,
#    count, isVisible…), pure dentro una funzione d'appoggio del file: prima un locator.waitFor() (errore 324).
# 2. setTimeout o waitForTimeout nei test: finestre a tempo che scadono prima o dopo a seconda del PC.
#    Si tiene in sospeso l'API con holdApi (tests/utils/held.ts) (errore 319).
# 3. timeout più corto dei 5 s di default: su un PC lento scade prima che la pagina risponda (errore 319).
# 4. clic su un'opzione di un menù a comparsa (getByRole("option")) dopo goto/reload senza un locator.waitFor() in
#    mezzo, nello stesso test: se la pagina sopra il menù carica ancora, il menù si sposta fuori dallo schermo e il
#    clic aspetta fino al timeout («element is outside of the viewport», errore 521). Si aspetta prima l'ultimo pezzo
#    che carica sopra il menù (o settled(), tests/utils/settled.ts); un menù dentro un dialogo non si sposta
#    (eccezione motivata).
# 5. networkidle: con una richiesta lenta la rete non si ferma mai (errore 632).
# 6. uncheck(): su un interruttore che il server conferma lo stato non cambia subito (errore 50): click() ed expect.
# 7. isVisible() in un if o salvato in una variabile: non aspetta, salta il clic (errore 199).
# 8. mouse.down() senza un locator.hover() prima nello stesso test: il clic cade nel vuoto (errore 306).
# 9. testo della barra di stato cercato su tutta la pagina: due elementi (errore 315).
# 10. getByText di un testo breve senza { exact: true }: lo trova anche dentro altri testi (errore 135).
# Eccezione motivata: un commento «e2e-schemi: ok, <motivo>» sulla riga.
set -euo pipefail
cd "$(dirname "$0")/../frontend"
if [ $# -eq 0 ]; then set -- tests/*.ts tests/utils/*.ts; fi
awk '
  function flush(   h) {
    if (st && !sok) {
      if (stmt ~ READ) {
        print fname ":" sl ": lettura subito dopo goto/reload (riga " gl "): prima locator.waitFor() o un expect positivo su un elemento (errore 324)"; n++
      } else {
        for (h in helper) if (!(h in safe) && stmt ~ ("(^|[^A-Za-z0-9_.])" h "\\(")) {
          print fname ":" sl ": " h "() legge la pagina subito dopo goto/reload (riga " gl "): prima locator.waitFor() (errore 324)"; n++; break
        }
      }
    }
    st = 0
  }
  BEGIN { READ = "\\.(evaluate|evaluateAll|evaluateHandle|boundingBox|getAttribute|textContent|innerText|innerHTML|inputValue|allTextContents|allInnerTexts|count|isVisible|isHidden|isChecked|isDisabled|isEnabled)\\(" }
  FNR == 1 { flush(); g = 0; og = 0; for (h in helper) delete helper[h]; for (h in safe) delete safe[h]; hn = ""; fname = FILENAME }
  {
    match($0, /^[ ]*/); ind = RLENGTH
    if (st && !($0 ~ /^[ ]*$/) && (ind > si || $0 ~ /^[ ]*[)\]}]/)) { stmt = stmt " " $0; if ($0 ~ /e2e-schemi: ok/) sok = 1 }
    else if (st) flush()
    if (hn != "") {
      if (!($0 ~ /^[ ]*$/) && ind <= hi && $0 !~ /^[ ]*[)\]}]/) hn = ""
      else if ($0 ~ /\.waitFor\(/) safe[hn] = 1
      else if ($0 ~ READ) helper[hn] = 1
    }
    if (match($0, /const [A-Za-z0-9_]+ = (async )?\(/)) {
      hn = substr($0, RSTART + 6); sub(/ .*/, "", hn); hi = ind
      if ($0 ~ READ) helper[hn] = 1
    }
  }
  /^[[:space:]]*\/\// || /e2e-schemi: ok/ { next }
  /^(test|async function|function|const [A-Za-z0-9_]+ = )/ { og = 0; hov = 0 }
  /^[ ]*test(\.[a-z]+)?\(/ { hov = 0 }
  function found(msg) { print FILENAME ":" FNR ": " msg; n++ }
  /networkidle/ { found("networkidle: aspetta la cosa che distingue i casi (errore 632)") }
  /\.uncheck\(/ { found("uncheck(): usa click() e poi expect(...).not.toBeChecked() (errore 50)") }
  /=[ ]*\(?await .*\.isVisible\(/ || /if \(.*\.isVisible\(\)/ { found("isVisible() non aspetta: usa un expect o un locator.waitFor() (errore 199)") }
  /\.hover\(/ { hov = 1 }
  /mouse\.down\(/ && !hov { found("mouse.down() senza locator.hover() prima (errore 306)") }
  /page\.getByText\([^)]*(Salvato alle|\/\^?Salvato|Pronto|Collegato)/{ found("testo che compare anche nella barra di stato: cercalo nel suo contenitore (errore 315)") }
  /getByText\("[^" ]{1,10}"\)/ { found("testo breve senza { exact: true } (errore 135)") }
  /page\.(goto|reload)\(/ { og = FNR }
  /\.waitFor\(|(^|[^A-Za-z0-9_.])settled\(/ { og = 0 }
  og && /getByRole\("option"/ && /\.(click|dblclick|check)\(/ {
    print FILENAME ":" FNR ": clic su un menù a comparsa dopo goto/reload (riga " og ") senza locator.waitFor(): la pagina può ancora spostarlo fuori dallo schermo (errore 521)"; n++
  }
  /page\.(goto|reload)\(|waitForEvent\("page"\)/ { g = 1; gl = FNR }
  g && /await / && !/page\.(goto|reload)\(/ {
    if ($0 ~ /await expect\(/ && $0 !~ /expect\.poll/) {
      print FILENAME ":" FNR ": expect subito dopo goto/reload (riga " gl "): prima locator.waitFor() o page.waitForURL() (errore 320)"; n++
    } else { st = 1; sok = 0; si = ind; sl = FNR; stmt = $0 }
    g = 0
  }
  /setTimeout\(|waitForTimeout\(/ && FILENAME !~ /held\.ts$/ {
    print FILENAME ":" FNR ": attesa a tempo nel test: usa holdApi (tests/utils/held.ts) o un locator che aspetta (errore 319)"; n++
  }
  match($0, /timeout: *[0-9_]+/) {
    v = substr($0, RSTART, RLENGTH); gsub(/[^0-9]/, "", v)
    if (v + 0 < 5000) { print FILENAME ":" FNR ": timeout di " v " ms, più corto del default: scade su un PC lento (errore 319)"; n++ }
  }
  END { flush(); if (n) { print n " schemi E2E fragili"; exit 1 } }
' "$@"
