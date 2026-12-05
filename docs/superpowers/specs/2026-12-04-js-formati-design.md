# Siti caricati con JavaScript, formati e download dei dati — design

**Stato:** approvato dall'utente (04/12/2026). Ricerca di riuso: `docs/riuso/2026-12-04-ricerca-js-formati.md` (progetto)
e `docs/riuso/2026-12-04-riuso-online-js.md` (online, con licenze); sintesi per tappa in §12.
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

## 2b. Parte 0 — Falla del browser da chiudere prima (J0)
`webpolicy.guard_requests` filtra la rete con `page.route("**/*")`, ma Playwright 1.64.1 avverte che `route()` non
intercetta le richieste dei Service Worker e consiglia `service_workers="block"` (`sync_api/_generated.py:3189`): una
pagina può registrare un Service Worker e raggiungere la rete di casa aggirando il filtro. Oggi tutti e quattro i punti
che aprono Chromium usano `browser.new_page()` senza opzioni: `jobs/sources/recipe_page.py:42`,
`jobs/endpoint_probe.py:118`, `applications/forms/run.py:174`, `cv/render.py:111` (`core/browser.launch_chromium`
avvia soltanto). Correzione: una funzione `core/browser.new_page(browser)` che apre la pagina con
`service_workers="block"` e `accept_downloads=False` (nessun file scaricato dal browser: gli allegati passano da §6),
usata in tutti e quattro. Test che fallisce senza: browser finto che registra le opzioni di ogni chiamata, più un
controllo che nessun file del backend chiami `new_page()` direttamente. Nota: con `route` attivo la cache HTTP del
browser è spenta (`_generated.py:3234`), un costo in più da misurare nella prova.

## 3. Parte A — Classificazione corretta (senza browser)
- **Adattatore dedicato prima di `layout`:** `site_survey.survey_site` calcola già `dedicated_adapter` (Adecco, Manpower,
  Synergie → `agency`, da `jobs/data/agencies.yaml`) ma lascia l'esito `layout`. Con un adattatore l'esito diventa
  `adattatore` e un campo facoltativo `adattatore: <nome>` va in `catalog/user_sites.yaml` (`UserSite`, `_OPTIONAL`) e
  nel rapporto. `classify.Kind` non cambia: `classify_site` non conosce gli adattatori, il valore vive solo nell'elenco.
  «Attiva selezionati» crea la fonte con quell'adattatore (da verificare in tappa che `activate_selected` lo sappia fare).
- **Due segnali separati** (Crawl4AI li mescola; qui no): «serve JavaScript» dice come leggere, «protetto» dice di
  non leggere.
