# Riuso online per lo spec «JS, formati e download» (04/12/2026, sola lettura)

Completa `docs/riuso/2026-12-04-ricerca-js-formati.md` (non ripete ciò che c'è). Licenze lette con l'API di GitHub
il 04/12/2026 (campo `license` più il file LICENSE quando era `NOASSERTION`); date = ultimo push.
Classe: **dip** = dipendenza (vietata senza eccezione), **copia** = file/funzione da portare con
`# Adattato da …`, **idea** = solo il principio riscritto, **no**.
Colonna «uso» (decisione dell'utente del 04/12/2026, per GPL/AGPL): (a) programma esterno chiamato come processo
separato; (b) solo idea o dati di fatto riscritti; (c) copia del codice, che renderebbe SearchJob GPL/AGPL.

## J1 — Anti-bot e «serve JavaScript» senza browser
| Pezzo | Dove | Licenza | Cosa copiare | Classe | Uso |
|---|---|---|---|---|---|
| **Crawl4AI `antibot_detector.py`** | github.com/unclecode/crawl4ai, `crawl4ai/antibot_detector.py` (281 righe, ult. modifica 09/03/2026) | Apache-2.0 | `_TIER1_PATTERNS` (Akamai `Reference #…`, «Pardon Our Interruption», Cloudflare `__cf_chl_f_tk=`, `cf-error-code`, `/cdn-cgi/challenge-platform/…orchestrate`, PerimeterX `window._pxAppId=`, `captcha.px-cdn.net`, DataDome `captcha-delivery.com`, `_Incapsula_Resource`, «Incapsula incident ID», Sucuri, Kasada `KPSDK`); `_TIER2_PATTERNS` solo su pagine < 10 KB («Just a moment», «Checking your browser», `g-recaptcha`/`h-captcha`, «Access Denied»); `is_blocked(status, html)` (403/503 con HTML = bloccato) | **copia** | — |
| idem, `_structural_integrity_check` | stesso file | Apache-2.0 | segnali «no body», testo visibile < 50, nessun elemento di contenuto, «script-heavy shell»: **sono il nostro `serve_js`, non anti-bot** (Crawl4AI li mescola) | **copia** in `serve_js` | — |
| Cloudflare `cf-mitigated: challenge` | developers.cloudflare.com/cloudflare-challenges/challenge-types/challenge-pages/detect-response | doc ufficiale | intestazione presente su ogni pagina di verifica, unico valore `challenge`: il segnale più sicuro | **idea** (fatto) | — |
| Crawlee `blocked.py` | github.com/apify/crawlee-python `src/crawlee/_utils/blocked.py`; `sessions/_session.py` | Apache-2.0 | `RETRY_CSS_SELECTORS` (Turnstile `iframe[src^="https://challenges.cloudflare.com"]`, `iframe[src*="_Incapsula_Resource"]`); codici bloccati predefiniti `[401, 403, 429]` | **copia** (3 righe) | — |
| wafw00f plugin | github.com/EnableSecurity/wafw00f `wafw00f/plugins/{cloudflare,incapsula,perimeterx,sucuri,awswaf,f5bigipasm}.py` (push 04/12/2026) | BSD-3 | firme di **presenza** del WAF (cookie `incap_ses*`/`visid_incap*`, `cf-ray`, `X-Sucuri-ID`): utili solo come indizio nel motivo, **non** per dire «protetto» (Cloudflare c'è su metà del web). Lo strumento manda richieste d'attacco: mai eseguirlo | **idea** | — |
| Marcatori di framework JS | github.com/enthec/webappanalyzer `src/technologies/*.json` (fork di Wappalyzer, push 01/12/2026) | **GPL-3.0** | radici e variabili: `div#__next`/`__NEXT_DATA__`, `div[id^=__nuxt]`/`window.__NUXT__`/`/_nuxt/`, `[ng-version]`, `div#___gatsby`, `__remixContext`, `#svelte-announcer`/`data-sveltekit-*`, `astro-island`/`/_astro/`, `script#__APOLLO_STATE__` | **idea** | **(b)**: sono fatti tecnici; si scrive la nostra lista di ~12 regex. (a) inutile, (c) ci renderebbe GPL |

Euristica `serve_js` consigliata (riscritta): testo ridotto < N **e** nessun link `_JOB` **e** almeno un segnale tra
radice vuota (`<div id="root|app|__next|__nuxt|___gatsby"></div>`, `<app-root>`), `<noscript>` con «enable JavaScript»,
rapporto byte di `<script>`/byte totali > 0,5, o i marcatori sopra. «Protetto» solo con tier 1/2, `cf-mitigated`,
o 403/429/503 con HTML: un cookie Incapsula da solo **non** basta (Openjobmetis va confermato così).

## J2 — Resa col browser, JSON incorporato
| Pezzo | Dove | Licenza | Cosa copiare | Classe | Uso |
|---|---|---|---|---|---|
| **`service_workers="block"`** | Playwright 1.64.1 installato, `sync_api/_generated.py:3189` | Apache-2.0 | nota ufficiale: `route()` **non intercetta** le richieste dei Service Worker; consiglia `new_context(service_workers="block")`. Oggi `recipe_page`, `endpoint_probe`, `forms/run`, `cv/render` usano `browser.new_page()` senza: `guard_requests` aggirabile. Anche: «Enabling routing disables http cache» (riga 3234) | **idea** (API già nostra) | — |
| Crawlee `block_requests` | crawlee-python `src/crawlee/crawlers/_playwright/_utils.py` | Apache-2.0 | lista `_DEFAULT_BLOCK_REQUEST_URL_PATTERNS` e blocco via CDP `Network.setBlockedURLs` (più leggero di `route` per media) — da noi meglio `route` per tipo (`image`,`media`,`font`) dentro `guard_requests`, che già fa `route("**/*")` | **idea** | — |
| Crawl4AI cattura rete | `crawl4ai/async_crawler_strategy.py` ~640-720 | Apache-2.0 | forma del record (url, metodo, `post_data`, `resource_type`, status, corpo). Difetto da non copiare: legge `response.text()` senza tetto → noi: `content-length` e `content-type` JSON prima di `body()`, tetto totale | **idea** | — |
| Lettura dello stato **col browser** | API Playwright `page.evaluate` | Apache-2.0 | `evaluate("() => JSON.stringify(window.__NUXT__ ?? window.__NEXT_DATA__ ?? window.__INITIAL_STATE__ ?? window.__APOLLO_STATE__ ?? window.__PRELOADED_STATE__ ?? null)")` con tetto di lunghezza: copre anche Nuxt 2 (`window.__NUXT__=(function(a,b){…})`), che senza browser servirebbe un motore JS | **idea** | — |
| **njsparser** (Next.js App Router) | github.com/novitae/njsparser `src/njsparser/parser/flight_data.py` (push 13/11/2026) | MIT | regex `_re_f_init`/`_re_f_payload` per `self.__next_f.push([1,"…"])` e `decode_raw_flight_data` (righe di testo «id:json»); senza orjson/pydantic | **copia** (≈60 righe) | — |
| **devalue `unflatten`** (Nuxt 3) | github.com/Rich-Harris/devalue `src/parse.js` (312 righe, push 03/12/2026) | MIT | `<script id="__NUXT_DATA__" type="application/json">` è un array piatto a indici; portare in Python solo `unflatten` (indici, `-1` undefined, `-2` buco, `-3` NaN, tipi `Date`/`Set`/`Map`/`Reactive`) | **copia** (port, ≈60 righe) | — |
| Angular TransferState | — | — | `<script id="ng-state" type="application/json">` (o `serverApp-state`): JSON puro, `json.loads` | **idea** | — |
| chompjs | github.com/Nykakin/chompjs (push 27/10/2026) | MIT | estensione in C: non copiabile come Python; con il browser e i due port sopra non serve | **no** | — |
| extruct microdata | github.com/scrapinghub/extruct `extruct/w3cmicrodata.py` (257 righe) | BSD-3 | richiede `html_text` e `lxml.html.clean` (oggi pacchetto a parte): solo se la prova trova `itemtype=…/JobPosting` in microdata; RDFa no (pyRdfa3) | **idea** / copia rinviata | — |

## J3 — Formati
| Pezzo | Dove | Licenza | Cosa copiare | Classe | Uso |
|---|---|---|---|---|---|
| **xlsx2csv** | github.com/dilshod/xlsx2csv `xlsx2csv.py` (1399 righe, push 30/11/2026) | MIT | solo libreria standard (`zipfile`, `xml.parsers.expat`): classi `Workbook`, `Relationships`, `SharedStrings`, `Sheet` (righe 456-760 circa), senza CSV/date/stili → `readers/sheets.py` ≈150 righe | **copia** | — |
| ODS | — | — | `content.xml`: `table:table-row`/`table:table-cell`/`text:p`; tetto su `table:number-columns-repeated` e `number-rows-repeated` (valgono anche 1 048 576) | **idea** | — |
| filetype.py | github.com/h2non/filetype.py `filetype/types/document.py`, `archive.py`, `image.py` (push 02/05/2025) | MIT | firme dei primi byte (PDF `%PDF`, OLE `D0 CF 11 E0`, ZIP `PK\x03\x04`, RTF `{\rtf`, PNG/JPEG/GIF/WEBP/HEIC, PE `MZ`, ELF); OOXML/ODF distinti dentro lo zip (`word/`,`xl/`, file `mimetype`). Avendo tutti i byte, basta `zipfile.namelist()` | **idea** (tabella di ~15 firme nostra) | — |
| puremagic | github.com/cdgriffith/puremagic `puremagic/magic_data.json` (172 KB) | MIT | tabella enorme: solo come verifica delle nostre firme nei test | **idea** | — |
| PDF/OCR/visione | progetto (`documents/readers`, `ocr.py`, `vision.py`) | — | confermato: nessun pezzo esterno serve | — | — |
Nota: oggi `documents.readers.read` decide **solo per estensione**; nessun controllo della firma (unico `%PDF` in
`documents/identity.py:74`). La funzione per tipo serve sia a J3 sia a J5.

## J4 — ATS, RSS/sitemap, «carica altri»
| Pezzo | Dove | Licenza | Cosa copiare | Classe | Uso |
|---|---|---|---|---|---|
| **Impronte dei widget ATS** | webappanalyzer, categoria 101 «Recruitment» (76 voci) | **GPL-3.0** | `scriptSrc`/`dom`: Greenhouse `\.greenhouse\.io/`; Personio `\.cdn\.personio\.`, `a[href*=.jobs.personio.]`; SmartRecruiters `\.smartrecruiters\.com/`; Workable `a[href*=.workable.com/]`; Recruitee `a[href*=.recruitee.com]`; BambooHR, JobAdder, Jobvite, Freshteam, Zoho Recruit `\.zohocdn\.com/recruit/`, onlyfy `prescreen\.io/.*iframeWidget\.js`, Jobylon, Talention, Phenom, PageUp, Talent Clue, WP Job Openings | **idea** | **(b)**: fatti (domini dei fornitori) riscritti nel nostro `detect.py`, verificati sulle doc dei fornitori |
| Greenhouse embed | boards.greenhouse.io/embed/job_board/js?for=`<token>` → iframe `job-boards.greenhouse.io/embed/job_board?for=<token>`, contenitore `#grnhse_app` (script servito, support.greenhouse.io art. 46365908766875) | doc/servizio | il **token** sta in `for=`: con quello si usa l'adattatore `greenhouse` esistente | **idea** | — |
| Workable embed | `https://www.workable.com/assets/embed.js` + `whr_embed(<id>, {...})`, `#whr_embed_hook` (help.workable.com art. 115012801727; esempio CodePen) | doc | id numerico, non lo slug: serve risalire allo slug (link `apply.workable.com/<slug>`) | **idea** | — |
| Personio iframe | `<account>.jobs.personio.de/?language=it`, feed `/xml?language=it` (developer.personio.de/docs/integration-via-iframe) | doc | `detect_ats` già copre `*.jobs.personio.(de|com)` | **idea** | — |
| career-ops `factorial.mjs`, `join.mjs` | `third_party/career-ops/providers/` (commit d13fbc1, MIT) | MIT | **mancano nel progetto**: `<tenant>.factorialhr.com`, `join.com/companies/<slug>` (+ sitemap). inRecruiting: anche `inrecruiting.intervieweb.it/app.php?...` (iframe) | **copia** | — |
| Altamira, Zucchetti HR | altamirahrm.com (siti «lavora con noi» su dominio del cliente, es. jobs.fbk.eu) | — | nessuna impronta pubblica trovata: da misurare in tappa (testo/piè di pagina, percorsi `.htm`) | **idea** da verificare | — |
| **Crawlee `infinite_scroll`** | crawlee-python `src/crawlee/crawlers/_playwright/_utils.py` | Apache-2.0 | conta le richieste `xhr/fetch` dopo ogni `mouse.wheel`; si ferma dopo 4 s senza richieste nuove. **Senza tetto**: aggiungere N passi e scadenza | **copia** (≈40 righe) | — |
| Crawl4AI `_handle_full_page_scan` | `async_crawler_strategy.py:1259` | Apache-2.0 | `max_scroll_steps` predefinito **10** «per evitare blocchi», `scroll_delay` | **idea** (valori) | — |
| «Carica altri» | Playwright `get_by_role("button", name=re.compile(r"(carica|mostra|vedi) (altr[ie]|di più)|load more|show more", re.I))` | Apache-2.0 | nostro: clic finché il numero di link `_JOB` cresce, max N | **idea** | — |
| Crawlee sitemap | crawlee-python `src/crawlee/_utils/sitemap.py` | Apache-2.0 | parser SAX in streaming (`_XMLSaxSitemapHandler`, `_TxtSitemapParser`, gzip via `zlib`): sostituire `yarl` con `urllib.parse` | **copia** se `agency_jsonld` non basta | — |
| ultimate-sitemap-parser | github.com/GateNLP/ultimate-sitemap-parser (push 26/11/2026) | **GPL-3.0** | tipi di sitemap (indice, testo, RSS/Atom come sitemap, Google News) | **idea** | **(b)**: c'è l'equivalente Apache in Crawlee; (a) è libreria, non programma; (c) no |
| feedparser | github.com/kurtmckee/feedparser (push 02/11/2026) | BSD-2 (codice), file LICENSE letto | non serve: RSS/Atom con `xml.etree` + `email.utils.parsedate_to_datetime`/`datetime.fromisoformat`; niente autodiscovery (feedfinder2, MIT, 2022, usa bs4) | **no** / idea | — |

## J5 — Allegati: controllo dei file
| Pezzo | Dove | Licenza | Cosa copiare | Classe | Uso |
|---|---|---|---|---|---|
| **oletools `ftguess.py`** | github.com/decalage2/oletools `oletools/ftguess.py` (push 14/02/2026) | BSD-2 (LICENSE.md letto) | `FType_Generic_OpenXML.recognize` (righe 387-485): `_rels/.rels` + `[Content_Types].xml`; costanti `CTYPE_VBAPROJECT = application/vnd.ms-office.vbaProject` e i tipi `…macroEnabled…` → rifiuto anche di un `.docx` rinominato che contiene macro | **copia** (≈40 righe) | — |
| **oletools `oleobj.py`** | `find_external_relationships` (riga 807), `BLACKLISTED_RELATIONSHIP_TYPES` (riga 216) | BSD-2 | relazioni `TargetMode="External"` di tipo `attachedTemplate`, `oleObject`, `frame`, `subDocument`… (modello remoto = vettore noto) | **copia** | — |
| **pdfid** (Didier Stevens) | github.com/DidierStevens/DidierStevensSuite `pdfid.py` v0.2.10 | **pubblico dominio** (intestazione del file) | parole chiave `/JS`, `/JavaScript`, `/AA`, `/OpenAction`, `/Launch`, `/EmbeddedFile`, `/XFA`, `/RichMedia`, `/AcroForm`, `/ObjStm`, `/Encrypt`; normalizzazione dei nomi esadecimali (`HexcodeName2String`: `/J#61vaScript`) | **copia** | — |
| pypdf (già dip.) | progetto | BSD-3 | in alternativa: `/Names/JavaScript`, `/OpenAction`, `/AA` dal catalogo; più preciso ma solo su PDF validi | **idea** | — |
| ODF/RTF/zip | — | — | ODF: cartelle `Basic/` o `Scripts/` nello zip; RTF: `\objdata`, `\object` (idea da `rtfobj`, BSD-2); zip-bomb: somma `ZipInfo.file_size` e rapporto di compressione prima di leggere; Pillow ha già `DecompressionBombError` | **idea** | — |
| ClamAV `clamscan` | clamav.net | **GPL-2.0** | scansione antivirus del file salvato | facoltativo | **(a)** se installato, processo separato; ma su Windows Defender scansiona già i file scritti su disco: per uso personale **non vale la pena** |

## J6 — Dati grezzi
| Pezzo | Dove | Licenza | Cosa copiare | Classe | Uso |
|---|---|---|---|---|---|
| HAR di Playwright | `new_context(record_har_path=…, record_har_mode="minimal", record_har_content="omit"|"embed", record_har_url_filter=…)` (verificato in `_generated.py:1426-1430`) | Apache-2.0 | formato standard apribile in Chrome DevTools; **scritto solo a `context.close()`**; contiene intestazioni e cookie → da ripulire. Consiglio: nostro JSON (pagina + risposte già filtrate) e HAR «minimal, omit» solo come esportazione facoltativa | **idea** | — |
| `route_from_har` | Playwright (`_generated.py:3262`) | Apache-2.0 | rigioca un HAR registrato: utile per test di `render_page` senza rete | **idea** | — |
