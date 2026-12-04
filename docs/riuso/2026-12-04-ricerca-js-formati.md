# Ricerca: siti caricati con JavaScript e formati «non leggibili» (04/12/2026, sola lettura)

## In evidenza
- **Il browser c'è già e legge già le pagine JS**, ma solo dentro le *ricette*: `Recipe.render = "browser"`
  (`jobs/recipe.py:72`), scelto da `recipe_learn._pick_render` (idea Crawlee: statico, e se ci sono < 3 link il
  browser) e usato da `recipe_page._browser_page` anche nella «Lettura con il modello locale» (`recipe_page.py:120`).
  Manca solo che l'Estrattore/la classificazione lo usino quando la pagina statica è vuota.
- **Adecco, Manpower, Synergie non sono un problema JS:** hanno già l'adattatore `agency` (sitemap + JSON-LD,
  `jobs/sources/agency_jsonld.py`, `jobs/data/agencies.yaml`; anche Randstad, Umana, Gi Group). La prova E4 ha
  misurato la loro pagina «trova lavoro», che non è la strada giusta. Il rapporto di classificazione lo mostra già
  nella colonna «Adattatore» (`agency`), ma l'esito resta `layout`: da correggere (adattatore dedicato > `layout`).
- **`endpoint_probe.probe()` (intercettazione delle risposte JSON) non è chiamato da nessuna parte**: c'è la logica
  (`select_endpoints`, testata) ma nessun flusso la usa. La classificazione trova `endpoint_pubblico` solo da
  `fetch(...)` scritti nell'HTML statico (`classify._JSON_CALL`) o dal catalogo API.
- **Adecco serve `__NEXT_DATA__`** (Next.js, 459 KB di HTML, ~1.900 occorrenze di «job»): probabilmente gli annunci
  sono già nel JSON incorporato della pagina statica, leggibile **senza browser**. Oggi `htmlreduce` toglie tutti gli
  `<script>` e `jsonld.py` legge solo `ld+json`, quindi quel JSON si perde.

## 1. Browser già nel progetto
- Dipendenza: `playwright>=1.64.1` in `backend/pyproject.toml` (Python). Avvio unico `core/browser.launch_chromium`
  (`PW_CHROMIUM` o `/opt/pw-browsers/chromium`, altrimenti il Chromium scaricato da Playwright).
- Chi lo installa: `scripts/avvio_passi.py` (passo `chromium`, controlla le revisioni di `browsers.json`);
  in CI `.github/workflows/check.yml:52` `uv run playwright install [--with-deps] chromium`, con cache di
  `ms-playwright` (Linux e Windows). Quindi **gira in CI**, ma solo per PDF dei CV e form (finto ATS locale);
  `probe()` e `_browser_page()` sono `pragma: no cover`, testati con una pagina finta (`tests/jobs/test_browser_guard.py`).
- Usi: `cv/render.py` (HTML → PDF), `applications/forms/run.py` (compilazione form), `recipe_page._browser_page`,
  `endpoint_probe.probe`.
- Sicurezza: `webpolicy.guard_requests(page, url)` intercetta ogni richiesta (`page.route("**/*")`): niente rete di
  casa per redirect/iframe/script, navigazione principale mai verso portali vietati/aggregatori; `never_read`/`private`
  prima di aprire. Il form agent si ferma davanti a CAPTCHA (`applications/forms/agent.py:15-29`).
- **Mancano** nel percorso browser: robots.txt e ritmo per dominio (c'è solo perché `recipe_page` chiama prima
  `fetch_page` statico, che li applica; `probe()` non li applica), tetto di byte, blocco di immagini/font/media
  (risparmio RAM e banda), timeout di pagina oltre `goto(..., 30 s)`, rilevamento CAPTCHA/anti-bot in lettura.
- **Riuso:** sì. Pattern consigliato: un solo modulo `jobs/render.py` (o in `webpolicy`) con
  `render_page(url) -> Rendered(html, json_responses)`, che unisce `_browser_page` e `probe` (stessa sessione: si
  ottengono insieme DOM finale e risposte JSON) e passa l'HTML a `jsonld.extract_jobpostings`, `extract_ai.extract_postings`
  e `run_recipe`, e le risposte a `endpoint_probe.select_endpoints`. Contratto piccolo, testabile con pagina finta.

## 2. Intercettare le API contro rendere il DOM
| | Intercettazione JSON (`endpoint_probe`) | DOM reso (`_browser_page`) |
|---|---|---|
| C'è | `select_endpoints` (solo GET 200 JSON, niente cookie/Authorization/token utente, chiave solo se scritta nella pagina, `job_list` cerca una lista con titoli) + adattatore `public_endpoint` che poi legge l'endpoint con httpx, **senza browser** | sì, usato dalle ricette |
| Pro | dato strutturato, poi lettura leggera ad ogni giro (niente browser né AI) | funziona sempre se la pagina mostra il testo; regge con ricetta o NuExtract |
| Contro | fragile su POST (Algolia, GraphQL: oggi scartati), firme/token di sessione; mappatura campi euristica (`_FIELDS`) | Chromium a ogni giro (RAM, ~2-5 s), più lento |
| Manca | chi lo chiama (pulsante «Prova a leggere i dati della pagina» nella classificazione/Fonti), POST di sola ricerca (Algolia `/1/indexes/*/query`, con chiave pubblica già prevista), salvataggio dell'endpoint nella `Source` | uso automatico quando la pagina statica è vuota; scroll/«carica altri» |
- Ordine consigliato per un sito `layout` con pagina vuota: (a) JSON incorporato statico (`__NEXT_DATA__`, `__NUXT__`,
  `window.__INITIAL_STATE__`, `drupalSettings`) → `job_list`; (b) `probe` una volta (durante la classificazione) →
  `public_endpoint` per sempre; (c) solo se a e b falliscono, DOM reso a ogni giro → ricetta o NuExtract.