- **«Pagina vuota, serve JavaScript» (`serve_js`):** solo segnali strutturali sull'HTML statico già scaricato: testo
  ridotto da `htmlreduce.reduce_html` sotto una soglia **e** nessun link d'annuncio (`_JOB`) **e** almeno un indizio tra
  radice vuota (`<div id="root|app|__next|__nuxt|___gatsby"></div>`, `<app-root>`), `<noscript>` con «enable
  JavaScript», byte di `<script>` oltre metà della pagina, marcatori di framework (`__NEXT_DATA__`, `__NUXT__`,
  `/_nuxt/`, `ng-version`, `__remixContext`, `astro-island`, `__APOLLO_STATE__`…). Le ~12 regex sono nostre, riscritte
  dai fatti tecnici (l'elenco di webappanalyzer è GPL: solo idea, §12). Va nel motivo e in un campo `serve_js: true`;
  l'esito resta `layout`.
- **Sito protetto (`jobs/antibot.py`, usato anche dal browser, §4):** firme di livello 1 (sempre) e 2 (solo su pagine
  sotto 10 KB) copiate da Crawl4AI `antibot_detector.py` (Apache-2.0: Akamai, Cloudflare `__cf_chl_f_tk=`,
  PerimeterX, DataDome, `_Incapsula_Resource`, Sucuri, Kasada; «Just a moment», `g-recaptcha`…); intestazione
  Cloudflare `cf-mitigated: challenge`; 403/429/503 con corpo HTML; iframe di verifica da Crawlee `blocked.py`. Un
  cookie o un'intestazione del WAF da soli (`incap_ses*`, `cf-ray`) sono solo un indizio nel motivo, mai «protetto».
  Esito `solo_email`, motivo «sito protetto: avvisi email o a mano». Esempio: Openjobmetis, oggi `layout` nel rapporto,
  che la ricerca indica dietro Incapsula: si conferma con queste firme, e se protetto **non si legge**.
- **Nuova misura di E4:** le stesse regole della prova (robots, 1 richiesta ogni 2 s) sulle pagine giuste (liste di
  offerte, non home né articoli), con il percorso nuovo; risultati in `docs/prove/`.

## 4. Parte B — Lettura col browser
- **Un'unica funzione:** `jobs/render.py` con `render_page(url, lim) -> Rendered(html, json_responses, status, reason)`.
  Unisce `recipe_page._browser_page` e `endpoint_probe.probe` (oggi mai chiamata): una sola sessione dà DOM finale e
  risposte JSON. Avvio con `core/browser.launch_chromium` e la pagina sicura di J0, rete filtrata con
  `webpolicy.guard_requests`.
- **Risposte intercettate:** si tengono solo quelle che la pagina stessa fa durante la resa, GET **e** POST (anche
  Algolia o GraphQL di sola ricerca): si leggono lì, dentro la sessione, e non si ripetono mai fuori dal browser (le
  POST con httpx restano fuori ambito, §11). Prima di `response.body()` si controllano `content-type` JSON e
  `content-length`, con un tetto per risposta e uno totale per pagina (il difetto da non copiare di Crawl4AI è leggere
  tutto senza tetto). Poi `endpoint_probe.select_endpoints` scarta cookie, `Authorization` e token dell'utente.
- **Stato JavaScript della pagina:** col browser, `page.evaluate` legge in una volta `window.__NUXT__`,
  `__NEXT_DATA__`, `__INITIAL_STATE__`, `__APOLLO_STATE__`, `__PRELOADED_STATE__` come testo JSON con un tetto di
  lunghezza (copre anche Nuxt 2, che senza browser vorrebbe un motore JS). Senza browser, in `jobs/embedded_json.py`:
  `__NEXT_DATA__` e `ng-state` con `json.loads`; Next.js App Router (`self.__next_f.push`) con il port di njsparser
  `flight_data` (MIT, ~60 righe); Nuxt 3 (`__NUXT_DATA__`, array piatto a indici) con il port di `unflatten` di devalue
  (MIT, ~60 righe). Lo stesso modulo serve alla classificazione per contare gli annunci già nella pagina.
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
- **Tipo dai primi byte:** oggi `readers.read` decide solo dall'estensione (l'unico controllo di firma è `%PDF` in
  `documents/identity.py:74`). Una tabella nostra di ~15 firme (`documents/readers/filetype.py`: PDF, OLE, ZIP con
  OOXML/ODF distinti da `zipfile.namelist()`, RTF, PNG/JPEG/GIF/WEBP/HEIC, eseguibili `MZ`/ELF), idea da filetype.py
  (MIT), verificata nei test con la tabella di puremagic. È condivisa con gli allegati (§6): una firma diversa
  dall'estensione si rifiuta.
- **PDF** testuali con `readers/pdf.py`; **scansionati** con l'OCR esistente (`documents/ocr.ocr_best`, Tesseract
  facoltativo) o con la visione locale (`documents/vision.py`, ruolo `lettore_foto`, `qwen3-vl:8b` in
  `catalog/models.yaml`, `local_only=True`): solo sul PC, mai al cloud. **Word/ODT/RTF** con `readers/office.py`.
- **Immagini e locandine:** quando il testo della pagina annuncio è scarso si prendono le `<img>` grandi (massimo 3) e
  si leggono come sopra.
- **Excel (XLSX/ODS):** non c'è un lettore (`xlsxwriter` scrive soltanto, `openpyxl` non è nelle dipendenze). Lettore
  nuovo `readers/sheets.py` (~150 righe): XLSX copiando da xlsx2csv (MIT, solo `zipfile` ed `expat`) le classi
  `Workbook`, `Relationships`, `SharedStrings`, `Sheet`, senza CSV, date e stili; ODS da `content.xml`
  (`table:table-row`, `table:table-cell`, `text:p`) con un tetto su `number-columns-repeated`/`number-rows-repeated`,
  che possono valere un milione. Nessuna dipendenza.
