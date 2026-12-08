# Riuso: confronto visivo automatico (app contro prototipo, PR contro main) — 06/12/2026

Contesto: ridisegno R1–R10, prototipo statico `docs/design/prototipo/index.html`, 1366×768 tema scuro; oggi il confronto lo fanno
a occhio i critici. Playwright 1.64.1 è già in `frontend/package.json`.

## Già nel progetto (verificato, non si cerca di nuovo)
- `docs/riuso/2026-11-12-ricerca-funzioni-connettori.md` riga 135: `toHaveScreenshot` già indicato come «Playwright già presente»; mai usato (nessuna occorrenza nei test).
- `scripts/design/screenshot.mjs`, `scatti.mjs`, `inspect.mjs`, `misure.mjs`: scatti di ogni route a 1366/390 con l'ambiente di prova (`env-design.sh`) e misure di overflow/testi tagliati. Fanno già la metà «scatto»; manca il confronto.
- `docs/design/prototipo/fonts/` ha Inter e Geist Mono in woff2 locali (OFL): i caratteri non dipendono dal sistema, e questo è il fattore che più ridurrebbe le differenze Linux/Windows.
- Il comparatore di Playwright è nel pacchetto (`utilsBundle`/`coreBundle`, opzioni `threshold`, `maxDiffPixels`, `maxDiffPixelRatio`, `animations`, `mask`, `stylePath`, comparatore `"ssim-cie94"` oltre a `"pixelmatch"`, verificato in `playwright/types/test.d.ts` e nel bundle). Non è però importabile come libreria: si usa solo da `expect`.

## Tabella

Stato letto con `gh api repos/<r>` il 06/12/2026; licenza dal campo SPDX del repo.

| Pezzo | Fonte | Licenza | Uso | Cosa fa risparmiare | Adattamento | Rischi |
|---|---|---|---|---|---|---|
| `toHaveScreenshot` / `toMatchSnapshot` di Playwright (pixelmatch interno, `ssim-cie94` opzionale) | già in `@playwright/test` 1.64.1; https://playwright.dev/docs/test-snapshots | Apache-2.0 (Playwright) | già installato, nessuna dipendenza | (b) PR contro main: sì, è lo strumento nativo. Elimina l'occhio sulle regressioni accidentali | Una spec `tests/visual/*.spec.ts` con `viewport 1366×768`, `colorScheme: 'dark'`, `animations: 'disabled'`, `caret: 'hide'`, `mask` per date/numeri variabili, `maxDiffPixelRatio` ~0.002; baseline generate dalla CI Linux. Con `toMatchSnapshot(buffer)` si può confrontare anche uno scatto del prototipo | Le baseline per sistema (suffisso `-linux`/`-win32`): conviene far girare i test visivi solo su Linux (1 dei 2 sistemi della CI). Baseline PNG nel repo pesano e generano conflitti tra PR in parallelo (vedi alternativa «due giri») |
| Confronto «due giri» PR contro main, senza baseline nel repo | idea da Lost Pixel/Argos/reg-suit (baseline = build di `main`), riscritta da noi | n/d (idea) | copia/idea nostra | (b) niente PNG committati, niente conflitti; la baseline è sempre `main` | Job CI Linux: build di `main` → `--update-snapshots` in cartella temporanea; build della PR → confronto; i PNG di differenza finiscono negli artefatti della CI (già usati per le schermate dei test falliti) | Raddoppia il tempo di quel job (~minuti, repo pubblico: gratis); `main` e PR devono girare sullo stesso runner/immagine |
| pixelmatch 8.0.0 | https://github.com/mapbox/pixelmatch (`index.js`, ~150 righe, senza dipendenze) | ISC (permissiva, file LICENSE presente) | copia con `# Adattato da pixelmatch/index.js` | (a) app contro prototipo: dà un numero (pixel diversi, % per pagina) e un PNG di differenza, che i critici possono guardare invece di fare 2 scatti | Script `scripts/design/confronta-prototipo.mjs`: scatta `index.html#<pagina>` e la pagina reale con le stesse impostazioni, decodifica i PNG con un canvas del browser (`page.evaluate`, così non serve `pngjs`), applica pixelmatch, stampa una riga per pagina e scrive la differenza | Il prototipo e l'app non saranno mai identici al pixel (dati, strati, scorrimenti): il numero è un indicatore di scostamento relativo, con soglia per pagina, non un pass/fail. Servono viewport e dati finti identici |
| odiff | https://github.com/dmtrKovalenko/odiff | MIT; attivo (push 02/12/2026) | programma esterno (binario nativo) o libreria npm | Più veloce di pixelmatch su immagini grandi | Non serve: 1366×768 con pixelmatch richiede millisecondi | Binario per piattaforma (OCaml/Zig, install script): una dipendenza nuova per niente. Scartato |
| reg-suit | https://github.com/reg-viz/reg-suit | MIT; attivo (v0.14.6, push 02/12/2026) | dipendenza nuova | Report HTML con baseline per commit | — | Pensato per salvare le baseline su S3/GCS/GitHub tramite plugin: servizio esterno o artefatti da gestire; troppo per questo uso. Scartato |
| Lost Pixel | https://github.com/lost-pixel/lost-pixel | MIT; repo **archiviato** (ultimo push 22/04/2026) | dipendenza nuova | Baseline PR contro main, anche in locale | — | Archiviato: nessuna manutenzione. Scartato |
| BackstopJS | https://github.com/garris/BackstopJS | MIT; attivo (push 10/10/2026) | dipendenza nuova | Confronto con riferimenti, report HTML, Puppeteer/Playwright | — | Porta il proprio runner e un proprio Chromium: doppione di Playwright, 2 motori di scatto da far coincidere nella CI. Scartato |
| jest-image-snapshot | https://github.com/americanexpress/jest-image-snapshot | Apache-2.0; attivo (01/12/2026) | dipendenza nuova | Matcher di Jest con pixelmatch | — | Per Jest; `expect` di Playwright fa già lo stesso. Scartato |
| looks-same | https://github.com/gemini-testing/looks-same | MIT; push 18/08/2025 | dipendenza nuova | Confronto con tolleranza «percettiva» (CIEDE2000) e ignora antialiasing | Idea utile: ignora l'antialiasing | Poco aggiornato; lo stesso effetto si ha con `threshold` o `ssim-cie94` di Playwright |
| Argos CI | https://github.com/argos-ci/argos | MIT; attivo (05/12/2026) | dipendenza nuova | Revisione visiva delle PR con integrazione Playwright | — | Servizio da ospitare o cloud; contro la regola «locale e senza servizi». Scartato |
| Visual Regression Tracker | https://github.com/Visual-Regression-Tracker/Visual-Regression-Tracker | Apache-2.0; push 13/11/2026 | dipendenza nuova | Server con baseline | — | Server + database da tenere acceso. Scartato |
| dssim | https://github.com/kornelski/dssim | AGPL-3.0 | (a) programma esterno a processo separato, se mai | Misura percettiva (SSIM multiscala), più vicina all'occhio di pixelmatch | Non serve se si usa `ssim-cie94` di Playwright | Binario Rust da installare in locale e CI; vantaggio piccolo. Non consigliato; l'(a) sarebbe lecito |

