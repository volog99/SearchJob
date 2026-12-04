# Siti caricati con JavaScript, formati e download dei dati — design

**Stato:** bozza da approvare (04/12/2026). Ricerca di riuso: `docs/riuso/2026-12-04-ricerca-js-formati.md`.
Si appoggia a [Estrazione locale](2026-12-03-estrazione-locale-design.md) e a
[Fonti intelligenti](2026-11-09-fonti-intelligenti-design.md): metodi, ricette, portali vietati e regole di lettura non
cambiano. Misura di partenza: `docs/prove/2026-12-04-estrazione-locale.md`, `docs/fonti/2026-12-04-classificazione.md`.

## 1. Obiettivo
La prova E4 ha trovato pagine «quasi vuote senza JavaScript» e formati che SearchJob non legge (bandi in PDF, locandine,
widget degli ATS). SearchJob deve:
1. classificare bene i siti (adattatore dedicato prima di `layout`; pagina che serve JavaScript riconosciuta senza browser);
2. leggere le pagine JavaScript con il browser che c'è già, con le stesse regole delle letture statiche;
3. leggere annunci e bandi in ogni formato comune, e scaricare allegati, dati grezzi ed esportazione arricchita.

## 2. Scelte dell'utente (04/12/2026)
| Domanda | Scelta |
|---|---|
| «Download dei dati» | Tutti e tre: (a) allegati dell'annuncio (PDF/Word/Excel del bando) salvati nei Documenti del profilo; (b) dati grezzi della fonte (pagina resa, JSON intercettato) per diagnosi, nei dettagli tecnici; (c) esportazione Excel/CSV esistente con i campi nuovi |
| Siti JavaScript | **Sempre il browser** per i siti che ne hanno bisogno (la raccomandazione era «dal più leggero»: JSON incorporato, poi endpoint, poi browser). Il costo è scritto in §4 |
| Formati | Tutti: PDF (anche scansionati), Word/ODT, immagini e locandine, Excel (XLSX/ODS), widget e iframe degli ATS, RSS/Atom e sitemap generici, «carica altri» e scorrimento infinito |
| Prima tappa | Correzione della classificazione e nuova misura di E4 sulle pagine giuste |

## 3. Parte A — Classificazione corretta (senza browser)
- **Adattatore dedicato prima di `layout`:** `site_survey.survey_site` calcola già `dedicated_adapter` (Adecco, Manpower,
  Synergie → `agency`, da `jobs/data/agencies.yaml`) ma lascia l'esito `layout`. Con un adattatore l'esito diventa
  `adattatore` e un campo facoltativo `adattatore: <nome>` va in `catalog/user_sites.yaml` (`UserSite`, `_OPTIONAL`) e
  nel rapporto. `classify.Kind` non cambia: `classify_site` non conosce gli adattatori, il valore vive solo nell'elenco.
  «Attiva selezionati» crea la fonte con quell'adattatore (da verificare in tappa che `activate_selected` lo sappia fare).
- **Segnale «pagina vuota, serve JavaScript»:** calcolato sull'HTML statico già scaricato: testo ridotto da
  `htmlreduce.reduce_html` sotto una soglia, nessun link d'annuncio (`_JOB`), più un indizio di app JS (`__NEXT_DATA__`,
  `__NUXT__`, `window.__INITIAL_STATE__`, radice vuota tipo `<div id="root"></div>`). Va nel motivo e in un campo
  `serve_js: true`; l'esito resta `layout`.
- **Sito protetto:** pagine di verifica anti-bot (Incapsula, Cloudflare challenge, 403/429 ripetuti) riconosciute da un
  modulo piccolo `jobs/antibot.py` (usato anche dal browser, §4). Esito `solo_email`, motivo «sito protetto: avvisi email
  o a mano». Esempio: Openjobmetis, oggi `layout` nel rapporto, che la ricerca indica dietro Incapsula: da confermare
  con il segnale, e comunque **non si legge**.
- **Nuova misura di E4:** le stesse regole della prova (robots, 1 richiesta ogni 2 s) sulle pagine giuste (liste di
  offerte, non home né articoli), con il percorso nuovo; risultati in `docs/prove/`.

## 4. Parte B — Lettura col browser
- **Un'unica funzione:** `jobs/render.py` con `render_page(url, lim) -> Rendered(html, json_responses, status, reason)`.
  Unisce `recipe_page._browser_page` e `endpoint_probe.probe` (oggi mai chiamata): una sola sessione dà DOM finale e
  risposte JSON. Avvio con `core/browser.launch_chromium`, rete filtrata con `webpolicy.guard_requests`.