- **Widget e iframe ATS:** `classify.detect_ats` e `jobs/sources/ats/detect.py` guardano anche `iframe[src]` e
  `script[src]`. Impronte riscritte da noi e verificate sulle guide dei fornitori (l'elenco di webappanalyzer è GPL:
  solo idea): Greenhouse (token in `for=` di `boards.greenhouse.io/embed/job_board/js`), Personio (`*.jobs.personio.*`,
  già riconosciuto), SmartRecruiters, Workable (dall'id del widget si risale allo slug), Recruitee, BambooHR, Zoho
  Recruit, inRecruiting (anche l'iframe `inrecruiting.intervieweb.it`)… Poi l'adattatore che c'è già in
  `jobs/sources/ats/`. Adattatori nuovi `factorial` (`<tenant>.factorialhr.com`) e `join` (`join.com/companies/<slug>`)
  portati da `third_party/career-ops/providers/{factorial,join}.mjs` (MIT, commit d13fbc1).
- **RSS/Atom e sitemap generici:** `<link rel="alternate" type="application/rss+xml">` letto con `xml.etree` e le date
  con `email.utils`, come `gu_concorsi` (feedparser non serve); sitemap di annunci con JSON-LD come `agency_jsonld`, e
  se non basta il parser in streaming di Crawlee `_utils/sitemap.py` (Apache-2.0, `yarl` sostituito da
  `urllib.parse`, gzip con `zlib`). Spesso più leggeri del browser: si usano quando ci sono, anche per i siti `serve_js`.
- **«Carica altri» e scorrimento:** solo col browser, in `render_page`. Scorrimento copiato da Crawlee
  `infinite_scroll` (Apache-2.0: conta le richieste `xhr`/`fetch` dopo ogni passo, si ferma dopo 4 s senza richieste
  nuove) con in più un tetto di passi (10, come Crawl4AI) e una scadenza; «carica altri» con
  `get_by_role("button", name=…carica/mostra altri, load more…)` finché i link d'annuncio crescono, al massimo N volte.
  Tutto contato nello stesso tetto di §4. `Recipe.Pagination` resta per i link `next`.

## 6. Parte D — Download dei dati
- **Allegati:** i link a PDF/DOC/DOCX/ODT/RTF/XLSX/ODS/immagini nella pagina annuncio si offrono nel dettaglio
  dell'annuncio («Salva nei documenti»), su richiesta dell'utente, non in automatico. Si salvano con il percorso dei
  documenti che esiste (`documents/ingest.ingest_upload`, cifrati, `Document.encrypted`), categoria `annuncio` e un campo
  nuovo `Document.job_id` (facoltativo, migrazione). Limite 10 MB a file (`webpolicy.MAX_BYTES`, sotto il `MAX_UPLOAD`
  di 25 MB), tipi ammessi per estensione **e** per firma dei byte (tabella di §5); mai eseguibili, archivi (`.zip`,
  `.eml`), script o macro. Restano sul PC; al cloud va solo il testo estratto, dopo `privacy.pseudonymize()`.
- **Controllo del contenuto** prima di salvare (`documents/filecheck.py`), perché l'estensione non basta:
  OOXML con `[Content_Types].xml` che dichiara `vbaProject` o tipi `macroEnabled` → rifiuto anche di un `.docx`
  rinominato (da oletools `ftguess`, BSD-2); relazioni `TargetMode="External"` di tipo `attachedTemplate`, `oleObject`,
  `frame`, `subDocument` (da oletools `oleobj`, BSD-2); PDF con `/JS`, `/JavaScript`, `/Launch`,
  `/EmbeddedFile`, `/XFA`, `/RichMedia`, nomi esadecimali normalizzati (`/J#61vaScript`), da pdfid (pubblico dominio);
  `/OpenAction` e `/AA` (azioni automatiche) ammessi solo se ogni azione della catena `/Next` cambia pagina o vista
  (destinazione o `/S /GoTo`, elenco degli ammessi), rifiutati con `/URI`, `/Launch`, `/JavaScript`, `/SubmitForm`,
  `/ImportData`, `/GoToR`, `/GoToE`, `/Rendition`, `/Sound`, `/Named` o un tipo sconosciuto. Si controllano tutte le
  definizioni `N G obj` nei byte degli oggetti toccati (aggiornamenti incrementali, anche dei PDF firmati, e oggetti
  fuori dalla tabella xref), lette da pypdf in modo rigoroso. Nel dubbio si rifiuta: riferimento che non c'è, azione o
  dizionario dentro un `/ObjStm`, definizione che non si legge o con una chiave ripetuta, chiave nei byte fuori da un
  dizionario, catena oltre 32 azioni; decisione dell'utente del 05/12/2026 (`documents/pdfcheck.py`);
  ODF con cartelle `Basic/` o `Scripts/`; RTF con `\objdata`/`\object`; zip-bomb: somma di `ZipInfo.file_size` e
  rapporto di compressione prima di aprire (le immagini hanno già `DecompressionBombError` di Pillow). Nessun
  antivirus in più: su Windows Defender controlla già i file scritti (ClamAV, GPL, non vale la pena per uso personale).
- **Dati grezzi:** l'ultima pagina resa (HTML) e le risposte JSON di una fonte, salvate in `data/grezzi/<fonte>/`
  (mai nel repo), solo l'ultimo giro, cancellate dopo 7 giorni o con un pulsante. Prima del salvataggio
  `contacts.strip_people` toglie email, telefoni e nomi di terzi. Scaricabili dai «Dettagli tecnici» della fonte
  (`components/Common/Technical.tsx`), solo dal proprietario del profilo. Formato: un JSON nostro (pagina e risposte
  già filtrate da §4). Un HAR di Playwright (`record_har_mode="minimal"`, `record_har_content="omit"`, scritto solo a
  `context.close()`, intestazioni e cookie da ripulire) è solo un'esportazione facoltativa per DevTools.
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
con la libreria standard. I pezzi esterni sono copie o idee (§12), con `# Adattato da …` e licenza annotata. Se il
lettore di fogli risultasse inaffidabile, `openpyxl` è un'**eccezione da chiedere** (non prevista).

## 9. Prove
- **Tappa 1:** nuova misura delle pagine giuste (§3), con annunci per pagina e quanti siti risultano `serve_js`.
- **Accettazione:** almeno 10 siti `serve_js` letti con `render_page`, misura ripetuta 3 volte: annunci trovati, secondi
  per pagina, RAM massima del processo Chromium, quanti dati sono arrivati da JSON e quanti dal DOM; più 5 bandi in PDF
  (2 scansionati) e 2 locandine. Se il browser supera 15 s o 600 MB per pagina, lo si dice all'utente prima di
  attivarlo per tutti i siti `serve_js`.

## 10. Test
- J0: browser finto che registra le opzioni di `new_page` (rosso senza `service_workers="block"` e
  `accept_downloads=False`); nessuna chiamata diretta a `new_page()` fuori da `core/browser`.
- `render_page` con pagina finta servita in locale (come `tests/jobs/test_browser_guard.py`) o rigiocata da un HAR
  (`route_from_har`): robots, ritmo, tetto di byte per risposta e totale, media bloccati, anti-bot che ferma, GET e POST
  intercettate, «carica altri» e scorrimento con tetto di passi; un solo browser e chiuso alla fine.
- Fixture HTML per `serve_js` (una per segnale) e `antibot` (livello 1, livello 2 solo sotto 10 KB, `cf-mitigated`,
  cookie del WAF da solo che **non** basta), `__NEXT_DATA__`, flight data, `__NUXT_DATA__`, `ng-state`, iframe/script
  ATS, `factorial`, `join`, RSS e sitemap; nessuna rete vera (`respx`).
- File finti per ogni formato (PDF testuale e scansionato, DOCX, ODT, XLSX, ODS con celle ripetute un milione di volte,
  immagine); rifiutati: eseguibile, firma diversa dall'estensione, `.docx` con macro, modello remoto, PDF con
  `/J#61vaScript`, ODF con `Basic/`, RTF con `\objdata`, zip-bomb.
- Dati grezzi: dati di terzi tolti, scadenza, accesso negato a un altro profilo. Esportazione con i campi nuovi vuoti.
- Profilo e preferenze vuoti: niente errori. Tetto per giro: pagine oltre il tetto rimandate.

## 11. Fuori ambito
Siti con accesso o registrazione; aggiramento di protezioni; più browser in parallelo; scaricamento automatico degli
allegati senza richiesta; endpoint POST (Algolia, GraphQL) letti con httpx senza browser; trafilatura o lettori nuovi
come dipendenze; lavoro sullo smartphone.

## 12. Riuso
Regola dell'utente (04/12/2026, `AGENTS.md`): per GPL/AGPL prima (a) programma esterno o (b) idea/dati riscritti;
(c) copia solo con ok esplicito per pezzo. Dettagli e date: `docs/riuso/2026-12-04-riuso-online-js.md`.

| Tappa | Pezzo | Fonte | Licenza | Come si usa |
|---|---|---|---|---|
| J0 | `service_workers="block"`, `accept_downloads` | Playwright 1.64.1 (già dipendenza) | Apache-2.0 | API esistente |
| J1 | Firme anti-bot livello 1/2, `is_blocked` | Crawl4AI `antibot_detector.py` | Apache-2.0 | (c) copia |
| J1 | Segnali strutturali di pagina vuota | Crawl4AI `_structural_integrity_check` | Apache-2.0 | (c) copia, in `serve_js` |
| J1 | `cf-mitigated: challenge` | guida di Cloudflare | documentazione | (b) fatto |
| J1 | Iframe di verifica, codici bloccati | Crawlee `_utils/blocked.py` | Apache-2.0 | (c) copia, 3 righe |
| J1 | Indizi di presenza del WAF | wafw00f | BSD-3 | (b) idea; mai eseguito (manda richieste d'attacco) |
| J1 | Marcatori di framework JS | webappanalyzer | **GPL-3.0** | (b): sono fatti tecnici, ~12 regex nostre; (a) non serve, (c) renderebbe SearchJob GPL |
| J2 | Blocco media, forma del record di rete | Crawlee `block_requests`, Crawl4AI | Apache-2.0 | (b) idea, con `route` per tipo |
| J2 | Flight data di Next.js | njsparser `flight_data.py` | MIT | (c) copia, ~60 righe |
| J2 | `unflatten` di Nuxt 3 | devalue `src/parse.js` | MIT | (c) port in Python, ~60 righe |
| J3 | Lettore XLSX | xlsx2csv | MIT | (c) copia, ~150 righe |
| J3/J5 | Firme dei primi byte | filetype.py; puremagic nei test | MIT | (b) tabella nostra |
| J4 | Impronte dei widget ATS | webappanalyzer (categoria Recruitment) | **GPL-3.0** | (b): domini dei fornitori riscritti e verificati sulle loro guide; (c) renderebbe SearchJob GPL |
| J4 | Adattatori `factorial`, `join` | `third_party/career-ops/providers` | MIT | (c) copia |
| J4 | `infinite_scroll` | Crawlee `_playwright/_utils.py` | Apache-2.0 | (c) copia, ~40 righe, con tetto |
| J4 | Sitemap in streaming | Crawlee `_utils/sitemap.py` | Apache-2.0 | (c) copia se `agency_jsonld` non basta |
| J4 | Tipi di sitemap | ultimate-sitemap-parser | **GPL-3.0** | (b): c'è l'equivalente Apache in Crawlee; (a) è una libreria, non un programma |
| J5 | OOXML con macro, relazioni esterne | oletools `ftguess`, `oleobj` | BSD-2 | (c) copia, ~40 righe |
| J5 | Parole chiave dei PDF | pdfid | pubblico dominio | (c) copia |
| J5 | Antivirus | ClamAV | **GPL-2.0** | (a) sarebbe possibile, ma non si fa: Defender controlla già i file |
| J6 | HAR facoltativo, `route_from_har` nei test | Playwright | Apache-2.0 | API esistente |

## 13. Tappe proposte (una PR ciascuna, dettaglio nel piano)
0. **J0** Pagina sicura del browser (§2b): `core/browser.new_page` con Service Worker bloccati e download spenti, nei
   quattro punti che aprono Chromium; test che fallisce senza. Prima di tutte.
1. **J1** Classificazione: `adattatore` prima di `layout`, `serve_js`, `jobs/antibot.py`, nuova misura di E4.
2. **J2** `jobs/render.py` con le regole del browser e le risposte intercettate, `embedded_json.py` (njsparser,
   devalue), tetto `rendered_pages_per_run` (backend).
3. **J3** Formati: `fetch_document` per tipo, tabella delle firme, `readers/sheets.py`, locandine con OCR/visione locale.
4. **J4** Iframe/widget ATS, adattatori `factorial` e `join`, RSS/Atom e sitemap generici, «carica altri» e scorrimento.
5. **J5** Allegati nei Documenti: `Document.job_id`, `filecheck.py`, pulsante nel dettaglio dell'annuncio (usa J3).
6. **J6** Dati grezzi (JSON nostro, HAR facoltativo), esportazione arricchita, tetto in interfaccia (usa J2).
7. **J7** Prova di accettazione (§9), documenti, roadmap, architettura, retrospettiva.
J0, J1 e J3 toccano file disgiunti e vanno in parallelo; J0 si unisce per prima. J2 dopo J0 (riscrive `recipe_page` ed
`endpoint_probe`) e J1 (usa `antibot`). Poi J4 e J5 in parallelo, quindi J6 e J7. Gruppi e file verificati nel piano
`docs/superpowers/plans/2026-12-04-js-formati.md`.