## Resistenza a Linux contro Windows
- Font: sono locali (woff2), quindi il rischio maggiore (font di sistema diversi) non c'è. Va aspettato `document.fonts.ready` prima di ogni scatto.
- Antialiasing e sottopixel: diverso tra Chromium Linux e Windows. Con Playwright le baseline sono per sistema e non si mescolano. Regola proposta: i confronti sono validi solo contro uno scatto dello stesso sistema (Linux in CI); in locale su Windows si usano solo per l'indicatore app contro prototipo (che nasce già con le stesse impostazioni sul medesimo PC).
- Soglie: `threshold` 0.2 (predefinita), `maxDiffPixelRatio` 0.002–0.01 per pagina; `ssim-cie94` se pixelmatch dà falsi positivi sui testi.
- Il prototipo e l'app vanno scattati con la stessa `deviceScaleFactor: 1`, stesso `viewport` 1366×768, `prefers-color-scheme: dark`, `reducedMotion`, e con dati finti identici.

## Risparmio di token per i critici (stima, non misurata)
- (b) Regressioni: oggi ogni critico guarda gli scatti; con il confronto «due giri» legge solo l'elenco delle pagine fuori soglia e le sole immagini di differenza di quelle pagine. Risparmio probabile: la maggior parte degli scatti non letti per PR che toccano una pagina sola. Il guadagno è nelle PR di logica/backend che non devono cambiare l'aspetto: il test verde le esonera da ogni controllo visivo.
- (a) Prototipo: il numero per pagina dice dove guardare; il critico apre l'immagine di differenza solo per le 2–3 pagine peggiori invece di confrontare a occhio tutte le coppie. Non sostituisce il giudizio su gerarchia, spaziature e coerenza: dà una graduatoria, non un verdetto.

## Verdetto: vale la pena?
Sì, in piccolo e senza dipendenze nuove. Basta `toHaveScreenshot` di Playwright per (b), e un pezzo copiato (pixelmatch ISC, circa 150 righe) per (a); nessun GPL/AGPL serve. Gli strumenti completi (reg-suit, Argos, BackstopJS, Lost Pixel archiviato) aggiungono servizi o doppioni e si scartano.

Proposta in 3 righe:
1. (b) Una spec `frontend/tests/visual/` con `toHaveScreenshot` a 1366×768 scuro per le pagine R-ridisegnate, eseguita solo sul giro Linux, con baseline costruite dalla build di `main` nello stesso job («due giri», niente PNG nel repo); differenze negli artefatti.
2. (a) `scripts/design/confronta-prototipo.mjs`: scatta prototipo e app con le stesse impostazioni, pixelmatch copiato (ISC), una riga con % di differenza per pagina e un PNG di differenza; soglia per pagina, solo indicatore.
3. Prima di costruire: provare 1 pagina (es. Annunci) per misurare il rumore Linux/Windows e il costo in minuti della CI; se il rumore supera la soglia utile, passare a `ssim-cie94` e, solo allora, fermarsi al punto (a) in locale.

## Applicato in R10 (07/12/2026)
Copiato `pixelmatch` v8.0.0 (ISC, `third_party/pixelmatch/SOURCE.md`) in `scripts/design/pixelmatch.mjs`; lo usa
`scripts/design/confronta.mjs` (indicatore app contro prototipo). Il confronto «due giri» in CI non è stato fatto.