## 3. Quanti siti sono probabilmente JS
- Elenco 114: `layout` 59. Dalla prova E4: 4 su 20 «pagina quasi vuota senza JS» (Adecco, Manpower, Synergie,
  Michael Page); gli altri 5 a zero erano sezioni sbagliate (bandi per enti, articoli), non JS.
- 4 curl ridotti oggi (UA `SearchJob`, nessuna pagina salvata):

| Pagina | HTTP / byte | Segnale | Lettura |
|---|---|---|---|
| michaelpage.it/job-search | 200 / 65 KB | 14 script, nessun ld+json, ~13 K caratteri di testo | elenco probabilmente via XHR (Drupal): `probe` |
| adecco.com/find-a-job | 200 / 459 KB | `__NEXT_DATA__`, ~1.900 «job» | JSON incorporato, già `agency` |
| manpower.it/it/trova-lavoro | 200 / 161 KB | stato JS incorporato, nessun ld+json | già `agency` |
| welcometothejungle.com/it/jobs | 200 / 32 KB | quasi nessun testo d'annuncio | SPA (noto: Algolia con chiave pubblica) → `probe` + POST |
- Stima: tra i 59 `layout`, probabili SPA/JS da verificare (per nome e tecnologia nota, non misurati): Michael Page,
  Hays, Welcome to the Jungle, Wellfound, JobTeaser, Joinrs, Xing, Malt, Freelancer, Workaway/Worldpackers,
  Openjobmetis (Incapsula: anti-bot, **non si legge**). Ordine di grandezza **10-15 siti**, di cui 3-4 già coperti da
  `agency`. Misura vera a costo zero: aggiungere a `site_survey` un indicatore «pagina vuota» (testo ridotto < N
  caratteri e nessun link d'annuncio, più `__NEXT_DATA__`/bundle) senza browser.

## 4. Altri formati
| Formato | Supportato? | Dove | Cosa manca |
|---|---|---|---|
| PDF testuale (bandi PA) | sì, parziale | `inpa._study_title` (pypdf, prime 6 pagine, solo titolo di studio); lettore completo `documents/readers/pdf.py` (pypdf + pdfplumber tabelle + pypdfium2) | annuncio/bando che è un PDF: `manual.fetch_page` fa `.text[:500_000]` → testo illeggibile. Serve instradare per `content-type` verso `documents.readers.read()` e poi `extract_postings` sul testo |
| PDF scansionato | sì nei documenti | `readers/pdf._ocr_page` → `documents/ocr.ocr_best` (Tesseract facoltativo; `ocr_image` tolta in S5 era solo un doppione) | collegarlo agli annunci (stesso instradamento) |
| DOCX/ODT/RTF/DOC/HTML/TXT | sì nei documenti | `readers/office.py` (`OFFICE_EXT`) | stesso instradamento |
| XLSX/ODS | no in lettura (`xlsxwriter` scrive soltanto; `openpyxl` scartato in fase 5) | — | lettura con `zipfile` + XML (come `office._docx`), niente dipendenza; raro negli annunci |
| Immagini/locandine | sì nei documenti | `readers/images.py` (OCR) + `documents/vision.py` (ruolo `lettore_foto`, `run_role(..., local_only=True, images=[...])`, `qwen3-vl:8b` in `catalog/models.yaml`, mai cloud) | prendere le `<img>` grandi della pagina annuncio quando il testo è scarso; `ryz-vision` non è nel catalogo né nel codice |
| iframe di ATS | parziale | `classify.detect_ats` su URL e `href`; `htmlreduce` **toglie gli iframe** | leggere anche `iframe[src]` (e `script[src]` dei widget: Personio, Recruitee, Teamtailor…) e passare all'ATS già supportato (`jobs/sources/ats/`) |
| Scroll infinito / «carica altri» | no | `Recipe.Pagination` segue solo un link `next` (`recipe.py:126-133`) | col browser: clic su «carica altri»/scroll fino a N volte o, meglio, l'XHR con `page=`/`offset=` trovato da `probe` |
| RSS/Atom | sì per fonti note | `gu_concorsi` (RSS S4), `ats/teamtailor` (jobs.rss), `ats/personio` (XML), weworkremotely | lettore RSS generico per `<link rel="alternate" type="application/rss+xml">` della pagina (regex come `gu_concorsi`, nessuna dipendenza) |
| Sitemap | sì per fonti note | `agency_jsonld` (sitemap + lastmod + robots con `*`), `inpa` | sitemap generica per i siti `layout` con pagine annuncio JSON-LD (spesso il modo più leggero) |
| JSON incorporato (Next/Nuxt) | no | — | estrattore stdlib: trova lo script, `json.loads`, `endpoint_probe.job_list` + `_FIELDS` di `public_endpoint` |

## 5. Riuso
| Pezzo | Licenza | Verdetto |
|---|---|---|
| Playwright (già dipendenza) | Apache-2.0 | **usare**: copre rendering e intercettazione, nessuna eccezione nuova |
| `documents/readers/*`, `documents/vision.py`, `ocr.py` (interni) | progetto | **riusare** via interfaccia `documents.readers.read()` (è un modulo diverso: serve una funzione pubblica, non gli interni) |
| Crawlee `RenderingTypePredictor` | Apache-2.0 | solo idea, già applicata in `_pick_render` |
| Crawl4AI | Apache-2.0 | dipendenza **no** (34 dipendenze, fase 5); da copiare: idee di `scan_full_page`/`js_code` per lo scroll, `wait_for` |
| trafilatura | Apache-2.0 | era nella lista approvata di fase 5 ma **non è in pyproject**: oggi servirebbe un'eccezione; per il testo principale basta `htmlreduce` |
| readability (Mozilla JS / readability-lxml) | Apache-2.0 | solo idea (il punteggio dei blocchi); non serve per elenchi |
| extruct | BSD-3 | file da copiare solo se servisse microdata/RDFa; JSON-LD c'è già |
| docling | MIT (da verificare all'adozione) | no: pesante (torch, modelli), già scartato in `ricerca-cv-documenti.md` |
| marker | codice Apache-2.0 (prima GPL), pesi OpenRAIL-M con soglia di fatturato | **da non usare** |
| unstructured | Apache-2.0 | no: enorme, duplica `documents/readers` |
| markitdown (Microsoft) | MIT (da verificare) | solo idea: abbiamo già tutti i lettori |
| playwright-stealth / undetected-chromedriver / risolutori captcha | — | **mai**: aggirano protezioni (spec Fonti intelligenti §38) |
- Nessuna dipendenza nuova necessaria. Eccezioni da chiedere solo se si volesse trafilatura (testo principale) o
  un lettore XLSX dedicato.

## 6. Limiti legali, etici e di carico
- Già regole del progetto: robots.txt (`limits.respect_robots`), `never_read` (portali/aggregatori, lista
  `solo_email`), rete privata vietata, 1 richiesta ogni 2 s per dominio, niente login/chiavi private/captcha aggirati
  (`docs/superpowers/specs/2026-11-09-fonti-intelligenti-design.md:38`). Il browser deve passare dagli stessi
  controlli: robots e ritmo **anche** per le richieste che fa la pagina verso il proprio dominio (oggi no).
- Anti-bot (Incapsula/Cloudflare challenge, 403/429 come Subito, Bakeca, Hosco, Superprof, Techcompenso): si
  riconosce e ci si ferma con «sito protetto: avvisi email o a mano». UA onesto `SearchJob`, niente finti utenti.
- Termini d'uso: un sito che vieta la lettura automatica resta `solo_email` anche se tecnicamente leggibile col browser.
- Carico: Chromium headless ~200-400 MB per pagina con immagini bloccate; con ~3 GB liberi **un browser alla volta,
  chiuso prima di avviare NuExtract** (8 GB di GPU per Ollama, anche RAM di sistema). Contare le pagine rese nel
  tetto per giro (`local_turn`). Preferire «browser una volta, poi endpoint/JSON con httpx».

## 7. «Download dati»: significati possibili
1. **Esportare gli annunci letti:** c'è già (`jobs/export.py`, Excel/CSV con protezione da formule, rotta
   `api/routes/jobs.py:106`).
2. **Scaricare gli allegati del bando** (PDF di inPA/GU/enti): oggi letti al volo solo da inPA per il titolo di studio,
   non salvati. Si potrebbe salvarli nei documenti dell'annuncio (con conferma, cartella `data/`, limite 10 MB di
   `webpolicy.MAX_BYTES`) e leggerli con `documents.readers`.
3. **Scaricare i dati grezzi di una fonte** (JSON dell'endpoint o pagina resa) per debug/ricette: utile solo come
   strumento di sviluppo, fuori dal repo.
Domanda da fare all'utente: quale dei tre intende.

## Proposta di tappe (da validare con l'utente)
1. Classificazione: adattatore dedicato vince su `layout`; indicatore «pagina vuota/JS» senza browser.
2. JSON incorporato (`__NEXT_DATA__` & co.) → `job_list`, senza browser.
3. `render_page` unico (DOM + JSON intercettati) con robots, ritmo, blocco media, rilevamento anti-bot; `probe`
   collegato alla classificazione (salva `public_endpoint`, anche POST di sola ricerca).
4. Instradamento per `content-type`: PDF/DOCX/immagini → `documents.readers` → Estrattore.
5. iframe/widget ATS e RSS/sitemap generici; poi «carica altri».