- **Regole che oggi mancano al browser** (la lettura statica le ha in `manual.fetch_response` / `webpolicy.safe_get`):
  robots.txt e ritmo per dominio sulle navigazioni principali; tetto di byte (`webpolicy.MAX_BYTES`, 10 MB) sulle
  risposte lette; blocco di immagini, font e media (`route.abort` per tipo di risorsa); timeout totale di pagina oltre
  al `goto(..., 30 s)`; `antibot` sulla pagina resa: se c'è una verifica ci si ferma e lo si dice, mai stealth né
  captcha; user agent onesto (`manual.USER_AGENT`).
- **Chi la usa:** i siti con `serve_js` o con ricetta `render = "browser"` passano **sempre** da `render_page`
  (scelta dell'utente). L'HTML va a `jsonld.extract_jobpostings`, alla ricetta o a `extract_ai.extract_postings`; il
  JSON incorporato (`__NEXT_DATA__` & co., nuovo `jobs/embedded_json.py`) e le risposte intercettate vanno a
  `endpoint_probe.select_endpoints` / `job_list` con i campi di `public_endpoint`. Costano zero in più: il browser li ha
  già. Gli annunci si uniscono con `jobs.dedup`.
- **`htmlreduce`:** oggi toglie `script` e `iframe` (`_DROP`); prima di ridurre si raccolgono `iframe[src]` e
  `script[src]` dei widget per la Parte C. La riduzione per l'AI resta com'è.
- **Costo, onesto:** Chromium headless ~200-400 MB per pagina anche con media bloccati, ~2-5 s per pagina (stima
  della ricerca, non misurata). Quindi: **un solo Chromium alla volta**, chiuso prima che parta NuExtract (la GPU da
  8 GB e la RAM non bastano per entrambi); pagine rese contate in un tetto per giro `rendered_pages_per_run`, come
  `local_pages_per_run` (`jobs.limits.search_round`), regolabile in Impostazioni → Fonti annunci → Limiti; oltre il
  tetto le pagine aspettano il giro dopo. Secondi e RAM veri si misurano nella prova (§9).

## 5. Parte C — Formati
- **Instradamento per tipo:** `manual.fetch_page` restituisce `.text[:500_000]`, quindi un PDF diventa testo
  illeggibile. Una funzione nuova (es. `manual.fetch_document`) guarda `content-type` ed estensione e passa i byte a
  `documents.readers.read(data, filename)` (interfaccia pubblica del modulo documenti), poi il testo a `extract_postings`.
- **PDF** testuali con `readers/pdf.py`; **scansionati** con l'OCR esistente (`documents/ocr.ocr_best`, Tesseract
  facoltativo) o con la visione locale (`documents/vision.py`, ruolo `lettore_foto`, `qwen3-vl:8b` in
  `catalog/models.yaml`, `local_only=True`): solo sul PC, mai al cloud. **Word/ODT/RTF** con `readers/office.py`.
- **Immagini e locandine:** quando il testo della pagina annuncio è scarso si prendono le `<img>` grandi (massimo 3) e
  si leggono come sopra.
- **Excel (XLSX/ODS):** non c'è un lettore (`xlsxwriter` scrive soltanto, `openpyxl` non è nelle dipendenze). Lettore
  nuovo `readers/sheets.py` con `zipfile` + XML della libreria standard, come `office._docx`/`_odt`: nessuna dipendenza.
- **Widget e iframe ATS:** `classify.detect_ats` guarda anche `iframe[src]` e `script[src]` (Personio, Recruitee,
  Teamtailor…) e si passa all'adattatore che c'è già in `jobs/sources/ats/`.
- **RSS/Atom e sitemap generici:** `<link rel="alternate" type="application/rss+xml">` letto con le regex di
  `gu_concorsi`; sitemap di annunci con JSON-LD come `agency_jsonld`. Spesso più leggeri del browser: si usano quando ci
  sono, anche per i siti `serve_js`.
- **«Carica altri» e scorrimento:** solo col browser, in `render_page`: clic o scorrimento fino a N volte (idea di
  `scan_full_page` di Crawl4AI, riscritta), contati nello stesso tetto di §4. `Recipe.Pagination` resta per i link `next`.

## 6. Parte D — Download dei dati
- **Allegati:** i link a PDF/DOC/DOCX/ODT/RTF/XLSX/ODS/immagini nella pagina annuncio si offrono nel dettaglio
  dell'annuncio («Salva nei documenti»), su richiesta dell'utente, non in automatico. Si salvano con il percorso dei
  documenti che esiste (`documents/ingest.ingest_upload`, cifrati, `Document.encrypted`), categoria `annuncio` e un campo
  nuovo `Document.job_id` (facoltativo, migrazione). Limite 10 MB a file (`webpolicy.MAX_BYTES`, sotto il `MAX_UPLOAD`
  di 25 MB), tipi ammessi per estensione **e** per firma dei byte; mai eseguibili, archivi (`.zip`, `.eml`), script o
  macro (`.docm`, `.xlsm`). Restano sul PC; al cloud va solo il testo estratto, dopo `privacy.pseudonymize()`.
- **Dati grezzi:** l'ultima pagina resa (HTML) e le risposte JSON di una fonte, salvate in `data/grezzi/<fonte>/`
  (mai nel repo), solo l'ultimo giro, cancellate dopo 7 giorni o con un pulsante. Prima del salvataggio
  `contacts.strip_people` toglie email, telefoni e nomi di terzi. Scaricabili dai «Dettagli tecnici» della fonte
  (`components/Common/Technical.tsx`), solo dal proprietario del profilo.
- **Esportazione:** `jobs/export.py` (`HEADERS`, protezione da formule) aggiunge «Letto con» (pagina, browser, dati
  JSON, documento; valore salvato in `Job.data`, nessuna migrazione) e «Allegati» (nomi dei file salvati).

## 7. Limiti legali ed etici
Valgono tutte le regole di Fonti intelligenti: robots.txt (`limits.respect_robots`), termini d'uso (un sito che vieta la
lettura automatica resta `solo_email` anche se il browser lo leggerebbe), `webpolicy.never_read` e
`limits.blocked_portals` prima di ogni navigazione, niente rete privata, 1 richiesta ogni 2 s per dominio, nessun login,
nessuna chiave privata. Mai stealth (`playwright-stealth`, `undetected-chromedriver`) né risolutori di captcha: davanti a
una verifica anti-bot ci si ferma e lo si dice. Openjobmetis (Incapsula) è l'esempio di sito da non leggere.

## 8. Dipendenze
Nessuna nuova: Playwright c'è già (`backend/pyproject.toml`), così pypdf, pdfplumber, pypdfium2, pytesseract; XLSX/ODS
con la libreria standard. Se il lettore di fogli con `zipfile` risultasse inaffidabile, `openpyxl` è un'**eccezione da
chiedere** (non prevista).

## 9. Prove
- **Tappa 1:** nuova misura delle pagine giuste (§3), con annunci per pagina e quanti siti risultano `serve_js`.
- **Accettazione:** almeno 10 siti `serve_js` letti con `render_page`, misura ripetuta 3 volte: annunci trovati, secondi
  per pagina, RAM massima del processo Chromium, quanti dati sono arrivati da JSON e quanti dal DOM; più 5 bandi in PDF
  (2 scansionati) e 2 locandine. Se il browser supera 15 s o 600 MB per pagina, lo si dice all'utente prima di
  attivarlo per tutti i siti `serve_js`.

## 10. Test
- `render_page` con pagina finta servita in locale (come `tests/jobs/test_browser_guard.py`): robots, ritmo, tetto di
  byte, media bloccati, anti-bot che ferma, JSON intercettato, «carica altri»; un solo browser e chiuso alla fine.
- Fixture HTML per `serve_js`, `antibot`, JSON incorporato, iframe/script ATS, RSS e sitemap; nessuna rete vera (`respx`).
- File finti per ogni formato (PDF testuale e scansionato, DOCX, ODT, XLSX, ODS, immagine), eseguibile e `.xlsm` rifiutati.
- Dati grezzi: dati di terzi tolti, scadenza, accesso negato a un altro profilo. Esportazione con i campi nuovi vuoti.
- Profilo e preferenze vuoti: niente errori. Tetto per giro: pagine oltre il tetto rimandate.

## 11. Fuori ambito
Siti con accesso o registrazione; aggiramento di protezioni; più browser in parallelo; scaricamento automatico degli
allegati senza richiesta; endpoint POST (Algolia, GraphQL) letti con httpx senza browser; trafilatura o lettori nuovi
come dipendenze; lavoro sullo smartphone.

## 12. Tappe proposte (una PR ciascuna, dettaglio nel piano)
1. **J1** Classificazione: `adattatore` prima di `layout`, `serve_js`, `jobs/antibot.py`, nuova misura di E4.
2. **J2** `jobs/render.py` con le regole del browser, `embedded_json.py`, tetto `rendered_pages_per_run` (backend).
3. **J3** Formati: `fetch_document` per tipo, `readers/sheets.py`, immagini e locandine con OCR/visione locale.
4. **J4** Iframe/widget ATS, RSS/Atom e sitemap generici, «carica altri» e scorrimento (usa J2).
5. **J5** Allegati nei Documenti: `Document.job_id`, tipi ammessi, pulsante nel dettaglio dell'annuncio (usa J3).
6. **J6** Dati grezzi nei dettagli tecnici, esportazione arricchita, impostazione del tetto in interfaccia (usa J2).
7. **J7** Prova di accettazione (§9), documenti, roadmap, architettura, retrospettiva.
J1 e J3 toccano file disgiunti (classificazione contro documenti e `manual`): in parallelo. J2 dopo J1 (usa `antibot`).
Dopo J2: J4 e J6 in parallelo se il piano conferma file disgiunti; J5 (documenti) può andare con J4 una volta unita J3.
