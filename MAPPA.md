# MAPPA di SearchJob

Com'è fatto SearchJob, file per file: cos'è, cosa fa, come si collega agli altri. Si legge da una persona o da un
agente AI che riprende il lavoro senza altro materiale. Assorbe `docs/architettura.md` (che nel repo di sviluppo
resta un rimando).

## Come si legge e come si tiene aggiornata
- **Parti a mano:** gli schemi e le sezioni «Pezzi principali», «Moduli del backend» e «Contratti e punti di
  estensione», poi le «Voci per file». Ogni riga `` - `percorso` — descrizione `` descrive un file; il percorso può
  essere un modello (`cartella/*.py` per i file di una cartella, `cartella/**` anche per le sottocartelle), usato per
  famiglie di file simili (migrazioni, componenti di una pagina, file generati).
- **Parte generata:** in fondo, tra due marcatori, da `scripts/genera_mappa.py` (elenco dei file con le righe, import
  tra i moduli, percorsi pubblici dell'API, ruoli, pagine). Si riscrive con `py -3 -I scripts/genera_mappa.py --scrivi`
  e non si modifica a mano.
- **Controllo:** `scripts/controlla_mappa.py` (dentro `scripts/check.sh`) fallisce se un file tracciato del runtime
  non ha una voce, o se una voce descrive un file che non esiste più. La voce di ogni file nuovo è parte della task,
  come la roadmap. **Fino alla chiusura di R10 (tappa 4b del piano di pulizia) è solo un avviso** (stampa l'elenco ed
  esce 0, così le PR del ridisegno non si rompono); poi in `scripts/check.sh` la riga `MAPPA_OPZIONI=""` diventa
  `MAPPA_OPZIONI="--blocca"` e il controllo blocca.
- **Cosa conta come runtime:** `backend/searchjob/`, `roles/`, `catalog/`, `data-static/`, il sorgente e i file di
  build del frontend, l'avvio su Windows (`scripts/windows/`, `scripts/setup_env.py`, `scripts/avvio_passi.py`, i due
  `.bat`) e i file di dipendenze. Test, documenti, CI, `third_party/` e gli altri script sono solo del repo di sviluppo.

## Schema
```mermaid
flowchart LR
  U[Browser dell'utente] -->|http://localhost:8000| F[Interfaccia React<br/>frontend/src]
  F -->|API REST, token automatico| A[FastAPI<br/>backend/searchjob/api]
  A --> M[Moduli di dominio<br/>backend/searchjob/*]
  M --> DB[(SQLite WAL<br/>data/, migrazioni Alembic)]
  M --> V[Cassaforte<br/>chiave in data/vault.key]
  M --> R[ai/runner.py]
  R -->|privacy.pseudonymize prima| P{Provider AI}
  P --> P1[anthropic]
  P --> P2[openai_compat<br/>anche Ollama locale]
  P --> P3[claude_cli]
  P2 --> P4[nuextract<br/>formato NuExtract su Ollama]
  R -.->|prompt| RO[roles/&lt;ruolo&gt;/]
  M --> J[Fonti annunci<br/>jobs/sources, ATS]
  M --> X[Connettori MCP, mail, OSRM]
```

## Pezzi principali
- **Avvio:** `Avvia SearchJob.bat` lancia `scripts/windows/avvia.ps1`, che:
  - prepara `uv`, `bun` e Chromium;
  - ricompila l'interfaccia solo se è cambiata (impronta in `data/.interfaccia`) e la mette in
    `backend/searchjob/frontend`;
  - fa il backup di `data/` e solo se riesce aggiorna il database, poi apre il browser.

  Il log dell'avvio è in `data/logs/avvio.log`; ogni passo che può fallire ferma l'avvio con un messaggio. Se la
  build fallisce resta la versione precedente e `setup_env.py frontend-failed` lascia
  `data/.interfaccia-non-aggiornata`: l'app lo mostra sotto l'intestazione (`GET /utils/startup-status/`,
  `core/startup.py`) finché una build non riesce (errore 290).

  Il backup all'avvio ruota solo le proprie cartelle (5 più l'ultima per schema) e non ruota se la copia del
  database non è sana (errore 450). Un ripristino con uno schema più vecchio lascia `data/.ripristino-da-completare`:
  la stessa barra chiede di riavviare finché la migrazione non l'ha aggiornato (errore 451).

  Aggiornamento con un clic (T7): con `UPDATE_ON_EXIT` (lo mette solo `avvia.ps1`) il modulo `updates` fa
  `git fetch` all'avvio e ogni 6 ore e confronta con il ramo seguito; «Aggiorna» (`POST /updates/apply`) fa
  uscire il server con il **codice 4** (`core/restart.py`, come il codice 3 della modalità sviluppatore).
  `avvia.ps1` chiama `Update-SearchJob` di `scripts/windows/aggiorna.ps1`: commit annotato, backup di `data/`,
  `git pull --ff-only`, `uv sync`, migrazioni, interfaccia; se un passo fallisce `git reset --hard` al commit
  annotato, `data/` ripristinata dal backup e segnale `data/.aggiornamento-non-riuscito` (avviso nell'app).
  Se riesce, `Invoke-Relaunch` chiude il registro e rilancia `avvia.ps1` (`-Relaunch n`, al massimo 3) così
  passi di avvio e funzioni della versione nuova valgono subito; dentro l'aggiornamento `Fail` della build
  diventa un passo non riuscito, non un'uscita.
- **Accesso:** utente unico con login automatico (`POST /login/auto`). Con l'interruttore «Più utenti» tornano le
  pagine di accesso.
- **Backend:** FastAPI e SQLModel su SQLite in modalità WAL (`core/db.py`), migrazioni in
  `backend/searchjob/alembic/versions`.
- **Frontend:**
  - React 19, Vite e TanStack Router (rotte in `src/routes`, `routeTree.gen.ts` generato);
  - client API generato in `src/client`.
- **AI:**
  - `ai/runner.py` è l'unico punto di uscita verso i provider (`ai/providers/`) e passa ogni testo da
    `privacy.pseudonymize()`;
  - i 21 ruoli, con prompt e skill, sono in `roles/`;
  - nei test i provider sono finti (`backend/tests/fakes/`).
- **Niente rete vera nelle prove:** in pytest la guardia `_no_real_network` (`tests/conftest.py`) fa fallire il
  test che apre una connessione fuori da questo PC; `SOURCES_ONLINE=false` (pytest, `scripts/e2e.sh`) dà alle
  ricerche un client delle fonti senza rete (`jobs/search.py`, `sources_client`), perché EURES e le fonti remote
  sono accese di serie.
- **Dati:** tutto in `data/`, che non si committa mai: database, cassaforte, documenti e log. La cartella si
  sposta con `SEARCHJOB_DATA_DIR` (`core/paths.py`), il database con `DATABASE_URL`.

## Moduli del backend (`backend/searchjob/`)
Ognuno espone un'interfaccia piccola; non si importano gli interni di un altro modulo.

| Modulo | Cosa fa |
|---|---|
| core | configurazione, database, sicurezza, cassaforte; registro del server con utente e richiesta su ogni riga (`core/logs.py`, `core/actor.py`; `ResetActor` li azzera all'ingresso di ogni richiesta) |
| privacy | pseudonimizzazione e ripristino dei dati personali prima del cloud; `privacy/destination.py`: dove può andare ogni dato (`Data`, `route`, righe MRZ tolte); `privacy/identity_fields.py`: `strip_identity`, testo d'identità al cloud senza MRZ né valori dei campi etichettati (cognome, nome, nascita, residenza, numero, codice fiscale); `privacy/consent_tokens.py`: conferme monouso in memoria |
| ai | runner, provider, ruoli, stima dei costi, chiavi; `ai/first_choice.py`: scelta iniziale del provider per Lettore di foto ed Estrattore |
| profiles | profili dell'utente e preferenze; `profiles/quick_read.py` (R7b, C8): nome, email, telefono e patenti letti dal testo del CV senza AI per il primo avvio (`GET /profiles/{id}/quick-read`, mai dai documenti d'identità); `profiles.imports`: archivio LinkedIn e CV Europass (anteprima, scelta, export XML) |
| documents | documenti caricati; `documents/consent.py`: identità o «nel dubbio» riconosciuti sul PC prima di ogni invio, stato `da_confermare` (al cloud solo con la conferma dell'utente, ogni volta); `documents/layout.py` (R7b, F36): parole di una pagina con la posizione (PDF con testo o OCR del PC) e dati del profilo trovati su di essa, calcolati al momento e mai salvati né inviati (`GET /documents/{id}/reading` e `/page-image`) |
| cv | CV su misura, render HTML→PDF, verifica di fedeltà |
| jobs | annunci: fonti, ATS, deduplica, classificazione, scadenze, confronto |
| applications | candidature, registro, solleciti |
| mail | lettura e invio della posta (password per le app) |
| assistant | chat con strumenti in sola lettura, simulazione di colloquio |
| settings | impostazioni globali dell'app |
| maintenance | manutenzione del database: ogni mese backup, `quick_check`, VACUUM e optimize (stato in `data/manutenzione.json`, backup verificati con marcatore `.ok` in `data/backup/*_manutenzione`, ne restano 3; salta se è in corso una ricerca); pulizia dei dati vecchi solo proposta e confermata, con backup verificato prima (`*_pulizia`, ne restano 3); ripristino dell'ultimo backup buono con schema non più nuovo del codice (al riavvio il database sostituito va in `data/backup/*_prima-del-ripristino`; controlli dei file SQLite in `core/dbcheck.py`, condivisi con il ripristino da `.sjbak`) |
| catalog | cataloghi per la selezione rapida |
| monitor | monitor in tempo reale per l'amministratore: eventi chiusi (`extra="forbid"`, niente testo libero salvo nome della fonte e del modello ripuliti), buffer in memoria di 500 voci (`publish`, `step`, `activity`, `since`), letto da `GET /monitor/stream` (SSE, 25 s per collegamento) e `GET /monitor/status`; importa solo `core`. Dal codice osservato `track`/`emit` (evento costruito senza mai sollevare): `ai/runner`, `jobs/sources.fetch_source`, documenti, scoperta di fonti e aziende, link morti, import a mano, ripiego AI, affinità, verifica del collegamento; finestra `/monitor` in `frontend/src/components/Monitor/` (frasi italiane composte lì dai campi chiusi). Fuori: il server MCP e gli script a mano (altri processi); lavori e pianificazioni tramite `core.tasks.set_observer` (`monitor/hooks.py`, `core` non importa `monitor`); errori non gestiti dal middleware `MonitorErrors` |
| quicksearch | ricerca veloce FTS5 su annunci, aziende e contatti |
| affinity | affinità annuncio-profilo calcolata in locale (`model2vec`) |
| actions | controllo delle azioni e indagine sugli esiti mancati |
| agent_errors | errori degli agenti con le regole che li evitano |
| checks | controlli sulla scheda profilo (date, buchi, scadenze) più il Revisore AI |
| classifications | raccordi ISTAT in locale (CC BY 4.0): CP2021↔ISCO-08 e ATECO 2025 fino alla classe, più un abbinamento indicativo ATECO→CCNL; estratti rigenerati da `scripts/raccordi_istat.py` |
| commute | tragitto reale casa-lavoro (OSRM, costi); per il modo «mezzi» `routing.py` chiede il tempo a Transitous con `transit.py` (solo centroidi dei comuni arrotondati, tetti di richieste, cache di 90 giorni, ripiego sulla stima); link alle fonti dove compaiono i minuti |
| companies | candidature spontanee alle aziende vicine |
| jobmap | punti della mappa degli annunci: comuni e aziende con i minuti già in cache, senza rete |
| inquiry | indagine online su chi assume (azienda, agenzia, selezionatore): raccolta, sintesi con fonti verificate in locale, cache di 30 giorni; interfaccia in `frontend/src/components/Jobs/InquiryDialog.tsx` e `Jobs/Inquiry/`, aperta dal dettaglio dell’annuncio |
| connectors | connettori MCP verso servizi esterni |
| contacts | rubrica dei contatti; `crm.py`: legame, «risentirsi ogni N settimane» (in «Da fare oggi»), chi conosco nell'azienda di un annuncio e bozza di segnalazione (fedele, invio solo dall'utente); `linkedin_import.py`: rete LinkedIn da `Connections.csv` (`origin="linkedin"`, nascosta di serie, valida senza recapiti, rimossa in blocco); il nome del contatto entra nei valori noti della chiamata all'AI (`run_role(known_extra=)`) |
| courses | corsi gratuiti e finanziati per le lacune |
| dashboard | panoramica in sola lettura, senza token |
| insights | analisi dei risultati delle candidature |
| notes | appunti, solo locali, mai all'AI |
| notifications | notifiche in app; avvisi del sistema operativo (`system.show`, testo solo in ambiente o argomenti) e del browser; promemoria di colloqui e scadenze (`reminders.py`, una volta l'ora) |
| obligations | obblighi NASpI/ADI e registro delle ricerche; `public_services.py`: servizi pubblici e avvisi normativi da `data/servizi.yaml` (fonte e data), scelti con regione ed età facoltative |
| offers | confronto offerte, trattativa e lettura del contratto (`contract.py`, regole senza AI in `data/contratto_regole.yaml`) |
| plugins | plugin dichiarativi (ruoli, comandi, connettori) |
| updates | controllo delle versioni nuove su GitHub (solo git, nessun dato dell'utente), richiesta di aggiornamento (codice 4) e avviso di aggiornamento non riuscito |
| collaudo | registro del collaudo (solo amministratore): voci versionate in `docs/collaudo/`, esiti e prove in un registro su file **fuori da `data/`** (solo in aggiunta, con blocco; chiave locale `.chiave-carlo` per lo script; una colonna per server: A scrive «capo», B scrive «carlo»); screenshot in WebP (`shots.py`); importa solo `core` |
| api | rotte FastAPI che collegano i moduli all'interfaccia |
| api/mcp_server | server MCP (`python -m searchjob mcp`, stdio) per Claude Desktop: stesse funzioni delle rotte, uscite pseudonimizzate, invii solo con `confirm: true` e il codice del riepilogo; `contatti` di serie senza email, telefono e rete LinkedIn (si danno solo con `con_recapiti`/`rete_linkedin` più `confirm`) |

## Contratti e punti di estensione
Una cosa nuova si aggiunge senza toccare gli interni degli altri moduli; un test di contratto la obbliga a
comportarsi come le altre.
- **Fonte di annunci:** adattatore in `jobs/sources/` (`kind`, `fetch(source, query, *, client) -> list[RawJob]`),
  registrato in `_register_builtin`, `kind` aggiunto a `SourceKind`. In `tests/jobs/test_source_contract.py` un
  `Case` con le fixture: `fetch` con `httpx.MockTransport` → `RawJob` validi; rete giù → fonte «errore», niente
  eccezione. Senza caso (o esenzione scritta con il motivo) il test fallisce.
- **Sito da sitemap + JSON-LD (agenzie):** una voce in `jobs/data/agencies.yaml` (`sitemap`, `annunci`, `vietati`,
  facoltativi `sottomappe`, `luogo`/`luogo_tipo`, `crawl_delay`), nessun codice: l'adattatore `agency` legge solo le
  novità per `lastmod` (data dell'ultima visita legata ai filtri della ricerca), rispetta robots.txt e il suo
  Crawl-delay con un tetto di 60 s per agenzia che conta anche le sitemap, e filtra per mansione e zona dall'indirizzo
  (`jobs/sources/url_place.py`). Prima di aggiungerla: prova con lo User-Agent del progetto e `webpolicy.never_read`.
- **EURES (API pubblica senza chiave, T10, accesa di serie dal 03/12/2026):** `jobs/sources/eures.py` cerca per URI ESCO del mestiere
  (`esco.occupation_uri`, se i file ESCO ci sono) o per parola chiave, per paese (`config.paesi`, di serie `it`) e
  per regione NUTS-2, l'unico livello che l'API filtra; la provincia si controlla qui con la tabella ISTAT
  `jobs/data/nuts3_it.yaml`. Una richiesta ogni 10 s (Crawl-delay di europa.eu), tetto di 60 s, solo novità
  (`publicationPeriod`) dall'ultima visita con gli stessi filtri. Escono solo parole chiave e codici.
- **ATS nuovi e fonti remote (T11):** in `jobs/sources/ats/` otto fornitori in più, letti dalla pagina carriere
  aggiunta dall'utente (riconosciuti da `detect.py` per sottodominio o primo pezzo del percorso): Ashby, Recruitee,
  Workable, Breezy, Pinpoint, Manatal (API pubbliche JSON), Teamtailor (feed RSS), BambooHR (`/careers/list`, non
  documentato: fragile). `ats/common.py` ha luogo e timeout comuni; `sources/pay.py` tiene lo stipendio come RAL
  solo se è in euro e annuo, altrimenti resta in `raw["stipendio"]`. Fonti remote, tutte accese di serie (03/12/2026) e con la
  citazione in `raw["attribution"]`: `jobicy` (API, `geo=italy`, al massimo una lettura l'ora come chiedono i
  termini), `himalayas` (API, `country=IT`, solo la prima pagina perché robots.txt vieta `page=`, niente annunci
  scaduti, link di candidatura invariato), `weworkremotely` (feed RSS ufficiale, solo annunci aperti al mondo o
  all'Europa), `hn_hiring` (API Algolia di HN: il filone «Who is hiring?» del mese, intestazione letta con regole,
  senza AI). SmartRecruiters: il robots.txt dell'API vieta i bot tranne LinkedInBot (nota nel file).
- **Provider AI:** classe in `ai/providers/` con `name`, `is_local`, `complete`, `list_models` (interfaccia
  `Provider` in `base.py`; HTTP con `send()` e `readable()`, errori con `error_from_status`), costruita in
  `ai/runner.py` (`build_provider`). In `tests/ai/test_provider_contract.py` uno `Spec` con la risposta valida: lo
  stesso controllo di 401/403/429/5xx/400, rete giù e risposta illeggibile → `ProviderError` del tipo giusto.
- **Modelli specializzati:** `ai/providers/nuextract.py` avvolge il provider Ollama e cambia formato solo per i
  modelli NuExtract (template dallo schema, istruzioni da `roles/<ruolo>/skills/nuextract.md`, limiti dello schema
  applicati alla risposta). `roles:` in `catalog/models.yaml` limita un modello ai ruoli che sa fare.
- **Predefinito installato (N1, 05/12/2026):** `ai/preferred.py` mette NuExtract in testa per l'Estrattore (catena
  «auto», consigliato in Impostazioni → AI, scelta iniziale, esito della «Verifica») solo se l'ultima verifica di un
  collegamento Ollama lo ha elencato; dopo una scelta fissa è la prima riserva. Con tetto 0 del modello locale il
  predefinito (e gli altri locali) si saltano se c'è un modello non locale (`no_default_local`).
- **Estrattore con NuExtract (E3a, 04/12/2026):** `jobs/sources/extract_ai.py` chiede a `runner.first_model` chi legge
  per primo. Con NuExtract sul PC il testo si spezza in finestre (`jobs/sources/windows.py`: 8.000 token stimati a 3,5
  caratteri, sovrapposizione 10%, al massimo 3 finestre per pagina) mandate solo ai modelli locali
  (`run_role(local_models_only=True)`, ragione tecnica: un test AST vieta ogni altro chiamante), con
  `previous_output` dalla seconda; i doppioni si uniscono con le chiavi di `dedup`. Se nessun modello locale risponde,
  una sola lettura come prima (12.000 caratteri, catena normale). La scelta per sito «Leggi con l'AI invece della
  ricetta» (`config["modello_locale"]`, costante `recipe_page.AI_READING`; `PATCH /sources/{id}` con `ai_reading`) usa
  il provider scelto per l'Estrattore; finché la scelta iniziale manca (`runner.still_local`) resta sul PC. Tetto per giro e per profilo in `jobs/limits.py` (`local_pages_per_run`, di serie 10, `search_round`):
  `local_turn` lo controlla prima di scaricare la pagina, conta solo una pagina letta davvero dal modello locale, e oltre
  il tetto `SourceDeferred` lascia la fonte al giro dopo senza errore né data di visita; le fonti si leggono dalla meno
  recente e il rinvio finisce nelle note del giro (`SearchRun.notes`). Misure reali (20 pagine, 04/12/2026):
  `docs/prove/2026-12-04-estrazione-locale.md`.
- **Lettura col browser (J2, 04/12/2026):** un solo punto, `jobs/render.py` (`render_page` → `Rendered(html,
  json_responses, status, reason, state)`, `read_page` per i lettori). Portali esclusi, robots.txt prima di aprire
  Chromium e a ogni passo della navigazione (i redirect si seguono uno alla volta con `guard_requests(on_redirect=...)`,
  perché `page.route` vede solo il primo indirizzo), ritmo per dominio di `jsonld.limiter`, media bloccati, tetti di
  byte prima di `body()`, 45 s per pagina, `antibot` sulla pagina resa, user agent del progetto. Le risposte JSON (GET e
  POST) si leggono nella sessione; con lo stato JavaScript (`page.evaluate`) e il JSON incorporato
  (`jobs/embedded_json.py`: `__NEXT_DATA__`, `ng-state`, flight data, `__NUXT_DATA__`) danno annunci senza AI
  (`render.jobs`, campi di `public_endpoint`). Un oggetto JSON diventa annuncio solo con titolo plausibile, link o id e
  un indizio d'annuncio (`jobs/json_jobs.py`), e solo da risposte dello stesso sito, di un ATS noto o di un servizio
  di ricerca noto con la chiave della pagina (`jobs/domains.py`: dominio registrabile, hosting condiviso, ATS
  condivisi con `detect.py`): niente annunci dai JSON dei banner dei cookie (J7-bis, errore 635). I due moduli sono
  foglie e ogni modulo di `jobs/` si importa da solo (`tests/jobs/test_import_alone.py`). Ci passano sempre le fonti con `serve_js` nella `Source.config` (scritto
  da `find_sources._propose`) o con ricetta `render = "browser"`: `recipe_page`, `jsonld`, il ripiego e
  l'apprendimento. Tetto `rendered_pages_per_run` (di serie 10) nel giro di `limits.search_round`, come quello del
  modello locale. Le locandine di una pagina uguale al giro prima (`extract_ai.source_postings`, impronta in
  `Source.config["impronta_locandine"]`) non si rileggono.
- **Formati, widget, allegati e dati grezzi (J3–J6, piano JS chiuso il 05/12/2026):** `manual.fetch_document` /
  `read_document` scelgono il lettore per firma (`documents/readers/filetype.py`) e tipo; fogli in
  `documents/readers/sheets.py` (da xlsx2csv, ODS con tetto); PDF oltre 30 pagine o risposte troppo grandi rifiutati.
  `jobs/antibot.py` (firme di Crawl4AI e Crawlee) ferma le pagine protette, mai stealth. `jobs/classify.py` e
  `ats/detect.py` riconoscono anche widget e iframe ATS; adattatori `ats/factorial.py` e `ats/join.py` (GraphQL di sola
  lettura). `jobs/feeds.py` (RSS/Atom dichiarati nella pagina) e `jobs/sitemap.py` (da Crawlee: XML, testo, gzip con
  tetti, entità rifiutate) dentro `jsonld` e `agency`; «carica altri» e scorrimento in `render_page` (10 passi).
  Allegati: `documents/attachments.py` trova i link, `documents/filecheck.py` (oletools, pdfid, ODF, RTF, zip-bomb)
  controlla il file prima di `ingest.ingest_upload`, `Document.job_id` (0100); rotte `api/routes/job_attachments.py`
  («Cerca allegati», «Salva nei documenti»). Dati grezzi: `jobs/rawdata.py` (`RawRun` passato dai lettori a
  `render.read_page`, JSON nostro in `data/grezzi/<id fonte>/`, ultimo giro, 7 giorni, contatti tolti, HAR dal JSON),
  rotte `api/routes/sources_raw.py` solo per il proprietario del profilo. «Letto con» (`read_with` in `Job.data`) e
  «Allegati» in `jobs/export.py`. Misure reali: `docs/ottimizzazione/js-formati.md`.
- **Connettore:** voce in `catalog/connectors.yaml` (schema in `catalog/connectors.py`), verificata da
  `tests/catalog/test_connectors_library.py`; segreti solo nella cassaforte.
- **Aziende italiane per ATS (fonti-mappa F2, 05/12/2026):** `scripts/stapply_aziende.py`, lanciato a mano, scrive
  `catalog/aziende_ats.yaml` (si committa) dal dataset Stapply (CC0;
  `--si` salta la conferma; per Manatal le aziende assenti dall'elenco del dataset si ricavano dagli annunci). `jobs/sources/ats/companies.search` lo legge e
  `GET /sources/ats-companies?q=` propone l'indirizzo in «Aggiungi a mano»; nessuna fonte aggiunta in automatico.
- **Elenco delle fonti dell'utente (E1, 03/12/2026):** `catalog/user_sites.yaml` (nome, indirizzo o null, categoria,
  `esito`, `verificato_il` e, facoltativi, `motivo` e `pagina`: la sezione lavoro letta, se non è la home), letto con
  `catalog.user_sites()`. `scripts/classifica_fonti.py` lo classifica senza AI con `jobs/site_survey.py`: robots.txt e
  ritmo per dominio di `manual.fetch_response`, sezione lavoro dalla home sui siti generici, poi
  `classify.classify_site`; esiti solo di `classify.Kind`, adattatori nel rapporto `docs/fonti/`.
  In Annunci › Fonti la scheda «Dal tuo elenco» (E3b) legge `GET /profiles/{id}/sources/user-sites` (sola lettura, con
  `source_status` se il dominio è già tra le fonti del profilo) e attiva i selezionati con le rotte esistenti:
  `sources/manual` su `pagina` o sulla home (classifica di nuovo e crea la proposta), poi `sources/activate` per le
  classi senza AI; solo `attiva` conta come attivata, i siti `layout` restano tra le proposte («Impara» chiede il costo). Sulle fonti `recipe_page` l'interruttore «Leggi con
  il modello locale», nei Limiti il tetto `local_pages_per_run`, sotto il riepilogo della ricerca le `notes` del giro;
  in Impostazioni › AI › «Modello locale» la guida con i due comandi `ollama` e lo stato letto dalla «Verifica».
- **Carriera (T14):** API `api/routes/career.py`. I ruoli vicini (`jobs/related_roles.py`) si calcolano in locale
  dalle relazioni ESCO mestiere-competenza (`esco.load_relations`, file facoltativi in `data/esco/`), senza AI;
  la revisione di LinkedIn (`profiles/linkedin_review.py`, ruolo `revisore_linkedin`) toglie ogni parte che la
  verifica di fedeltà boccia.
- **Dati ESCO dall'app (T3b):** `jobs/esco_fetch.py` legge l'API pubblica ESCO a pagine con `selectedVersion` fisso
  (pausa, mestieri 3 alla volta con un freno comune su 429 e `Retry-After`, riprova con attesa crescente);
  `jobs/esco_install.py` (task `esco.scarica` nella corsia `downloads`, esposto da `jobs/service.py`, rotte
  `GET /esco/status` e `POST /esco/download` in `affinity/api.py`) tiene le pagine in `data/esco/.scaricamento/` per
  riprendere (anche da solo dopo un errore temporaneo), verifica i conti e sostituisce i tre CSV tutti insieme; ogni
  90 giorni prova la versione successiva. La corsia `downloads` (anche il modello di affinità) non ferma ricerca e CV.
  Interfaccia: `components/Common/EscoDownload.tsx` nelle Competenze richieste e nella riga Eurostat dell'offerta.
  Lo zip manuale (`scripts/esco_download.py`) resta come alternativa.
- **Ruolo AI:** cartella `roles/<ruolo>/` copiata da `roles/_template/` (`role.yaml`, `system.md`, eventuali `skills/`),
  chiamata con `ai.runner.run_role`; `tests/ai/test_role_labels.py` vuole etichetta e gruppo in italiano.
- **Confini tra moduli:** ogni modulo espone i nomi usati dagli altri nel suo `__init__.py` (già fatto per
  `profiles`, `cv`, `privacy`); pubblici anche `models`, `service`, `api`, `schemas` e `ai.runner`.
  `tests/test_boundaries.py` conta gli import di file interni di un altro modulo: non possono superare il numero
  in `backend/confini-base.txt` e, quando scendono, la base si abbassa.
- **Admin a linguette (R10(b)):** `/admin` ha Utenti (amministratore con `multi_user`) ed Errori (tutti); `/errori`
  rinvia a `/admin?tab=errori` tenendo `azione`. Pannelli in `components/Admin/` e `components/AgentErrors/`.
- **Agenzie per azienda (R10(a)):** tabella `agency_enrollment` (iscrizione, referente, richiamo) legata a profilo e
  azienda; panoramica con `GET .../companies/overview`.
- **Grafica:** i colori stanno solo in `frontend/src/styles/tokens.css` (`scripts/design/colori.mjs` in `check.sh`);
  `scripts/design/confronta.mjs` misura la differenza di ogni pagina dal prototipo (solo indicatore).
- **«Da solo» (R10(a), decisione del capo del 07/12/2026: invio diretto):** `applications/auto_apply.py`, accodato
  da `jobs/search.py` dopo ogni ricerca riuscita solo se `auto_apply` è acceso (spento di serie; voto minimo 8 e tetto
  3 al giorno obbligatori). Per ogni annuncio sopra il voto prepara con `quick_apply` (fedeltà, pseudonimizzazione,
  tetto della spesa AI, truffa e documento d'identità fermano la candidatura in «Conferma» con il motivo) e subito
  invia quell'anteprima con `send_preview`; mai un documento d'identità in allegato. Una passata alla volta
  (`_lock`), un solo segno `preparata_da_solo` per candidatura (conta nel tetto del giorno).
- **Invio di una candidatura (dal 05/12/2026, collaudo C0c):** «Candidatura veloce» (`applications/quick_apply.py`)
  prepara soltanto: salva l'anteprima (destinatario, oggetto, testo, allegati) come evento `anteprima_invio`
  (`applications/preview.py`) e mette la candidatura in `anteprima`. L'unico passo che invia è «Conferma»,
  `POST /applications/{id}/send` con l'id di quell'anteprima (`applications/send.py`): invia proprio il materiale
  salvato, una volta sola; se non parte (cassaforte, account, tetto del giorno, posta) torna in `anteprima` col
  motivo. Vale per l'email e per il modulo in «manuale» (i file restano cifrati come `file_approvati`, il browser
  parte solo dopo); «approvazione» compila e aspetta come prima; il server MCP invia il materiale confermato col
  codice (`send_prepared`); le spontanee in modalità C restano automatiche. Nell'interfaccia (C0d) ogni pulsante
  «Candidatura veloce» usa `components/Applications/useQuickApply.tsx`: la finestra `SendPreviewDialog` («Confermi
  l'invio?») si apre subito con l'attesa; l'API aggiunge all'anteprima gli allegati con ruolo e tipo
  (`preview.files`) e, per il modulo, i dati del profilo che si compilano (`forms/fields.py::preview_values`).
- **Invio automatico avanzato (contratti, tappa C0 del 07/12/2026):** tipi e firme che le tappe I1–I11 riempiono
  (spec `2026-12-07-invio-automatico-avanzato.md`): cancello `applications/gate.py` (`pre`, `final`,
  `GateVerdict` con `needs_confirmation` e `code`, `may_send`, `Filled` con `ref`, `BeforeSubmit` → `stops.Block`, `SendLimits`, `REQUIRED_PIECES`,
  `auto_send_enabled`), canale `applications/channel.py`, esito `forms/outcome.py`, riesecuzione `forms/replay.py`
  (ricetta tipizzata con il Protocol `RecipeLike`), widget `forms/widgets.py`, schema del mappatore
  `forms/mapping.py`, `resolve` in `profiles/answers.py`, `provenance` in `cv/fidelity.py`, aziende preferite in
  `companies/preferred.py`, fermate con codice `applications/stops.py` (`STOP_CODES`, `stop`, per «Andamento»). I pezzi sono tutti registrati (I11): `auto_send_enabled` è vero solo con «Da solo» acceso, spento di
  serie, e vale solo per i profili dell'amministratore (`gate.auto_send_for`). Test di
  contratto in `tests/applications/test_invio_contratti.py`.
- **Banca delle risposte (I7):** `resolve` (profilo, formulazione esatta, alias confermato; somiglianza solo senza
  `auto`), alias in `answer_alias` (`confirm_alias`, `suggest_alias`), risposte aperte di motivazione dalla lettera
  verificata in `applications/letter.py::open_answer`. L'aggancio al modulo è nella
  riesecuzione e in `forms/agent._fill`; gli alias si confermano nell'interfaccia (I10). Il `ref` della banca è `answer:<id>`: `profiles.answer_origin` lo legge per il cancello (I2).
- **Cancello `pre` e limiti (tappa I1a):** `_send_due` esce subito con `[]` se `gate.auto_send_enabled()` è spento
  o fuori dalle ore permesse (`gate.in_hours`, feriali 8–19, ora di Roma); il
  periodico `poll_send_due` riaccoda ogni ora. Limiti da un solo punto, `gate.limits_for`. Prima di `quick_apply`
  `gate.before_prepare` (solo letture: identità chiesta, truffa, azienda esclusa o già occupata) salta l'annuncio
  senza segno nel tetto e senza token. `gate.pre` fa le letture
  (documento d'identità chiesto o allegato, truffa, azienda esclusa con `companies.excluded(job_applications=False)`,
  annuncio senza azienda, link vivo), poi la conferma per le preferite, poi il claim: `applications/claims.py`,
  tabella `send_claim` (migrazione 0116) presa con `BEGIN IMMEDIATE` e indice unico parziale su `(profile_id,
  company_norm)` con `active`; l'azienda resta occupata 30 giorni da un claim, da una candidatura in corso o inviata
  (nome simile o stessa impronta dell'annuncio). Un invio che non parte libera il claim (`release`); `pace_wait` dà
  il ritmo per sito (lo usa il modulo da I4b). «Da solo» prende sempre l'anteprima (`quick_apply(auto=True)`).
  Limiti di serie del clic manuale: 3 al giorno (contano solo gli invii di SearchJob, non quelli fatti fuori né gli
  stati corretti a mano) e minimo 75 (solo sugli annunci valutati). Impostazioni › Candidature › «Da solo» mostra «Invio
  automatico non ancora disponibile» (`GET /settings/app/auto-send`).
- **Canale ed email incerta (tappa I3):** in «Da solo» `quick_apply` chiede il canale a `channel.choose_channel` prima di
  spendere token: il canale dell'annuncio vince (modulo, email); il referente solo con il legame esplicito
  `JobContact.person_email` (migrazione 0127; email subito dopo il nome o indirizzo che è il nome, `jobs/contacts.py`),
  con il saluto «Gentile <nome>» scritto in locale; «a mano» (`channel.by_hand` → `stops.Block`) per interruttore
  spento, annuncio senza canale e siti di `jobs.apply_by_hand` (sezione `a_mano` di `blocked_portals.yaml`: SSO e ATS
  con account, più portali spenti, vietati o chiusi). `mailer.SmtpMailer` distingue il rifiuto del server (errore
  SMTP: non è partita) dalla connessione persa dopo il DATA (`DeliveryUncertain`): `deliver_email` tiene il segno
  `invio_in_corso` e ferma con `stop("esito_incerto")`; dopo il 250 un QUIT perso non conta. Al primo contatto
  (storico della rubrica) l'email di «Da solo» porta la riga dell'informativa (`applications/privacy_note.py`, testo
  «da confermare»).
- **Selezionatore e `gate.final` (tappa I1b):** dopo le letture e i pezzi, `gate.pre` guarda la lettera
  dell'anteprima senza firma né saluto (`selector.split_signature`, `without_greeting`): fatti con la voce citata
  (I2: il Copywriter scrive `[[work[0]]]` dopo ogni frase con un fatto, `write_letter` toglie i segni e tiene le
  frasi citate in `Letter.cited` → `Preview.cited`; `cv.provenance(sheet, cv.align(testo, cited), final_check.ad_words(job))`
  cerca nomi, numeri, date, ruoli e competenze solo nella voce citata), frasi fatte e frasi dell'AI senza token
  (`selector.cliches`, da ApplyPilot), poi il ruolo `roles/selezionatore/` (`selector.judge`, `data=PERSONAL_TEXT`;
  voto < 7 o `blocca`). Con un codice di `gate.REWRITE` (`selezionatore`, `fedelta`) `send_due` rifà la lettera una
  volta (`selector.rewrite` → `write_letter(fixes=…)`,
  per il modulo anche il PDF con `forms/run.replace_letter`), poi richiama `pre`. Il modulo passa a
  `before_submit(filled)` i campi scritti con la provenienza (`FillPlan.origins` → `gate.Filled`); `run_form` chiama
  `gate.final(auto=…)` (`auto` dal task, `send.is_auto`) e segna `invio_in_corso` solo dopo il sì; un `Block` ferma
  senza clic con `stops.stop`. I controlli sono in `applications/final_check.py`: somiglianza o `ref` vuoto in «Da
  solo» → fermata; campi del profilo confrontati in locale (`applications/redact.py`, segnaposti `<TIPO:ok|diverso>`,
  diverso → fermata senza AI); risposte dalla lettera con provenienza e filtro dell'AI; al Selezionatore solo
  segnaposti e testo libero filtrato per tipo (`redact.redact`: date, URL, importi, CAP, codici, indirizzo e città).
- **Riesecuzione e idempotenza (tappa I4b):** `run_form` in «Da solo» controlla prima `_submit_started` (eventi
  `invio_in_corso` o `percorso_avviato` dopo l'ultimo `in_compilazione`: mai una corsa nuova), poi il ritmo per sito
  (`claims.pace_wait`, il task si rimanda con `tasks.submit(delay=)` prima di preparare e di aprire il browser), poi
  la ricetta dell'azienda (`forms/recipe.current`) solo con `gate.auto_send_enabled()`: `open_and_replay` →
  `replay(on_advance=)` scrive `percorso_avviato` prima di ogni «Avanti» con `commits_on_advance`, dopo il sì di
  `gate.final` sui campi scritti fin lì (`before_advance`, anche in `fill_form`; il rinvio per il ritmo porta un
  gettone `turn`, così vale un solo task); scritture fuori dal sito o da analytics sono dubbie, e il registro
  delle richieste (`forms/network.RequestLog`) libera un passo (`commits_on_advance=False`) solo dopo due corse
  `confermata` consecutive con tutti i segnali (`quiet_steps`, `record_confirmed`; un esito diverso:
  `record_uncertain`). Un fallimento prima di un passo prudente porta la ricetta a `da_reimparare`; dopo, l'esito
  è `esito_incerto`. Il modulo finito senza invio libera il claim; `application.form` ha un solo tentativo
  (`tasks.register(max_attempts=1)`); `quick_apply._maybe_sent` conta anche `percorso_avviato`. Senza ricetta ogni «Avanti» di `fill_form` può registrare la candidatura:
  con l'invio lascia `percorso_avviato` dopo il sì del cancello (`run.agent_advance`), e l'anteprima (`submit=False`)
  si ferma prima del primo «Avanti» (`agent.MORE_STEPS`), perché la conferma ricompila da capo e lo cliccherebbe di nuovo.
- **Deriva e mappatore (tappa I5):** `replay(on_step=)` passa la struttura di ogni passo prima di compilarlo
  (`forms/relearn.capture`). Dopo un passo fallito, solo senza clic finale e senza `percorso_avviato`, a browser chiuso
  `relearn.adapt` ripara il passo senza AI o, per i soli campi che regole e ricetta di base non conoscono, chiede al
  ruolo `mappatore_campi` (solo etichette ripulite). La versione nuova si riesegue da capo una volta; con campi
  collegati dall'AI aspetta il capo (`recipe.pending_mapping`, `confirm_mapping`). Stessa firma dei campi dopo
  «Avanti»: pagina ferma, non si impara.
- **Prima ricetta (tappa I5b):** `fill_form(on_step=)` passa la struttura di ogni passo prima di compilarlo
  (`run.open_and_fill(seen=)`, con `relearn.capture`). Dopo un invio confermato dalla pagina (`evidence.page`, I8), `forms/first_recipe`
  salva la ricetta `nuova` dell'azienda (solo se non ne ha una o se è `da_reimparare`): impronta con gli stessi valori
  noti di `replay`, nessun valore del profilo né dei testi scritti (se uno compare nella struttura non si salva).
- **Esito dell'invio (tappa I8):** `forms/outcome.py` con `verdict` a tre segnali, `page_signal` e `RequestWatch` (la
  prima POST/PUT d'invio allo stesso sito o all'ATS, analytics esclusi) e `wait_signals` (dopo il clic, fino a 15 s;
  visto un segnale, l'altro ancora per 1 s); `forms/captcha.py::detect`, usato da `forms/agent._blocker` prima e
  dopo il clic, ferma solo una sfida a vista (mai risolve). `fill_form` e `replay` cliccano «Invia» una volta dentro
  `RequestWatch`: `FormResult.clicked`/`ReplayResult.submitted` dicono «clic fatto» e `evidence` porta i segnali (mai
  «inviata» dal solo testo). `run_form` salva il verdetto con `applications/sent_outcome.record` nel campo
  `Application.outcome` (migrazione 0131: `confermata`, `in_attesa`, `incerto`; vuoto = non tracciato); il periodico
  `poll_outcomes` (ogni 5 minuti) decide le `in_attesa`: risposta dell'azienda dopo il clic → `confermata`, 30 minuti
  senza → `incerto`. `incerto` avvisa («Invio da verificare») e `blocks_auto` ferma ogni nuovo invio automatico di
  quella candidatura (`gate.pre`, `gate.final`, `run_form` prima del browser). Una sfida aperta dal clic, un crash
  dopo `invio_in_corso` e ogni `stops.stop(…, "esito_incerto", …)` (anche il canale email di I3) segnano `incerto`.
  Il pezzo `outcome` non è registrato (lo fa I11).
- **Andamento (funzioni T10a e T10b):** `insights/report.py` (numeri, in locale), `insights/compare.py` (14 giorni
  contro 14, avviso `andamento`), `insights/advice.py` (consigli a regole, soglie in `insights/data/soglie.yaml`;
  all'AI solo `funnel`, `groups`, `consigli`; RAL, competenze e concorsi riempiti sul PC). Rotte
  `/profiles/{id}/andamento` e `/andamento/testo` (solo al clic); scheda in `/statistiche`.
- **Apprendimento ed esportazione (tappa I9):** `insights/learning.tune_min_vote` (dal periodico di «Da solo») sposta il
  voto minimo di 1, tra 7 e 9, dopo 30 esiti chiusi successivi all'ultimo cambio, con il motivo nel registro
  (`setting_change.reason`, migrazione 0132); il tetto resta al massimo 5. Esperimenti: 30 invii per variante (tetto
  60), colonne del CV e varianti anche nel ramo modulo. `applications/followup.py`: sollecito unico, solo per il
  canale email, mai a chi è escluso o ha chiesto di non essere contattato; da solo dopo 7 giorni lavorativi con
  `auto_send_enabled()`. Esportazione: `GET /profiles/{id}/applications/export` (`applications/export.py`).
- **Aziende preferite (tappa I1c):** tabella `company_preferred` (migrazione 0128), `companies/preferred.py`
  (`preferred`, `add`, `listed`, `remove`; nome riconosciuto come in `excluded`, che viene prima), API
  `/profiles/{id}/companies/preferred`. In «Da solo» `gate.pre` chiede la conferma: l'anteprima resta, notifica
  «pronta», fuori dal tetto del giorno; `gate.final(auto=True)` ricontrolla prima del clic sul modulo. Le spontanee
  accodate da sole (modalità C) tornano bozze al momento dell'invio; `Outreach.confirmed` segna quelle approvate dal
  capo. I solleciti partono solo dal suo clic.
- **Strumento MCP:** funzione in `api/mcp_server/{read,write,send}_tools.py` che riceve la sessione e restituisce
  `(profilo, dati)`, registrata in `TOOLS` di `server.py` con il tipo (`lettura`, `modifica`, `invio`) che ne fissa
  le annotazioni; il server maschera ogni uscita con `privacy.pseudonymize()` (errori compresi: senza profilo noto,
  con i valori di tutti i profili) e traduce le eccezioni in messaggi italiani distinti (`error_text`). Gli strumenti
  `invio` hanno `confirm: bool = False` e `codice_conferma: str | None = None`: la prima chiamata dà il riepilogo
  (azienda, dominio del destinatario, lettera e CV già preparati) e un codice monouso di 10 minuti legato a invio e
  contenuto (`codes.py`, in memoria); si invia solo con `confirm: true` più quel codice, proprio il materiale
  mostrato (`applications.service.send_prepared`). L'impronta copre annuncio, rischi, scheda del profilo e
  impostazioni che entrano in CV e lettera: se cambiano, il codice non vale più. Se l'invio fallisce, il codice è
  consumato ma il materiale resta per il riepilogo successivo (niente PDF rigenerati). **Limite:** il codice ferma
  un `confirm` alla cieca, non un client AI compromesso da un'iniezione, che può chiedere il riepilogo e poi
  confermare da sé; la barriera resta l'approvazione dello strumento nel client e il riepilogo mostrato
  all'utente (le istruzioni del server chiedono di aspettare il suo «sì»). Mai rischi accettati o documenti
  d'identità; i testi esterni (anche lettera, bozza, motivi ed errori) passano da `sanitize_external` e i segnali
  arrivano come `avvisi`.
  `tests/mcp_server/test_mcp_contract.py` controlla nomi, annotazioni, conferma e che il pacchetto importi solo
  interfacce pubbliche.
- **Librerie copiate nel frontend:** `frontend/src/vendor/<libreria>/` con LICENSE e SOURCE.md (origine, versione,
  integrità, modifiche), esclusa da Biome; tipi minimi scritti a mano accanto. Oggi Leaflet 1.9.4 (BSD-2) e
  Leaflet.markercluster 2.0.0 (MIT: gruppi di punti vicini sotto lo zoom 10), caricate a richiesta dalla vista
  «Mappa» degli Annunci.
- **Finestra del collaudo (06/12/2026):** rotte amministratore `/collaudo` (`api/routes/collaudo.py`: voci, esiti,
  screenshot, giri, flusso SSE e `GET /collaudo/stato` con la chiave locale per lo script); pagina `/collaudo` in
  `frontend/src/components/Collaudo/`, aperta con `window.open` come il Monitor, con le righe del Monitor per ogni prova;
  `scripts/collaudo.py` (sessione di Carlo: `giro-nuovo`, `inizia`, `esito`, `stato`, `copia`, `pubblica`) non importa
  `searchjob`; il registro sta fuori da `data/`. Prova: `docs/prove/finestra-collaudo/`.
- **Missioni del collaudo (08/12/2026):** `docs/collaudo/missioni.json` generato da `scripts/collaudo_missioni.py`
  (id stabili della guida); rotte `GET /collaudo/missioni`, `POST /collaudo/verdetti`, `POST /collaudo/pr`,
  `GET /collaudo/git`; il flusso SSE manda `cambiato` (`cosa` e `versione`, mai testo) per voci, missioni, verdetti,
  PR e git. Stati e gruppi in `collaudo/states.py`, vista unita del giro in `collaudo/view.py`.
- **Client TypeScript:** generato da `scripts/client.sh` dall'OpenAPI del backend; `prepr.sh` lo rigenera
  (`--verifica`) e si ferma se differisce da quello committato.


## Voci per file

#### `./`

- `Avvia SearchJob.bat` — Doppio clic per avviare SearchJob su Windows: lancia `scripts/windows/avvia.ps1`.
- `Ferma SearchJob.bat` — Doppio clic per spegnere SearchJob in modo pulito: lancia `scripts/windows/ferma.ps1`.

#### `backend/`

- `backend/alembic.ini` — Configurazione di Alembic: cartella delle migrazioni e registro.
- `backend/pyproject.toml` — Pacchetto Python del backend: dipendenze, versione di Python, configurazione di ruff e mypy.
- `backend/uv.lock` — Versioni esatte delle dipendenze del backend (uv); si aggiorna con `uv lock`, mai a mano.

#### `backend/searchjob/`

- `backend/searchjob/__init__.py` — Interfaccia pubblica del modulo: i nomi che gli altri moduli possono usare.
- `backend/searchjob/__main__.py` — Riga di comando: `python -m searchjob mcp` avvia il server MCP su stdio (per Claude Desktop e simili).
- `backend/searchjob/crud.py` — Operazioni di base sugli utenti: crea, aggiorna, cerca per email, autentica.
- `backend/searchjob/initial_data.py` — Crea l'utente iniziale dal file `.env` al primo avvio.
- `backend/searchjob/main.py` — Applicazione FastAPI: monta le rotte, il frontend compilato, il registro del server, l'avvio e la chiusura (attività pianificate, manutenzione, aggiornamenti).
- `backend/searchjob/models.py` — Tabella degli utenti (`User`) e modelli semplici condivisi dalle rotte (messaggio, token).
- `backend/searchjob/utils.py` — Email di sistema: invio, modelli HTML (nuovo account, reimpostazione password, prova) e token di reimpostazione.

#### `backend/searchjob/actions/`

- `backend/searchjob/actions/__init__.py` — Controllo di ogni azione dell'utente e indagine dell'Assistente sugli esiti mancati.
- `backend/searchjob/actions/investigate.py` — «Indaga»: l'Assistente (ruolo Indagatore) spiega un'azione non riuscita e propone la soluzione.
- `backend/searchjob/actions/models.py` — Registro delle azioni
- `backend/searchjob/actions/service.py` — Registro delle azioni e controlli d'esito.

#### `backend/searchjob/affinity/`

- `backend/searchjob/affinity/__init__.py` — Affinità in locale: vettori calcolati sul PC, nessun testo verso l'esterno.
- `backend/searchjob/affinity/api.py` — API dell'affinità in locale
- `backend/searchjob/affinity/model.py` — Modello locale `potion-multilingual-128M` (model2vec)
- `backend/searchjob/affinity/models.py` — Vettori dell'affinità
- `backend/searchjob/affinity/service.py` — Affinità in locale: vettori di annunci e profilo calcolati sul PC (model2vec), somiglianza del coseno con numpy.

#### `backend/searchjob/agent_errors/`

- `backend/searchjob/agent_errors/__init__.py` — Errori degli agenti AI e di sviluppo, con le regole che li evitano.
- `backend/searchjob/agent_errors/api.py` — API della pagina Errori.
- `backend/searchjob/agent_errors/devlog.py` — Errori di sviluppo da `docs/ottimizzazione/errori.md`
- `backend/searchjob/agent_errors/models.py` — Errori degli agenti AI e regole apprese.
- `backend/searchjob/agent_errors/rules.py` — Protezioni sul testo delle regole apprese e sezione aggiunta in fondo alle istruzioni.
- `backend/searchjob/agent_errors/service.py` — Interfaccia pubblica degli errori degli agenti

#### `backend/searchjob/agent_errors/data/`

- `backend/searchjob/**/data/*.yaml` — Dati dichiarativi del modulo (regole, elenchi, tabelle di riferimento) letti all'avvio; nessun codice.

#### `backend/searchjob/ai/`

- `backend/searchjob/ai/__init__.py` — Interfaccia pubblica del modulo: i nomi che gli altri moduli possono usare.
- `backend/searchjob/ai/catalog.py` — Catalogo dei modelli (catalog/models.yaml).
- `backend/searchjob/ai/configs.py` — Configurazioni con nome dei ruoli
- `backend/searchjob/ai/estimate.py` — Stima del costo di un pulsante AI prima del clic (lavori rimandati R2).
- `backend/searchjob/ai/first_choice.py` — Scelta iniziale del provider per le funzioni oggi solo locali.
- `backend/searchjob/ai/first_choice_view.py` — Cosa si mostra per la scelta iniziale
- `backend/searchjob/ai/jsonutil.py` — Estrazione robusta di un oggetto JSON dalla risposta di un modello.
- `backend/searchjob/ai/keycheck.py` — Verifica di una chiave AI
- `backend/searchjob/ai/models.py` — Tabelle dell'AI: collegamenti ai provider, modello scelto per ruolo, configurazioni con nome, impostazioni e registro delle chiamate con i costi.
- `backend/searchjob/ai/preferred.py` — Modello predefinito di un ruolo quando è davvero installato.
- `backend/searchjob/ai/recommend.py` — Raccomandazione del modello per un ruolo, tra quelli dei provider collegati.
- `backend/searchjob/ai/reserve.py` — Riserva quando il modello scelto per un ruolo non è disponibile.
- `backend/searchjob/ai/role_status.py` — Avvisi non bloccanti sul modello scelto per un ruolo.
- `backend/searchjob/ai/roles.py` — Ruoli AI: pacchetti in roles/<nome>/ (role.yaml, system.md, skills/*.md).
- `backend/searchjob/ai/runner.py` — Esegue un ruolo AI: scelta del modello, pseudonimizzazione, validazione, fallback, costi.
- `backend/searchjob/ai/subscription.py` — Provider di tipo «abbonamento».

#### `backend/searchjob/ai/providers/`

- `backend/searchjob/ai/providers/__init__.py` — Interfaccia pubblica del modulo: i nomi che gli altri moduli possono usare.
- `backend/searchjob/ai/providers/anthropic.py` — Provider Anthropic (API Messages) via httpx, senza SDK.
- `backend/searchjob/ai/providers/base.py` — Interfaccia comune dei provider AI.
- `backend/searchjob/ai/providers/claude_cli.py` — Provider «abbonamento» Claude
- `backend/searchjob/ai/providers/nuextract.py` — NuExtract (NuMind, Apache-2.0) su Ollama
- `backend/searchjob/ai/providers/openai_compat.py` — Provider compatibili con l'API OpenAI
- `backend/searchjob/ai/providers/schema_strict.py` — Schema per gli structured outputs di Anthropic (`output_config.format`)

#### `backend/searchjob/alembic/`

- `backend/searchjob/alembic/README` — Nota di Alembic sulla configurazione a database unico.
- `backend/searchjob/alembic/env.py` — Ambiente di Alembic: collega le migrazioni al database dell'app.
- `backend/searchjob/alembic/script.py.mako` — Modello da cui Alembic scrive una migrazione nuova.

#### `backend/searchjob/alembic/versions/`

- `backend/searchjob/alembic/versions/.keep` — Segnaposto che tiene la cartella delle migrazioni nel repo.
- `backend/searchjob/alembic/versions/*.py` — Migrazioni del database (Alembic), numerate in ordine: ognuna porta lo schema al passo successivo e sa tornare indietro. Si aggiungono con `scripts/mig.sh`; mai modificare una già applicata.

#### `backend/searchjob/api/`

- `backend/searchjob/api/__init__.py` — Interfaccia pubblica del modulo: i nomi che gli altri moduli possono usare.
- `backend/searchjob/api/deps.py` — Dipendenze comuni delle rotte: sessione del database, utente corrente, solo amministratore, modalità più utenti.
- `backend/searchjob/api/main.py` — Elenco dei router: monta ogni file di `api/routes/` sotto l'API.

#### `backend/searchjob/api/mcp_server/`

- `backend/searchjob/api/mcp_server/__init__.py` — Server MCP di SearchJob
- `backend/searchjob/api/mcp_server/codes.py` — Codici di conferma degli invii MCP
- `backend/searchjob/api/mcp_server/context.py` — Contesto comune degli strumenti MCP
- `backend/searchjob/api/mcp_server/read_tools.py` — Strumenti MCP di sola lettura
- `backend/searchjob/api/mcp_server/send_tools.py` — Strumenti MCP che inviano fuori
- `backend/searchjob/api/mcp_server/server.py` — Server MCP di SearchJob
- `backend/searchjob/api/mcp_server/write_tools.py` — Strumenti MCP che cambiano dati dentro SearchJob ma non inviano nulla

#### `backend/searchjob/api/routes/`

- `backend/searchjob/api/routes/__init__.py` — Interfaccia pubblica del modulo: i nomi che gli altri moduli possono usare.
- `backend/searchjob/api/routes/actions.py` — Registro delle azioni e indagine dell'Assistente.
- `backend/searchjob/api/routes/ai_configs.py` — Configurazioni con nome dei ruoli AI
- `backend/searchjob/api/routes/ai_estimate.py` — Stima del costo di un pulsante AI (lavori rimandati R2).
- `backend/searchjob/api/routes/ai_settings.py` — Rotte dei collegamenti AI: aggiungi, verifica, cancella e spesa.
- `backend/searchjob/api/routes/app_settings.py` — Rotte delle impostazioni globali: lettura, salvataggio, ripristino.
- `backend/searchjob/api/routes/applications.py` — Rotte delle candidature: candidatura veloce, anteprima, conferma e invio, cancellazione.
- `backend/searchjob/api/routes/assistant.py` — Rotte dell'Assistente: conversazioni e messaggi (anche in diretta).
- `backend/searchjob/api/routes/auto_send.py` — Decisioni del capo sull'invio automatico: «È partita» / «Invia di nuovo» e «Moduli imparati».
- `backend/searchjob/api/routes/backup.py` — Rotte della copia dei dati: crea ed esporta, ripristina.
- `backend/searchjob/api/routes/calendar_feed.py` — Feed ICS (T6): rotta senza accesso `/calendar/{token}/searchjob.ics`, stato, crea o rigenera, spegni, «Scarica tutto in .ics» e la scadenza di un annuncio o concorso in .ics («Aggiungi al calendario»).
- `backend/searchjob/api/routes/career.py` — Carriera: ruoli vicini da ESCO in locale e revisione del profilo LinkedIn.
- `backend/searchjob/api/routes/catalog.py` — Cataloghi della selezione rapida e «Cerca con il sistema».
- `backend/searchjob/api/routes/catalog_setup.py` — «Aggiungi connettore» dalla libreria
- `backend/searchjob/api/routes/collaudo.py` — Collaudo (solo amministratore)
- `backend/searchjob/api/routes/companies.py` — Candidature spontanee → «Trova aziende».
- `backend/searchjob/api/routes/concorsi.py` — Vista Concorsi (T9): elenco con i requisiti confrontati in locale, PDF del bando caricato a mano, «Leggi i requisiti con l'AI» al clic.
- `backend/searchjob/api/routes/connectors.py` — Rotte dei connettori MCP: elenco, aggiunta, verifica, fiducia per strumento.
- `backend/searchjob/api/routes/contacts.py` — Rubrica dei contatti
- `backend/searchjob/api/routes/contacts_crm.py` — Contatti come CRM: «Chi conosco in questa azienda» nella scheda dell'annuncio e bozza di richiesta di segnalazione.
- `backend/searchjob/api/routes/courses.py` — Corsi gratuiti per le lacune
- `backend/searchjob/api/routes/cv.py` — Rotte del CV: generazione su misura, versione ATS, stato e scarico.
- `backend/searchjob/api/routes/cv_studio.py` — Studio «Crea CV»: impostazioni, modifica della scheda per sezione, anteprima e foto.
- `backend/searchjob/api/routes/devmode.py` — Rotte della modalità sviluppatore: interruttore e cambiamenti proposti dall'assistente.
- `backend/searchjob/api/routes/documents.py` — Rotte dei documenti: carica, elenca, analizza, archivio e immagine inviata al cloud.
- `backend/searchjob/api/routes/find_sources.py` — Annunci → Fonti: «Trova fonti», recensioni, «Attiva selezionati», ripiego AI.
- `backend/searchjob/api/routes/findings.py` — Rotte dei controlli sulla scheda profilo: risultati, esecuzione, stato di ogni rilievo.
- `backend/searchjob/api/routes/insights.py` — Risultati: misure per gruppo, esperimenti e proposte.
- `backend/searchjob/api/routes/job_attachments.py` — Allegati degli annunci
- `backend/searchjob/api/routes/job_compare.py` — Annunci → «Chiedi all'AI quale conviene» nel confronto.
- `backend/searchjob/api/routes/inquiry.py` — API dell’indagine su chi assume: avvio, lettura, testo incollato, eliminazione
- `backend/searchjob/api/routes/jobmap.py` — API della mappa degli annunci
- `backend/searchjob/api/routes/jobs.py` — Rotte degli annunci: aggiunta da testo o foto, elenco con valutazione, tragitto, prezzi del carburante.
- `backend/searchjob/api/routes/keys.py` — Chiavi API in un solo posto
- `backend/searchjob/api/routes/letters.py` — Lettera di presentazione del profilo
- `backend/searchjob/api/routes/login.py` — Rotte di accesso: login, login automatico, prova del token, recupero e reimpostazione della password.
- `backend/searchjob/api/routes/maintenance.py` — API della manutenzione (solo amministratore)
- `backend/searchjob/api/routes/mcp_config.py` — Voce pronta per `claude_desktop_config.json` (Impostazioni → Connettori → «Copia»), spec connettori C §2.3.
- `backend/searchjob/api/routes/monitor.py` — Monitor in tempo reale (solo amministratore)
- `backend/searchjob/api/routes/notifications.py` — Rotte delle notifiche in app: elenco, lette, tutte lette.
- `backend/searchjob/api/routes/obligations.py` — Obblighi NASpI/ADI, convocazioni e registro delle attività.
- `backend/searchjob/api/routes/offers.py` — Confronto offerte e trattativa.
- `backend/searchjob/api/routes/plugins.py` — Rotte dei plugin: elenco, installazione dalla libreria, attivazione, cancellazione.
- `backend/searchjob/api/routes/private.py` — Rotte riservate alla messa a punto (creazione di utenti di prova, evento dimostrativo del Monitor).
- `backend/searchjob/api/routes/profile_data.py` — Rotte dei dati del profilo: preferenze, completezza, contatti e simili.
- `backend/searchjob/api/routes/profile_import.py` — Profilo dall'archivio LinkedIn o da un CV Europass, ed export Europass.
- `backend/searchjob/api/routes/profiles.py` — Rotte dei profili: elenco, creazione, modifica, riepilogo di cosa si cancella.
- `backend/searchjob/api/routes/proposals.py` — Rotte delle proposte dell'AI sul profilo: accetta, rifiuta, annulla.
- `backend/searchjob/api/routes/saved_searches.py` — Annunci → ricerche salvate
- `backend/searchjob/api/routes/search_estimate.py` — Nuova ricerca: la stima «≈ N annunci» (F13) e gli eventi della ricerca per fonte, in diretta (F16).
- `backend/searchjob/api/routes/sheet_items.py` — Voci degli elenchi della scheda scritte a mano
- `backend/searchjob/api/routes/sources.py` — Rotte delle fonti: elenco, aggiunta, modifica, cancellazione, scoperta di nuove fonti.
- `backend/searchjob/api/routes/sources_limits.py` — Impostazioni → Fonti annunci → Limiti.
- `backend/searchjob/api/routes/sources_raw.py` — Dati grezzi delle fonti
- `backend/searchjob/api/routes/stories.py` — Profilo → Storie STAR+R e scheda di riflessione dopo il colloquio.
- `backend/searchjob/api/routes/tasks.py` — Rotte dei lavori in corso: attivi, stato, ferma, rimanda, esegui ora.
- `backend/searchjob/api/routes/updates.py` — Aggiornamento con un clic
- `backend/searchjob/api/routes/uploads.py` — Riepilogo di un caricamento per la finestra «Dati trovati».
- `backend/searchjob/api/routes/useractions.py` — API di «Le mie azioni»
- `backend/searchjob/api/routes/users.py` — Rotte degli utenti: il mio account, password, registrazione aperta, gestione da amministratore.
- `backend/searchjob/api/routes/utils.py` — Rotte di servizio: health-check e stato dell'avvio.
- `backend/searchjob/api/routes/vault.py` — Rotte della cassaforte: stato, prima impostazione, sblocco, blocco, azzeramento delle chiavi.

#### `backend/searchjob/applications/`

- `backend/searchjob/applications/__init__.py` — Candidature: l'interfaccia per gli altri moduli.
- `backend/searchjob/applications/accounts.py` — Quale casella email usa un profilo
- `backend/searchjob/applications/active_time.py` — Tempo attivo per candidatura (secondi con la scheda aperta), per «Andamento»
- `backend/searchjob/applications/auto_apply.py` — «Da solo»: giro che prepara e invia senza chiedere, solo con l'interruttore acceso e per i profili dell'amministratore.
- `backend/searchjob/applications/calendar_feed.py` — Feed ICS del profilo (T6): colloqui con la durata, scadenze degli annunci salvati e dei concorsi seguiti, solleciti; UID stabili (il colloquio come il suo .ics, la scadenza come «Aggiungi al calendario»). Solo titolo, azienda, luogo e link interno.
- `backend/searchjob/applications/calendar_token.py` — Token del feed ICS, uno per profilo: 256 bit casuali, nel database solo l'impronta; «Rigenera» revoca il vecchio, utente disattivato = 404.
- `backend/searchjob/applications/channel.py` — Canale di una candidatura (email, modulo, a mano): vince quello indicato dall'annuncio.
- `backend/searchjob/applications/claims.py` — Claim dell'invio automatico: una riga per candidatura in coda, presa con `BEGIN IMMEDIATE`, per non scrivere due volte alla stessa azienda.
- `backend/searchjob/applications/export.py` — Esportazione delle candidature in Excel o CSV; resta sul PC.
- `backend/searchjob/applications/final_check.py` — Controlli di `gate.final` sui campi compilati, subito prima del clic.
- `backend/searchjob/applications/gate.py` — Cancello dell'invio (`pre`, `before_prepare`, `final`) e interruttore dell'invio automatico.
- `backend/searchjob/applications/followup.py` — Solleciti: dopo N giorni senza risposta si prepara una bozza
- `backend/searchjob/applications/ics.py` — Evento calendario del colloquio (RFC 5545) scritto a mano
- `backend/searchjob/applications/interview.py` — Scheda di preparazione al colloquio
- `backend/searchjob/applications/letter.py` — Lettera di presentazione (Copywriter) e risposte ai form
- `backend/searchjob/applications/mail_accounts.py` — Account email per l'invio delle candidature
- `backend/searchjob/applications/mail_check.py` — Verifica completa di un account email
- `backend/searchjob/applications/mailer.py` — Invio email via SMTP (password per app nella cassaforte).
- `backend/searchjob/applications/models.py` — Tabelle delle candidature: casella email, candidatura, eventi, preparazione e resoconto dei colloqui.
- `backend/searchjob/applications/outside.py` — Candidature fatte fuori da SearchJob e bozze eliminabili (F19).
- `backend/searchjob/applications/preview.py` — Anteprima di un invio (decisione del capo del 05/12/2026)
- `backend/searchjob/applications/privacy_note.py` — Riga dell'informativa privacy in fondo all'email del primo contatto (modificabile).
- `backend/searchjob/applications/redact.py` — Filtro locale e segnaposti tipizzati: ciò che si compila nel modulo non arriva in chiaro all'AI.
- `backend/searchjob/applications/profile_letter.py` — Lettera di presentazione nel profilo.
- `backend/searchjob/applications/quick_apply.py` — Candidatura veloce: il clic prepara l'anteprima, l'invio parte solo da «Conferma» (`applications.send`).
- `backend/searchjob/applications/selector.py` — Selezionatore severo: filtro senza token, poi il ruolo `selezionatore`.
- `backend/searchjob/applications/sent_outcome.py` — Esito salvato di un invio (`Application.outcome`), anche con l'email dell'azienda arrivata dopo.
- `backend/searchjob/applications/send.py` — «Conferma» (decisione del capo del 05/12/2026)
- `backend/searchjob/applications/service.py` — Interfaccia pubblica delle candidature per gli altri moduli e il server MCP.
- `backend/searchjob/applications/sfl.py` — Promemoria del Supporto Formazione e Lavoro.
- `backend/searchjob/applications/snapshot.py` — CV come inviato (file cifrato) e copia congelata dell'annuncio.
- `backend/searchjob/applications/stops.py` — Fermate di una candidatura con un codice (`STOP_CODES`, `stop`), per «Andamento».
- `backend/searchjob/applications/stories.py` — Storie STAR+R e scheda dopo il colloquio.
- `backend/searchjob/applications/summary.py` — Riepilogo settimanale

#### `backend/searchjob/applications/forms/`

- `backend/searchjob/applications/forms/__init__.py` — Compilazione dei form di candidatura (siti aziendali e piattaforme ATS) con Playwright.
- `backend/searchjob/applications/forms/agent.py` — Agente form: osserva (snapshot AI) → compila con il piano deterministico → verifica.
- `backend/searchjob/applications/forms/captcha.py` — CAPTCHA e controlli anti-robot nel modulo: solo rilevati, mai risolti.
- `backend/searchjob/applications/forms/drift.py` — Impronta di un passo del modulo e misura della deriva.
- `backend/searchjob/applications/forms/fields.py` — Classificazione dei campi e piano di compilazione dalla scheda
- `backend/searchjob/applications/forms/first_recipe.py` — Prima ricetta di un modulo, dalla corsa riuscita e confermata dalla pagina.
- `backend/searchjob/applications/forms/learning.py` — Stato dell'apprendimento di un modulo per `(ats, tenant)`, ripreso da dove si era fermato.
- `backend/searchjob/applications/forms/locators.js` — Localizzatori di riserva di un campo (etichetta, CSS stabile, testo), eseguiti nella pagina.
- `backend/searchjob/applications/forms/locators.py` — Localizzatori di un campo per la ricetta, senza valori del profilo.
- `backend/searchjob/applications/forms/mapping.py` — Schema d'uscita del mappatore dei campi (`roles/mappatore_campi/`).
- `backend/searchjob/applications/forms/models.py` — Tabelle delle ricette dei moduli e del loro apprendimento.
- `backend/searchjob/applications/forms/network.py` — Registro delle richieste di scrittura di un modulo.
- `backend/searchjob/applications/forms/outcome.py` — Esito di un invio da tre segnali (pagina, richiesta, email), mai dal solo clic.
- `backend/searchjob/applications/forms/recipe.py` — Ricetta di un modulo: passi, campi, versioni e stato di fiducia; mai valori del profilo.
- `backend/searchjob/applications/forms/relearn.py` — Deriva di un modulo: riparazione locale e, solo per i campi sconosciuti, il mappatore.
- `backend/searchjob/applications/forms/replay.py` — Riesecuzione di un modulo da una ricetta salvata.
- `backend/searchjob/applications/forms/run.py` — Candidatura via form come task in background
- `backend/searchjob/applications/forms/snapshot.py` — Lettura dei campi di un form dallo snapshot di accessibilità per l'AI di Playwright (`aria_snapshot(mode="ai")`, riferimenti [ref=eN] usati con `page.get_by_ref`).
- `backend/searchjob/applications/forms/widgets.py` — Menu, combobox, date, file e caselle, con rilettura del valore scritto.

#### `backend/searchjob/assistant/`

- `backend/searchjob/assistant/__init__.py` — Assistente: chat con strumenti in sola lettura, simulazione di colloquio, modalità sviluppatore.
- `backend/searchjob/assistant/chat.py` — Un turno di chat: il ruolo «assistente» chiama strumenti di sola lettura (al massimo MAX_STEPS) e poi risponde.
- `backend/searchjob/assistant/feedback.py` — Segnalazioni di errori e richieste di funzioni raccolte dall'assistente.
- `backend/searchjob/assistant/interview_sim.py` — Simulazione di colloquio
- `backend/searchjob/assistant/models.py` — Tabelle dell'Assistente: conversazioni e messaggi.
- `backend/searchjob/assistant/status.py` — Strumento «stato» dell'assistente
- `backend/searchjob/assistant/tools.py` — Strumenti di sola lettura dell'assistente

#### `backend/searchjob/assistant/devmode/`

- `backend/searchjob/assistant/devmode/__init__.py` — Modalità sviluppatore
- `backend/searchjob/assistant/devmode/agent.py` — Agente di sviluppo: Claude Agent SDK (dipendenza facoltativa «dev-agent»).
- `backend/searchjob/assistant/devmode/available.py` — Dice se la modalità sviluppatore è disponibile (SDK installato, copia del codice sotto controllo di versione).
- `backend/searchjob/assistant/devmode/models.py` — Tabella dei cambiamenti proposti dalla modalità sviluppatore.
- `backend/searchjob/assistant/devmode/policy.py` — Recinto dell'agente di sviluppo.
- `backend/searchjob/assistant/devmode/rollback.py` — Ritorno automatico al punto di ripristino
- `backend/searchjob/assistant/devmode/run.py` — Una modifica richiesta all'agente di sviluppo, eseguita come task in background.
- `backend/searchjob/assistant/devmode/worktree.py` — Git per la modalità sviluppatore

#### `backend/searchjob/catalog/`

- `backend/searchjob/catalog/__init__.py` — Libreria di selezione rapida
- `backend/searchjob/catalog/builtin.py` — Tipi di catalogo predefiniti
- `backend/searchjob/catalog/connector_setup.py` — «Verifica» e «Salva» di una voce della libreria dei connettori.
- `backend/searchjob/catalog/connectors.py` — Schema della libreria dei connettori `catalog/connectors.yaml`.
- `backend/searchjob/catalog/decisions.py` — Scelte dell'utente sulle proposte di «Cerca con il sistema»
- `backend/searchjob/catalog/email.py` — Server email dal catalogo (`catalog/connectors.yaml`, voci `tipo
- `backend/searchjob/catalog/files.py` — Lettura dei file YAML in `catalog/` con cache che si rinnova quando il file cambia.
- `backend/searchjob/catalog/portals.py` — Portali di lavoro dal catalogo (`catalog/portals.yaml`)
- `backend/searchjob/catalog/providers.py` — Provider AI dal catalogo (`catalog/providers.yaml`)
- `backend/searchjob/catalog/registry.py` — Registro dei cataloghi
- `backend/searchjob/catalog/system_search.py` — «Cerca con il sistema»
- `backend/searchjob/catalog/user_sites.py` — Elenco delle fonti dato dall'utente (`catalog/user_sites.yaml`, spec estrazione locale §3).

#### `backend/searchjob/checks/`

- `backend/searchjob/checks/__init__.py` — Interfaccia pubblica del modulo: i nomi che gli altri moduli possono usare.
- `backend/searchjob/checks/models.py` — Tabella dei rilievi dei controlli sulla scheda profilo.
- `backend/searchjob/checks/rules.py` — Controlli sulla scheda

#### `backend/searchjob/classifications/`

- `backend/searchjob/classifications/__init__.py` — Classificazioni ufficiali ISTAT in locale.

#### `backend/searchjob/classifications/data/`

- `backend/searchjob/**/data/*.csv` — Tabelle di riferimento ISTAT (CC BY 4.0) lette in locale; rigenerate da `scripts/raccordi_istat.py`.

#### `backend/searchjob/collaudo/`

- `backend/searchjob/collaudo/__init__.py` — Collaudo (solo amministratore)
- `backend/searchjob/collaudo/evidence.py` — Prove di una prova: l'ora d'inizio («Inizia prova», solo in memoria) e le righe del Monitor del server.
- `backend/searchjob/collaudo/git.py` — Stato git delle missioni: SHA di avvio letto una volta, PR unite «qui» o «su GitHub», novità, riavvio; fetch in un thread solo con uno stream collegato (al massimo ogni 5 minuti); git finto per le prove.
- `backend/searchjob/collaudo/journal.py` — File JSONL del giro a basso livello: lettura con le righe rotte saltate (log senza testo), aggiunta con fsync.
- `backend/searchjob/collaudo/ledger.py` — Passi, verdetti e PR collegate del giro (`passi.jsonl`, `verdetti.jsonl`, `pr.jsonl`) e versioni per l'evento «cambiato».
- `backend/searchjob/collaudo/key.py` — Chiave locale dello script della sessione `collaudo`.
- `backend/searchjob/collaudo/lock.py` — Blocco del registro tra processi (due server sullo stesso registro)
- `backend/searchjob/collaudo/schemas.py` — Schemi del collaudo: voci e gruppi (dal repo), giri ed esiti (dal registro).
- `backend/searchjob/collaudo/shots.py` — Screenshot del collaudo
- `backend/searchjob/collaudo/states.py` — Stati delle missioni (otto regole, vince la prima vera), gruppi, turno e scrittura del verdetto.
- `backend/searchjob/collaudo/store.py` — Registro del collaudo su file, fuori dal repo
- `backend/searchjob/collaudo/view.py` — Vista unita di voci e missioni: il repo vince per i suoi id, poi la copia del giro e `aggiunte.jsonl`; l'ultima versione valida resta se il file si rompe.

#### `backend/searchjob/commute/`

- `backend/searchjob/commute/__init__.py` — Tragitto reale casa-lavoro
- `backend/searchjob/commute/fuel.py` — Prezzi medi nazionali dei carburanti dal Ministero dell'Ambiente e della Sicurezza Energetica (MASE).
- `backend/searchjob/commute/models.py` — Cache dei percorsi tra comuni
- `backend/searchjob/commute/routing.py` — Tempi e km su strada con OSRM.
- `backend/searchjob/commute/service.py` — Costo del tragitto e netto reale
- `backend/searchjob/commute/transit.py` — Tempi con i mezzi pubblici da Transitous (MOTIS 2, `GET /api/v6/plan`

#### `backend/searchjob/companies/`

- `backend/searchjob/companies/preferred.py` — Aziende preferite: si prepara tutto ma l'invio aspetta la conferma, anche in «Da solo».
- `backend/searchjob/companies/__init__.py` — Candidature spontanee
- `backend/searchjob/companies/auto_find.py` — «Trova aziende» automatico ogni 30 giorni, se attivo nelle impostazioni.
- `backend/searchjob/companies/dedup.py` — Deduplica delle aziende trovate da fonti diverse
- `backend/searchjob/companies/exclusions.py` — Aziende da non contattare
- `backend/searchjob/companies/find.py` — «Trova aziende»: settori dai ruoli, ricerca nel raggio, deduplica.
- `backend/searchjob/companies/letter.py` — Lettera e CV per una candidatura spontanea.
- `backend/searchjob/companies/manual_queue.py` — «Da contattare a mano»
- `backend/searchjob/companies/models.py` — Aziende trovate per le candidature spontanee.
- `backend/searchjob/companies/outreach.py` — Coda delle candidature spontanee.
- `backend/searchjob/companies/sectors.py` — Ruoli del profilo → settori → tag OpenStreetMap e tipi di Google Places (senza AI).
- `backend/searchjob/companies/service.py` — Servizi sulle aziende salvate

#### `backend/searchjob/companies/finders/`

- `backend/searchjob/companies/finders/__init__.py` — Fonti di aziende: OpenStreetMap (Overpass), Google Places (solo place_id), ricerca web, elenco a mano.
- `backend/searchjob/companies/finders/manual.py` — Aziende incollate a mano
- `backend/searchjob/companies/finders/osm.py` — Aziende da OpenStreetMap con l'API Overpass (gratuita, senza chiave).
- `backend/searchjob/companies/finders/places.py` — Google Places (New), Text Search con field mask Pro (`places.id,places.displayName`)
- `backend/searchjob/companies/finders/websearch.py` — Aziende dalla ricerca web («aziende <settore> <comune>») con il backend di ricerca esistente.

#### `backend/searchjob/connectors/`

- `backend/searchjob/connectors/__init__.py` — Connettori MCP: servizi esterni i cui strumenti si usano dalla pagina e dall'assistente.
- `backend/searchjob/connectors/mcp_client.py` — Client MCP sincrono (le rotte sono sincrone)
- `backend/searchjob/connectors/models.py` — Tabella dei connettori MCP configurati.
- `backend/searchjob/connectors/service.py` — Uso di un connettore: controllo dell'indirizzo, token dalla cassaforte, verifica e chiamata di uno strumento.

#### `backend/searchjob/contacts/`

- `backend/searchjob/contacts/__init__.py` — Rubrica dei contatti
- `backend/searchjob/contacts/actions.py` — Azioni rapide della rubrica
- `backend/searchjob/contacts/backfill.py` — Importazione nella rubrica dei contatti salvati prima della Fase 6 (JobContact, CompanyContact).
- `backend/searchjob/contacts/cleanup.py` — Conservazione della rubrica.
- `backend/searchjob/contacts/crm.py` — Contatti come CRM: chi conosco in un'azienda e richiesta di segnalazione.
- `backend/searchjob/contacts/ingest.py` — Alimentazione della rubrica
- `backend/searchjob/contacts/models.py` — Rubrica: dati di terzi, solo locali, mai al provider AI.
- `backend/searchjob/contacts/reminders.py` — Promemoria della rubrica che scadono entro la fine della giornata italiana (regola 57).
- `backend/searchjob/contacts/service.py` — Interfaccia pubblica della rubrica

#### `backend/searchjob/core/`

- `backend/searchjob/core/synced.py` — Riconosce le cartelle sincronizzate col cloud: l'esportazione automatica non ci scrive.
- `backend/searchjob/core/__init__.py` — Interfaccia pubblica del modulo: i nomi che gli altri moduli possono usare.
- `backend/searchjob/core/actor.py` — L'utente che fa la richiesta in corso (vuoto nei lavori in background
- `backend/searchjob/core/audit.py` — Registro di audit: cosa è stato inviato, a chi, quando, con quali allegati.
- `backend/searchjob/core/backup.py` — Backup cifrato di database e file, ripristinabile su un altro PC con la master password.
- `backend/searchjob/core/browser.py` — Avvio di Chromium per Playwright e apertura sicura delle pagine (PDF dei CV, form, lettura dei siti).
- `backend/searchjob/core/clock.py` — Ora italiana per i conteggi «del mese» (regola 57)
- `backend/searchjob/core/config.py` — Impostazioni del server lette da `.env` e dall'ambiente (database, cartella dati, chiavi, porte).
- `backend/searchjob/core/db.py` — Motore SQLite in modalità WAL, creazione dello schema e ottimizzazione del database.
- `backend/searchjob/core/dbcheck.py` — Controlli su un file SQLite senza l'engine dell'app
- `backend/searchjob/core/errors.py` — Un errore tecnico diventa una frase in italiano per l'utente
- `backend/searchjob/core/extcache.py` — Cache locale di dati pubblici di servizi esterni (Eurostat, VIES): un file JSON per chiave in `data/cache/<spazio>/`; la durata la sceglie chi legge, una voce scaduta resta leggibile a rete giù.
- `backend/searchjob/core/files.py` — Archivio file su disco (data/files), cifrati con la chiave della cassaforte quando richiesto.
- `backend/searchjob/core/itdates.py` — Date scritte in italiano dentro un testo («15 dicembre 2026», «30/11/26»), in ora di Roma (regola 57).
- `backend/searchjob/core/keyguard.py` — Chiave della cassaforte senza password
- `backend/searchjob/core/keys.py` — Registro unico delle chiavi API
- `backend/searchjob/core/keys_models.py` — Tabelle delle chiavi API
- `backend/searchjob/core/logs.py` — Registro del server in data/logs/server.log, a rotazione
- `backend/searchjob/core/paths.py` — Cartella dei dati dell'utente
- `backend/searchjob/core/redact.py` — Nessun segreto in chiaro nei testi che escono (log, errori, AiCall, Monitor)
- `backend/searchjob/core/restart.py` — Uscita con un codice per lo script di avvio, che decide cosa fare
- `backend/searchjob/core/security.py` — Password (hash) e token di accesso.
- `backend/searchjob/core/startup.py` — Esito dell'ultimo avvio da `avvia.ps1` (stabilizzazione S2, errore 290).
- `backend/searchjob/core/sysinfo.py` — Memoria del PC per consigliare la via dell'AI al primo avvio (F41, C33).
- `backend/searchjob/core/task_labels.py` — Nomi in italiano dei lavori in background (pannello «Attività», registro delle azioni, Assistente).
- `backend/searchjob/core/tasks.py` — Operazioni lunghe in background con stato persistito (analisi, invii, ricerche).
- `backend/searchjob/core/throttle.py` — Freno sui tentativi falliti
- `backend/searchjob/core/vault.py` — Cassaforte locale: chiave derivata dalla master password (Argon2id), cifratura AES-256-GCM.

#### `backend/searchjob/courses/`

- `backend/searchjob/courses/__init__.py` — Corsi gratuiti e finanziati per le lacune.
- `backend/searchjob/courses/data/pesi.yaml` — Pesi del punteggio dei corsi.
- `backend/searchjob/courses/extract.py` — Cifre di un corso (prezzo, ore, modalità, sede, titolo) lette con regole; ciò che manca resta vuoto.
- `backend/searchjob/courses/models.py` — Risultati delle ricerche di corsi (salvati 30 giorni) e corsi seguiti.
- `backend/searchjob/courses/score.py` — Punteggio locale di un corso: dato assente neutro, iscrizioni scadute escluse.
- `backend/searchjob/courses/search.py` — Ricerca di corsi gratuiti o finanziati per una lacuna
- `backend/searchjob/courses/suggest.py` — Proposte di corsi per le competenze che mancano, al clic o ogni settimana (spento di serie).
- `backend/searchjob/courses/summary.py` — Riassunto AI di un corso trovato

#### `backend/searchjob/cv/`

- `backend/searchjob/cv/__init__.py` — Interfaccia pubblica del CV
- `backend/searchjob/cv/ats.py` — Punteggio ATS del CV per un annuncio, senza AI
- `backend/searchjob/cv/ats_pdf.py` — Controllo finale del PDF del CV come lo rilegge un filtro online, con pdfplumber.
- `backend/searchjob/cv/docx.py` — CV in formato DOCX (modificabile in Word), stesse sezioni dell'HTML.
- `backend/searchjob/cv/enrich.py` — «Rafforza il CV»: al massimo 6 domande sulle esperienze vaghe, poi punti nuovi scritti solo con le risposte.
- `backend/searchjob/cv/fidelity.py` — Verifica di fedeltà: niente aziende, titoli, patenti, attestati o anni di esperienza inventati.
- `backend/searchjob/cv/keywords.py` — Parole chiave senza forzature e controllo di stile, tutto in locale.
- `backend/searchjob/cv/models.py` — Tabelle dei CV generati e delle loro traduzioni.
- `backend/searchjob/cv/privacy_clause.py` — Clausola privacy facoltativa nel CV.
- `backend/searchjob/cv/quality.py` — Controlli di qualità del CV senza AI
- `backend/searchjob/cv/refresh.py` — CV sempre aggiornato
- `backend/searchjob/cv/render.py` — Generazione CV: HTML da template → PDF (Playwright/Chromium) e DOCX (python-docx).
- `backend/searchjob/cv/service.py` — Interfaccia pubblica del CV su misura
- `backend/searchjob/cv/settings.py` — Impostazioni del CV scelte nello studio «Crea CV»
- `backend/searchjob/cv/tailor.py` — CV su misura per un annuncio
- `backend/searchjob/cv/text.py` — CV in testo semplice (TXT)
- `backend/searchjob/cv/translate.py` — CV in inglese fedele all'originale.
- `backend/searchjob/cv/versions.py` — Versioni del CV generato

#### `backend/searchjob/cv/templates/`

- `backend/searchjob/cv/templates/*` — Modelli del CV e della lettera (HTML con Jinja, stile CSS, clausola privacy it/en) resi in PDF.

#### `backend/searchjob/dashboard/`

- `backend/searchjob/dashboard/__init__.py` — Dashboard: panoramica in sola lettura, calcolata in locale e senza token.
- `backend/searchjob/dashboard/agenda.py` — Agenda del Pannello (F54 dal critico R4)
- `backend/searchjob/dashboard/api.py` — GET /dashboard: una sola chiamata per la pagina, risposta validata sullo schema.
- `backend/searchjob/dashboard/avvisi.py` — Centro «Avvisi» (F49)
- `backend/searchjob/dashboard/keys.py` — Riquadro «Chiavi API» della Dashboard.
- `backend/searchjob/dashboard/menu.py` — Contatori sulle voci del menu (prototipo
- `backend/searchjob/dashboard/service.py` — Calcolo delle sezioni della dashboard con le interfacce pubbliche di jobs, applications, insights e ai.

#### `backend/searchjob/documents/`

- `backend/searchjob/documents/__init__.py` — Documenti dell'utente
- `backend/searchjob/documents/attachments.py` — Link agli allegati in una pagina d'annuncio
- `backend/searchjob/documents/classify.py` — Riconoscimento del tipo di documento sul PC, senza AI, e scadenza scritta nel testo.
- `backend/searchjob/documents/consent.py` — Documenti d'identità o nel dubbio e conferme dell'utente.
- `backend/searchjob/documents/extract.py` — Estrazione del testo
- `backend/searchjob/documents/fetched.py` — Annunci scaricati come file
- `backend/searchjob/documents/filecheck.py` — Controllo di un file scaricato da un sito esterno prima di salvarlo nei documenti.
- `backend/searchjob/documents/identity.py` — Documenti d'identità
- `backend/searchjob/documents/ingest.py` — Caricamento documenti
- `backend/searchjob/documents/layout.py` — Lettura animata (F36)
- `backend/searchjob/documents/manage.py` — Gestione di un documento caricato
- `backend/searchjob/documents/merge.py` — Più foto dello stesso documento → un solo PDF, una pagina per foto.
- `backend/searchjob/documents/models.py` — Tabella dei documenti caricati.
- `backend/searchjob/documents/naming.py` — Nomi automatici dell'archivio
- `backend/searchjob/documents/ocr.py` — OCR locale con Tesseract (facoltativo
- `backend/searchjob/documents/pairing.py` — Fronte e retro di un documento d'identità uniti da soli
- `backend/searchjob/documents/pdfcheck.py` — Controllo di un PDF scaricato prima di salvarlo, usato da `filecheck.check`.
- `backend/searchjob/documents/preprocess.py` — Preparazione delle foto e delle scansioni prima dell'OCR, tutto sul PC con OpenCV.
- `backend/searchjob/documents/vision.py` — Lettura delle foto con il Lettore di foto quando l'OCR legge male.

#### `backend/searchjob/documents/mrz/`

- `backend/searchjob/documents/mrz/__init__.py` — mrzmini: a minimal-footprint reimplementation of PassportEye's MRZ detection and reading pipeline.
- `backend/searchjob/documents/mrz/geometry.py` — mrzmini.geometry: RotatedBox geometry, adapted from PassportEye's ``passporteye/util/geometry.py``.
- `backend/searchjob/documents/mrz/image.py` — mrzmini.image: the MRZ extraction pipeline.
- `backend/searchjob/documents/mrz/imageproc.py` — mrzmini.imageproc: minimal numpy/Pillow reimplementations of the handful of scikit-image / scipy primitives that PassportEye's MRZ pipeline relies on.
- `backend/searchjob/documents/mrz/ocr.py` — mrzmini.ocr: run Tesseract on an image region.
- `backend/searchjob/documents/mrz/pdf.py` — mrzmini.pdf: extract the first embedded JPEG from a PDF, dependency-free.
- `backend/searchjob/documents/mrz/pipeline.py` — PassportEye::Util: Image processing pipeline
- `backend/searchjob/documents/mrz/text.py` — PassportEye::MRZ: Machine-readable zone extraction and parsing.

#### `backend/searchjob/documents/readers/`

- `backend/searchjob/documents/readers/__init__.py` — Lettura dei documenti in ogni formato, sul PC.
- `backend/searchjob/documents/readers/base.py` — Risultato della lettura di un file.
- `backend/searchjob/documents/readers/containers.py` — Email (.eml) e archivi ZIP
- `backend/searchjob/documents/readers/credentials.py` — Credenziale digitale europea (EDC, Europass)
- `backend/searchjob/documents/readers/filetype.py` — Tipo di un file dai primi byte, condiviso con gli allegati degli annunci (§6).
- `backend/searchjob/documents/readers/images.py` — Foto e immagini: HEIC del telefono e TIFF su più pagine compresi.
- `backend/searchjob/documents/readers/office.py` — Documenti di testo: DOCX, ODT, RTF, DOC (con LibreOffice), HTML, TXT, MD.
- `backend/searchjob/documents/readers/pdf.py` — PDF pagina per pagina
- `backend/searchjob/documents/readers/sheets.py` — Fogli di calcolo XLSX e ODS con la sola libreria standard.

#### `backend/searchjob/email-templates/`

- `backend/searchjob/email-templates/*` — Modelli HTML delle email di sistema (nuovo account, reimpostazione password, prova di invio).

#### `backend/searchjob/insights/`

- `backend/searchjob/insights/__init__.py` — Analisi dei risultati delle candidature
- `backend/searchjob/insights/advice.py` — Consigli a regole dall'andamento (soglie in `data/soglie.yaml`), senza AI
- `backend/searchjob/insights/compare.py` — Confronto 14 giorni contro 14 e avviso `andamento`
- `backend/searchjob/insights/report.py` — Numeri di «Andamento» (imbuto, gruppi, tempo, costo AI), in locale
- `backend/searchjob/insights/experiments.py` — Esperimenti A/B: un solo esperimento attivo, variante 50/50 assegnata in modo ripetibile
- `backend/searchjob/insights/metrics.py` — Misure per gruppo, in locale e senza token.
- `backend/searchjob/insights/models.py` — Esperimenti A/B sulle candidature.
- `backend/searchjob/insights/proposals.py` — Proposte dai risultati
- `backend/searchjob/insights/stats.py` — Statistica degli esperimenti, in locale.
- `backend/searchjob/insights/weekly.py` — Commento settimanale dell'Assistente sui risultati.

#### `backend/searchjob/inquiry/`

- `backend/searchjob/inquiry/*.py` — Indagine online su chi assume: soggetti, politica di rete, omonimi e vita privata, passaggio al capo, sintesi, fedeltà e servizio.
- `backend/searchjob/inquiry/collectors/**` — Raccoglitori dell'indagine: motori, persona, API pubbliche, pagine dirette, dati ufficiali e segnali dell'annuncio.
- `backend/searchjob/inquiry/data/**` — Elenchi dell'indagine: siti di recensioni, parole private e d'allarme.
- `frontend/src/components/Jobs/Inquiry/**` — Pezzi della finestra «Indaga su chi assume».

#### `backend/searchjob/jobmap/`

- `backend/searchjob/jobmap/__init__.py` — Mappa degli annunci: punti di annunci e aziende, solo dai dati locali.
- `backend/searchjob/jobmap/service.py` — Punti della mappa: annunci al centro del loro comune, aziende alle loro coordinate (o al centro del comune).

#### `backend/searchjob/jobs/`

- `backend/searchjob/jobs/__init__.py` — Annunci e fonti. Interfaccia per gli altri moduli
- `backend/searchjob/jobs/adapter_sources.py` — «Attiva selezionati» per i siti con l'esito `adattatore`
- `backend/searchjob/jobs/age_limit.py` — Limite d'età scritto nel testo dell'annuncio («età massima 30 anni», «massimo 35 anni di età»)
- `backend/searchjob/jobs/antibot.py` — Due segnali separati sull'HTML statico
- `backend/searchjob/jobs/ats.py` — Punteggio ATS senza AI
- `backend/searchjob/jobs/backfill.py` — Mansione e requisiti per gli annunci già salvati
- `backend/searchjob/jobs/ccnl.py` — CCNL e minimi contrattuali
- `backend/searchjob/jobs/classify.py` — Classificazione dei siti senza AI.
- `backend/searchjob/jobs/clean.py` — Punto unico che ripulisce il testo esterno (annunci, pagine, recensioni) prima di mandarlo all'AI.
- `backend/searchjob/jobs/compare.py` — Confronto di 2-3 annunci
- `backend/searchjob/jobs/concorsi.py` — Vista Concorsi (T9): bandi di inPA e della Gazzetta Ufficiale con età, cittadinanza e albi confrontati sul PC (mai al cloud), filtri per scadenza ed esito, PDF del bando letto in locale.
- `backend/searchjob/jobs/contacts.py` — Contatti degli annunci, tutto in locale e senza AI.
- `backend/searchjob/jobs/criteria.py` — Criteri del punteggio a 4 livelli
- `backend/searchjob/jobs/deadlines.py` — Annunci in scadenza: gli annunci salvati o con una candidatura in preparazione che chiudono entro N giorni (giornata italiana) finiscono in «Da fare oggi».
- `backend/searchjob/jobs/dedup.py` — Deduplica tra fonti: ID nativi, chiave canonica del link, somiglianza di azienda e titolo, SimHash.
- `backend/searchjob/jobs/discovery.py` — Scoperta di nuove fonti
- `backend/searchjob/jobs/domains.py` — Dominio registrabile di un indirizzo e domini noti (ATS, servizi di ricerca), senza l'elenco dei suffissi pubblici.
- `backend/searchjob/jobs/embedded_json.py` — Dati JSON che il sito scrive già nella pagina, letti senza browser e senza AI
- `backend/searchjob/jobs/endpoint_probe.py` — Endpoint pubblici usati dal sito stesso.
- `backend/searchjob/jobs/esco.py` — Sinonimi dei mestieri e competenze dalla classificazione europea ESCO in italiano (facoltativa).
- `backend/searchjob/jobs/esco_fetch.py` — Lettura a pagine dell'API pubblica ESCO, con pausa, freno su 429 e riprova.
- `backend/searchjob/jobs/esco_install.py` — Scaricamento dei dati ESCO dall'app: avanzamento, ripresa, sostituzione dei CSV, controllo ogni 90 giorni.
- `backend/searchjob/jobs/export.py` — Esportazione degli annunci in Excel o CSV.
- `backend/searchjob/jobs/feeds.py` — RSS e Atom generici: i feed degli annunci dichiarati nella pagina con `<link rel="alternate" type="application/rss+xml">` (o Atom), letti con `xml.etree` e le date con `email.utils`, come `gu_concorsi` (feedparser non serve).
- `backend/searchjob/jobs/find_sources.py` — «Trova fonti» e «Attiva selezionati».
- `backend/searchjob/jobs/freshness.py` — Etichette di età e di annuncio fantasma aggiornate senza scrivere nelle rotte GET (regole 68 e 110).
- `backend/searchjob/jobs/geo.py` — Distanze tra comuni italiani calcolate in locale (data-static/comuni.json), senza servizi esterni.
- `backend/searchjob/jobs/htmlreduce.py` — Riduce l'HTML di una pagina pubblica prima di mandarlo all'AI
- `backend/searchjob/jobs/json_jobs.py` — Oggetti JSON che sembrano annunci e i loro campi.
- `backend/searchjob/jobs/keycheck.py` — Verifica delle chiavi dei servizi non AI
- `backend/searchjob/jobs/learning.py` — Apprendimento dagli scarti (penalità leggere e suggerimenti mai applicati da soli) e lacune → corsi.
- `backend/searchjob/jobs/legal.py` — Riferimenti normativi da `data/legal_it.yaml` (testo, fonte, data di verifica) e regole che ne derivano.
- `backend/searchjob/jobs/levels.py` — Criteri e affidabilità a 4 livelli
- `backend/searchjob/jobs/limits.py` — Limiti della lettura delle fonti
- `backend/searchjob/jobs/manual.py` — Annuncio incollato a mano (link o testo)
- `backend/searchjob/jobs/models.py` — Tabelle di fonti, ricette, reputazione e recensioni delle fonti, annunci, contatti, valutazioni e giri di ricerca.
- `backend/searchjob/jobs/occupation.py` — Mansione dell'annuncio, senza AI
- `backend/searchjob/jobs/photo.py` — Foto di un annuncio: letta sul PC (OCR e, se c'è, l'AI locale con la visione), poi il testo entra in `import_manual` come un annuncio incollato.
- `backend/searchjob/jobs/protected.py` — Categorie protette (L.
- `backend/searchjob/jobs/rawdata.py` — Dati grezzi delle pagine lette col browser
- `backend/searchjob/jobs/recipe.py` — Ricetta di lettura di un sito
- `backend/searchjob/jobs/recipe_learn.py` — Apprendimento della ricetta di un sito con il Cacciatore.
- `backend/searchjob/jobs/recipe_repair.py` — Riparazione locale di una ricetta, senza AI
- `backend/searchjob/jobs/related_roles.py` — Ruoli vicini: mestieri ESCO con competenze essenziali in comune, in locale.
- `backend/searchjob/jobs/render.py` — Lettura di una pagina col browser
- `backend/searchjob/jobs/reputation.py` — Voto di un sito di annunci dalle recensioni.
- `backend/searchjob/jobs/requirements.py` — Requisiti degli annunci con regole locali, senza AI.
- `backend/searchjob/jobs/requirements_check.py` — Confronto di un requisito dell'annuncio con la scheda.
- `backend/searchjob/jobs/reviews.py` — Raccolta delle recensioni di un sito di annunci, senza AI.
- `backend/searchjob/jobs/rules.py` — Regole delle preferenze
- `backend/searchjob/jobs/salary.py` — Stima offline del netto mensile da RAL, da tabelle YAML con fonte e data.
- `backend/searchjob/jobs/saved_filters.py` — Filtri degli Annunci, gemelli di `frontend/src/lib/jobFilters.ts`
- `backend/searchjob/jobs/saved_search.py` — Ricerche salvate degli Annunci
- `backend/searchjob/jobs/scam.py` — Segnali di possibile truffa negli annunci
- `backend/searchjob/jobs/score.py` — Punteggio finale: 70% affinità AI + 30% ATS, più gli aggiustamenti delle preferenze
- `backend/searchjob/jobs/search.py` — Ricerca automatica: fonti → deduplica → link → esclusioni locali → punteggio a lotti → analisi approfondita.
- `backend/searchjob/jobs/site_survey.py` — Classificazione dei siti dell'elenco dell'utente, senza AI e senza dati personali.
- `backend/searchjob/jobs/sitemap.py` — Sitemap generiche: XML (`urlset` e `sitemapindex`), testo, gzip.
- `backend/searchjob/jobs/staleness.py` — Annunci fantasma: annunci vecchi o ripubblicati spesso, con un malus.
- `backend/searchjob/jobs/vat.py` — Partita IVA dell'annuncio (controllo locale, VIES in cache) e rimando all'Albo delle agenzie per il lavoro
- `backend/searchjob/jobs/vote.py` — Voto da 1 a 10 derivato dal punteggio 0-100
- `backend/searchjob/jobs/webpolicy.py` — Regole per le richieste web automatiche
- `backend/searchjob/jobs/websearch.py` — Ricerca web per scoprire nuove fonti

#### `backend/searchjob/jobs/sources/`

- `backend/searchjob/jobs/sources/__init__.py` — Registro degli adattatori delle fonti e normalizzazione dell'annuncio grezzo.
- `backend/searchjob/jobs/sources/adzuna.py` — API Adzuna per l'Italia.
- `backend/searchjob/jobs/sources/agency_jsonld.py` — Adattatore `agency`: agenzie per il lavoro da sitemap e JSON-LD.
- `backend/searchjob/jobs/sources/arbeitnow.py` — Arbeitnow (API pubblica senza chiave)
- `backend/searchjob/jobs/sources/base.py` — Interfaccia comune delle fonti di annunci
- `backend/searchjob/jobs/sources/email_alert.py` — Avvisi email dei portali
- `backend/searchjob/jobs/sources/eures.py` — EURES: annunci dei centri per l'impiego italiani e degli altri paesi UE, dall'API pubblica del portale (senza chiave).
- `backend/searchjob/jobs/sources/extract_ai.py` — Lettura con l'AI delle pagine di offerte senza dati strutturati, con controllo di fedeltà
- `backend/searchjob/jobs/sources/gu_concorsi.py` — Adattatore `gu_concorsi`
- `backend/searchjob/jobs/sources/himalayas.py` — Himalayas (API pubblica senza chiave `/jobs/api/search`)
- `backend/searchjob/jobs/sources/hn_hiring.py` — Hacker News «Who is hiring?» (API pubblica di Algolia per HN)
- `backend/searchjob/jobs/sources/inpa.py` — Adattatore `inpa`: bandi del Portale inPA.
- `backend/searchjob/jobs/sources/jobicy.py` — Jobicy (API pubblica senza chiave, endpoint unico `/api/jobs`)
- `backend/searchjob/jobs/sources/jooble.py` — API Jooble. Chiave nella cassaforte
- `backend/searchjob/jobs/sources/jsonld.py` — Pagine con dati strutturati schema.org JobPosting
- `backend/searchjob/jobs/sources/pay.py` — Stipendio dichiarato dalle fonti
- `backend/searchjob/jobs/sources/public_endpoint.py` — Adattatore `public_endpoint`
- `backend/searchjob/jobs/sources/recipe_page.py` — Adattatore `recipe_page`
- `backend/searchjob/jobs/sources/reddit.py` — Recensioni da Reddit con l'API ufficiale (app «script»)
- `backend/searchjob/jobs/sources/remote_common.py` — Filtri comuni delle bacheche di lavoro da remoto
- `backend/searchjob/jobs/sources/remoteok.py` — Remote OK (API pubblica senza chiave)
- `backend/searchjob/jobs/sources/remotive.py` — Remotive (API pubblica senza chiave)
- `backend/searchjob/jobs/sources/url_place.py` — Luogo di un annuncio letto dal suo indirizzo, per scartare quelli troppo lontani prima di scaricarli.
- `backend/searchjob/jobs/sources/weworkremotely.py` — We Work Remotely (feed RSS pubblico, pagina ufficiale dei feed)
- `backend/searchjob/jobs/sources/windows.py` — Finestre con sovrapposizione per le pagine lunghe lette da NuExtract.

#### `backend/searchjob/jobs/sources/ats/`

- `backend/searchjob/jobs/sources/ats/__init__.py` — Siti di selezione (ATS) pubblici
- `backend/searchjob/jobs/sources/ats/ashby.py` — Ashby: API pubblica della bacheca (`posting-api`), con lo stipendio quando l'azienda lo pubblica.
- `backend/searchjob/jobs/sources/ats/bamboohr.py` — BambooHR: elenco JSON della pagina carriere pubblica (`<azienda>.bamboohr.com/careers/list`).
- `backend/searchjob/jobs/sources/ats/breezy.py` — Breezy HR: elenco pubblico in JSON della pagina carriere (`<azienda>.breezy.hr/json`).
- `backend/searchjob/jobs/sources/ats/common.py` — Pezzi comuni dei moduli ATS
- `backend/searchjob/jobs/sources/ats/companies.py` — Cerca un'azienda per nome in `catalog/aziende_ats.yaml` (scritto a mano con `scripts/stapply_aziende.py`).
- `backend/searchjob/jobs/sources/ats/detect.py` — Riconosce la piattaforma di selezione (ATS) e il tenant dall'indirizzo della pagina carriere o dai widget che la pagina incorpora (`iframe[src]`, `script[src]`, configurazione del widget).
- `backend/searchjob/jobs/sources/ats/factorial.py` — Factorial: la bacheca `<tenant>.<dominio di Factorial>` ha tutti gli annunci nella pagina, divisi per sede (una sola richiesta, niente date né descrizioni, che stanno nella pagina di ogni annuncio e non si leggono).
- `backend/searchjob/jobs/sources/ats/greenhouse.py` — Adattatore ATS Greenhouse (API pubblica JSON della bacheca).
- `backend/searchjob/jobs/sources/ats/inrecruiting.py` — Adattatore ATS InRecruiting (pagina carriere italiana).
- `backend/searchjob/jobs/sources/ats/join.py` — join.com: l'id dell'azienda dalla pagina `join.com/companies/<slug>`, poi gli annunci dall'endpoint GraphQL di sola lettura che la pagina stessa chiama (`publicJobs`, indirizzo fisso di join.com, pagine da 100 con un tetto).
- `backend/searchjob/jobs/sources/ats/lever.py` — Adattatore ATS Lever (API pubblica JSON).
- `backend/searchjob/jobs/sources/ats/manatal.py` — Manatal: Career Page API pubblica (`api.manatal.com/open/v3/career-page/<azienda>/jobs/`), senza chiave.
- `backend/searchjob/jobs/sources/ats/personio.py` — Adattatore ATS Personio (feed XML pubblico).
- `backend/searchjob/jobs/sources/ats/pinpoint.py` — Pinpoint: feed JSON documentato degli annunci (`<azienda>.pinpointhq.com/postings.json`).
- `backend/searchjob/jobs/sources/ats/recruitee.py` — Recruitee: API pubblica `/api/offers/`.
- `backend/searchjob/jobs/sources/ats/smartrecruiters.py` — Adattatore ATS SmartRecruiters (API pubblica; il robots.txt vieta i bot, nota nel file).
- `backend/searchjob/jobs/sources/ats/teamtailor.py` — Teamtailor: feed RSS pubblico `jobs.rss` della pagina carriere.
- `backend/searchjob/jobs/sources/ats/workable.py` — Workable: API pubblica del widget della pagina carriere (`/api/v1/widget/accounts/<azienda>`).
- `backend/searchjob/jobs/sources/ats/workday.py` — Adattatore ATS Workday (ricerca pubblica della pagina carriere).

#### `backend/searchjob/jobs/sources/jobspy/`

- `backend/searchjob/jobs/sources/jobspy/__init__.py` — Portali letti come JobSpy (third_party/JobSpy, portato e adattato).
- `backend/searchjob/jobs/sources/jobspy/indeed.py` — Indeed Italia tramite l'API GraphQL dell'app (come JobSpy).

#### `backend/searchjob/mail/`

- `backend/searchjob/mail/__init__.py` — Interfaccia pubblica del modulo: i nomi che gli altri moduli possono usare.
- `backend/searchjob/mail/imap.py` — Lettura IMAP in sola lettura
- `backend/searchjob/mail/models.py` — Tabella dei messaggi di posta già visti.
- `backend/searchjob/mail/replies.py` — Risposte delle aziende
- `backend/searchjob/mail/signals.py` — Riconoscimento locale di rimbalzi e richieste «non contattare» nelle risposte (usato da outreach e rubrica).

#### `backend/searchjob/maintenance/`

- `backend/searchjob/maintenance/__init__.py` — Manutenzione del database
- `backend/searchjob/maintenance/cleanup.py` — Pulizia proposta, mai automatica.
- `backend/searchjob/maintenance/schedule.py` — Manutenzione mensile dal worker
- `backend/searchjob/maintenance/service.py` — Manutenzione del database

#### `backend/searchjob/monitor/`

- `backend/searchjob/monitor/__init__.py` — Monitor in tempo reale (solo amministratore)
- `backend/searchjob/monitor/bus.py` — Buffer in memoria del monitor
- `backend/searchjob/monitor/clean.py` — Pulizia dei soli due testi che il monitor lascia passare
- `backend/searchjob/monitor/failures.py` — Da un'eccezione all'esito d'errore del monitor
- `backend/searchjob/monitor/hooks.py` — Agganci del monitor ai moduli che non possono importarlo (`core`)
- `backend/searchjob/monitor/middleware.py` — Errori non gestiti delle richieste nel monitor
- `backend/searchjob/monitor/safe.py` — Eventi costruiti dal monitor stesso, per chi pubblica dal codice osservato
- `backend/searchjob/monitor/schemas.py` — Eventi del monitor: schemi chiusi (`extra="forbid"`), solo numeri, elenchi chiusi e identificatori nostri.

#### `backend/searchjob/notes/`

- `backend/searchjob/notes/__init__.py` — Appunti: un foglio per profilo, solo locale, mai all'AI.
- `backend/searchjob/notes/api.py` — API degli Appunti: GET/PUT con versione (409 con il testo attuale), cronologia.
- `backend/searchjob/notes/links.py` — Collegamenti degli appunti.
- `backend/searchjob/notes/models.py` — Appunti: Markdown ridotto (grassetto e liste di controllo), versioni giornaliere.
- `backend/searchjob/notes/service.py` — Interfaccia pubblica degli Appunti.

#### `backend/searchjob/notifications/`

- `backend/searchjob/notifications/__init__.py` — Notifiche in app: annunci sopra soglia, risposte, colloqui, solleciti, interventi, riepilogo.
- `backend/searchjob/notifications/models.py` — Tabella delle notifiche in app.
- `backend/searchjob/notifications/service.py` — `notify`: crea una notifica in app.

#### `backend/searchjob/obligations/`

- `backend/searchjob/obligations/__init__.py` — Obblighi di chi riceve NASpI o ADI e registro delle attività di ricerca.
- `backend/searchjob/obligations/journal.py` — Registro delle attività di ricerca
- `backend/searchjob/obligations/models.py` — Obblighi segnati «fatto», convocazioni e promemoria già inviati.
- `backend/searchjob/obligations/public_services.py` — Servizi pubblici e avvisi normativi per chi cerca lavoro.
- `backend/searchjob/obligations/rules.py` — Scadenze degli obblighi dal file `data/obblighi.yaml`
- `backend/searchjob/obligations/service.py` — Calendario, «fatto», convocazioni e promemoria

#### `backend/searchjob/offers/`

- `backend/searchjob/offers/__init__.py` — Confronto offerte e trattativa.
- `backend/searchjob/offers/models.py` — Dettagli di un'offerta
- `backend/searchjob/offers/market.py` — «Rispetto al mercato»: confronta lo stipendio con gli annunci già raccolti per la stessa mansione, vicini e recenti; con troppo pochi annunci dice che non basta e non inventa nulla.
- `backend/searchjob/offers/reference_pay.py` — Stipendio di riferimento ufficiale (T2): lordo mensile medio in Italia per grande gruppo ISCO-08, da Eurostat `earn_ses22_49` (con citazione della fonte).
- `backend/searchjob/offers/negotiate.py` — Bozza di risposta per trattare
- `backend/searchjob/offers/contract.py` — Lettura del contratto o della lettera d'offerta: documenti ammessi, chiamata all'AI, esito salvato.
- `backend/searchjob/offers/contract_rules.py` — Confronto delle voci del contratto con le regole di legge, senza AI.
- `backend/searchjob/offers/service.py` — Tabella del confronto offerte

#### `backend/searchjob/plugins/`

- `backend/searchjob/plugins/__init__.py` — Plugin dichiarativi: ruoli AI, comandi pronti e connettori proposti, senza codice eseguibile.
- `backend/searchjob/plugins/commands.py` — Esegue i comandi dichiarati da un plugin, con errori in italiano.
- `backend/searchjob/plugins/install.py` — Installazione di un plugin da .zip
- `backend/searchjob/plugins/library.py` — Libreria dei plugin `catalog/plugins.yaml`
- `backend/searchjob/plugins/models.py` — Tabella dei plugin installati.

#### `backend/searchjob/privacy/`

- `backend/searchjob/privacy/__init__.py` — Interfaccia pubblica della privacy
- `backend/searchjob/privacy/consent_tokens.py` — Conferme dell'utente come gettoni monouso in memoria.
- `backend/searchjob/privacy/destination.py` — Dove può andare un dato verso l'AI
- `backend/searchjob/privacy/identity_fields.py` — Testo di un documento d'identità verso il cloud
- `backend/searchjob/privacy/pseudonymize.py` — Sostituisce i dati personali con segnaposto stabili prima di inviare testo a un provider cloud.
- `backend/searchjob/privacy/recognizers.py` — Riconoscitori deterministici di dati personali italiani più i valori noti del profilo.
- `backend/searchjob/privacy/sanitize.py` — Pulisce testi esterni (annunci, pagine web) prima che arrivino all'AI e segnala istruzioni nascoste.

#### `backend/searchjob/profiles/`

- `backend/searchjob/profiles/__init__.py` — Interfaccia pubblica del profilo
- `backend/searchjob/profiles/answers.py` — Banca risposte: risposte riutilizzabili alle domande dei form.
- `backend/searchjob/profiles/auto_accept.py` — Proposte automatiche
- `backend/searchjob/profiles/completeness.py` — Cosa manca a profilo e preferenze per una ricerca o un CV.
- `backend/searchjob/profiles/contacts.py` — Contatti per le candidature
- `backend/searchjob/profiles/dates.py` — Date parziali nei formati usati in CV e documenti italiani.
- `backend/searchjob/profiles/delete.py` — Gestione dei profili
- `backend/searchjob/profiles/improvements.py` — Suggerimenti del Profilo (F34)
- `backend/searchjob/profiles/linkedin_review.py` — Revisione di LinkedIn
- `backend/searchjob/profiles/manual.py` — Scheda compilata a mano
- `backend/searchjob/profiles/models.py` — Tabella dei profili con scheda, preferenze e dati personali.
- `backend/searchjob/profiles/preferences.py` — Preferenze di ricerca
- `backend/searchjob/profiles/proposals.py` — Analisi dei documenti con l'AI e proposte di modifica alla scheda, da accettare o rifiutare.
- `backend/searchjob/profiles/protected.py` — Iscrizione alle categorie protette (L.
- `backend/searchjob/profiles/quick_read.py` — Lettura del CV sul PC, senza AI (primo avvio, C8)
- `backend/searchjob/profiles/sheet.py` — Scheda personale: schema JSON Resume esteso con campi italiani.
- `backend/searchjob/profiles/stories.py` — Archivio di storie STAR+R del profilo

#### `backend/searchjob/profiles/imports/`

- `backend/searchjob/profiles/imports/__init__.py` — Profilo da file esterni
- `backend/searchjob/profiles/imports/common.py` — Tipi e aiuti comuni dell'importazione del profilo da file (LinkedIn, Europass)
- `backend/searchjob/profiles/imports/europass.py` — CV Europass dal 2020 (XML «Candidate», anche dentro il PDF dell'editor come `attachment.xml`).
- `backend/searchjob/profiles/imports/europass_export.py` — Scheda → CV Europass XML «Candidate», da caricare nell'editor di europass.europa.eu («Importa CV»).
- `backend/searchjob/profiles/imports/europass_v3.py` — Vecchio CV Europass v3 «SkillsPassport» (fino al 2020), in XML o JSON
- `backend/searchjob/profiles/imports/linkedin.py` — Archivio LinkedIn («Impostazioni → Privacy dei dati → Scarica i tuoi dati»)
- `backend/searchjob/profiles/imports/linkedin_connections.py` — Lettura di `Connections.csv` di LinkedIn, da solo o nello ZIP.
- `backend/searchjob/contacts/linkedin_import.py` — Rete LinkedIn nella rubrica: doppioni, scrittura a lotti e rimozione in blocco.
- `backend/searchjob/profiles/imports/review.py` — Anteprima e scelta delle voci importate

#### `backend/searchjob/quicksearch/`

- `backend/searchjob/quicksearch/__init__.py` — Ricerca veloce: indice FTS5 su annunci, aziende e contatti.
- `backend/searchjob/quicksearch/api.py` — API della ricerca veloce
- `backend/searchjob/quicksearch/dates.py` — Date in parole per Ctrl K (F48)
- `backend/searchjob/quicksearch/index.py` — Indice FTS5 per la ricerca veloce
- `backend/searchjob/quicksearch/sections.py` — Sezioni di Impostazioni e Profilo trovabili da Ctrl K, con i sinonimi (F48).
- `backend/searchjob/quicksearch/service.py` — Ricerca veloce: al massimo 8 risultati per tipo, ordinati con bm25, sempre e solo del profilo indicato.
- `backend/searchjob/quicksearch/text.py` — Testo per i confronti di Ctrl K

#### `backend/searchjob/settings/`

- `backend/searchjob/settings/__init__.py` — Impostazioni globali dell'app
- `backend/searchjob/settings/ai_spend.py` — Spesa AI del mese per provider con il tetto
- `backend/searchjob/settings/keys.py` — Riepilogo delle chiavi API
- `backend/searchjob/settings/keys_daily.py` — Controllo giornaliero gratuito delle chiavi salvate.
- `backend/searchjob/settings/models.py` — Tabella delle impostazioni globali.
- `backend/searchjob/settings/sections.py` — Sezioni delle Impostazioni
- `backend/searchjob/settings/service.py` — Legge e aggiorna le impostazioni globali, con valori di serie per ciò che manca.

#### `backend/searchjob/updates/`

- `backend/searchjob/updates/__init__.py` — Aggiornamento con un clic
- `backend/searchjob/updates/check.py` — C'è una versione nuova? `git fetch` e confronto con il ramo remoto seguito.
- `backend/searchjob/updates/service.py` — Avviso di versione nuova e richiesta di aggiornamento.

#### `backend/searchjob/useractions/`

- `backend/searchjob/useractions/__init__.py` — «Le mie azioni»: registro per profilo delle azioni dell'utente con il loro inverso.
- `backend/searchjob/useractions/models.py` — Tabella delle azioni dell'utente.
- `backend/searchjob/useractions/service.py` — Registro delle azioni annullabili.

#### `catalog/`

- `catalog/aziende_ats.yaml` — Aziende italiane per fornitore ATS (dataset Stapply, CC0), generato da `scripts/stapply_aziende.py`.
- `catalog/connectors.yaml` — Libreria dei connettori MCP proposti (nome, comando, segreti richiesti nella cassaforte).
- `catalog/isco_groups.yaml` — Gruppi ISCO-08 per raggruppare i mestieri nella selezione rapida.
- `catalog/keys.yaml` — Servizi con chiave API: come ottenerla, dove incollarla, cosa permette.
- `catalog/lingue.yaml` — Elenco delle lingue e dei livelli per profilo e CV.
- `catalog/models.yaml` — Catalogo dei modelli AI: provider, prezzi, finestre, ruoli che sanno fare.
- `catalog/patenti.yaml` — Elenco delle patenti e dei patentini scelti dal catalogo.
- `catalog/plugins.yaml` — Libreria dei plugin dichiarativi (ruoli, comandi, connettori) installabili.
- `catalog/portals.yaml` — Portali di lavoro noti (nome, indirizzo, come si usano) per la selezione rapida.
- `catalog/providers.yaml` — Provider AI: tipo, indirizzo di base, come si ottiene la chiave, se è locale.
- `catalog/user_sites.yaml` — Elenco delle fonti dell'utente con esito della classificazione e data di verifica.

#### `data-static/`

- `data-static/aggregator-domains.txt` — Domini di aggregatori e portali da non trattare come siti di aziende.
- `data-static/comuni.json` — Comuni italiani con coordinate, provincia e regione, per distanze e mappa (generato da `scripts/build_comuni.py`).
- `data-static/corsi.yaml` — Corsi gratuiti e finanziati per le lacune di competenza, con fonte e data.
- `data-static/stipendi-riferimento.yaml` — Stipendi di riferimento per mestiere e zona, con fonte, per il confronto delle offerte.

#### `frontend/`

- `frontend/bun.lock` — Versioni esatte delle dipendenze del frontend (bun); mai a mano.
- `frontend/bunfig.toml` — Configurazione di bun per le prove e le dipendenze.
- `frontend/components.json` — Configurazione di shadcn/ui (alias, stile) per aggiungere componenti di base.
- `frontend/index.html` — Pagina unica dell'applicazione: monta React.
- `frontend/openapi-ts.config.ts` — Configurazione del generatore del client TypeScript dall'OpenAPI.
- `frontend/package.json` — Dipendenze e comandi del frontend (sviluppo, build, lint, tipi, prove).
- `frontend/tsconfig.build.json` — Opzioni di TypeScript per la build.
- `frontend/tsconfig.json` — Opzioni di TypeScript del frontend.
- `frontend/tsconfig.node.json` — Opzioni di TypeScript per i file di configurazione di Vite.
- `frontend/vite.config.ts` — https://vitejs.dev/config/

#### `frontend/public/`

- `frontend/public/**` — Icone e immagini statiche servite così come sono.

#### `frontend/scripts/`

- `frontend/scripts/routes.mjs` — Rigenera `routeTree.gen.ts` prima della build, così una rotta nuova non fa fallire il controllo dei tipi.

#### `frontend/src/`

- `frontend/src/index.css` — Stili globali: Tailwind, caratteri incorporati e base del tema.
- `frontend/src/main.tsx` — Punto d'ingresso: client delle query, router, notifiche e blocco in caso di errore.
- `frontend/src/routeTree.gen.ts` — Albero delle rotte generato da TanStack Router: mai a mano.
- `frontend/src/utils.ts` — Ricava il testo italiano di un errore dell'API per i messaggi.
- `frontend/src/vite-env.d.ts` — / <reference types="vite/client" />

#### `frontend/src/assets/fonts/`

- `frontend/src/assets/fonts/*` — Caratteri Inter e Geist Mono incorporati (licenza OFL accanto): l'app non scarica nulla da fuori.

#### `frontend/src/client/`

- `frontend/src/client/**` — Client TypeScript dell'API, generato da `scripts/client.sh` dall'OpenAPI del backend: mai a mano.

#### `frontend/src/components/Actions/`

- `frontend/src/components/Actions/*` — Sorveglia le azioni dell'utente e apre l'indagine quando una non riesce.

#### `frontend/src/components/Admin/`

- `frontend/src/components/Admin/*` — Gestione degli utenti per l'amministratore: elenco, aggiunta, modifica, cancellazione.

#### `frontend/src/components/AgentErrors/`

- `frontend/src/components/AgentErrors/*` — Pagina Errori: errori degli agenti con le regole apprese e il registro di sviluppo.

#### `frontend/src/components/Applications/`

- `frontend/src/components/Applications/*` — Candidature: elenco e schede, anteprima dell'invio e conferma, anteprima della lettera, solleciti, candidatura veloce.

#### `frontend/src/components/Assistant/`

- `frontend/src/components/Assistant/*` — Assistente: chat con strumenti in sola lettura e simulazione di colloquio.

#### `frontend/src/components/Auth/`

- `frontend/src/components/Auth/*` — Accesso: schermate di login e di registrazione.

#### `frontend/src/components/Box/`

- `frontend/src/components/Box/*` — Riquadro di pagina con la tinta per significato (tempo, valutazione, ricerche).

#### `frontend/src/components/Collaudo/`

- `frontend/src/components/Collaudo/*` — Finestra del collaudo (solo amministratore): voci, esiti, prove, schermate e flusso in diretta.

#### `frontend/src/components/Common/`

- `frontend/src/components/Common/*` — Pezzi condivisi dell'interfaccia: intestazione di pagina, stati vuoto/caricamento/errore, tabelle, selettori di profilo, barre di avviso (offline, aggiornamento, manutenzione), cassaforte e blocco schermo.

#### `frontend/src/components/Companies/`

- `frontend/src/components/Companies/*` — Aziende: candidature spontanee alle aziende vicine, ricerca e coda manuale.

#### `frontend/src/components/Connectors/`

- `frontend/src/components/Connectors/*` — Collegamenti ai servizi esterni (MCP): elenco e stato.

#### `frontend/src/components/Contacts/`

- `frontend/src/components/Contacts/*` — Rubrica: contatti, legami, promemoria «risentirsi», chi conosco in un'azienda.

#### `frontend/src/components/CvStudio/`

- `frontend/src/components/CvStudio/*` — Studio del CV: versioni, modifica, anteprima del PDF, verifica di fedeltà e controlli ATS.

#### `frontend/src/components/Dashboard/`

- `frontend/src/components/Dashboard/*` — Panoramica: agenda, da fare oggi, imbuto, tendenze, totali, annunci migliori, attività ed errori.

#### `frontend/src/components/Insights/`

- `frontend/src/components/Insights/*` — Risultati: analisi degli esiti delle candidature, distribuzione dei voti, proposte di miglioramento.

#### `frontend/src/components/Jobs/`

- `frontend/src/components/Jobs/*` — Annunci: elenco, filtri, scheda, mappa, confronto, ricerche salvate, valutazione e allegati.

#### `frontend/src/components/Jobs/NewSearch/`

- `frontend/src/components/Jobs/NewSearch/NewSearchDialog.tsx` — Finestra «Nuova ricerca»
- `frontend/src/components/Jobs/NewSearch/SavedSearchesMenu.tsx` — «Le mie ricerche» (F12)
- `frontend/src/components/Jobs/NewSearch/SearchEvents.tsx` — Eventi della ricerca, fonte per fonte, in diretta (F16)
- `frontend/src/components/Jobs/NewSearch/draft.ts` — Bozza della «Nuova ricerca» (F12, F13)
- `frontend/src/components/Jobs/NewSearch/fields.tsx` — Pezzi della finestra «Nuova ricerca»

#### `frontend/src/components/Levels/`

- `frontend/src/components/Levels/*` — Selettore a quattro livelli («Non conta · Poco · Conta · Molto») per l'importanza dei criteri.

#### `frontend/src/components/Monitor/`

- `frontend/src/components/Monitor/*` — Finestra del Monitor (amministratore): eventi in tempo reale con frasi italiane composte dai campi chiusi.

#### `frontend/src/components/MyActions/`

- `frontend/src/components/MyActions/*` — Elenco delle azioni recenti dell'utente e loro esito.

#### `frontend/src/components/Notes/`

- `frontend/src/components/Notes/*` — Appunti locali: elenco, editor, collegamenti agli annunci e ai contatti.

#### `frontend/src/components/Notices/`

- `frontend/src/components/Notices/*` — Avvisi dell'app: pulsante, pannello e collegamenti alle pagine interessate.

#### `frontend/src/components/Obligations/`

- `frontend/src/components/Obligations/*` — Obblighi NASpI/ADI, registro delle ricerche e servizi pubblici.

#### `frontend/src/components/Offers/`

- `frontend/src/components/Offers/*` — Offerte: confronto e trattativa.

#### `frontend/src/components/Onboarding/`

- `frontend/src/components/Onboarding/*` — Primo avvio guidato: CV, scelta dell'AI e dei dati, desideri.

#### `frontend/src/components/Palette/`

- `frontend/src/components/Palette/*` — Palette dei comandi (ricerca veloce, scorciatoie da tastiera).

#### `frontend/src/components/Pending/`

- `frontend/src/components/Pending/*` — Elenco degli utenti in attesa di approvazione.

#### `frontend/src/components/Preferences/`

- `frontend/src/components/Preferences/*` — Preferenze di ricerca: zona, tragitto, contratto, stipendio, ruoli e altri filtri, con bozza e salvataggio.

#### `frontend/src/components/Profile/`

- `frontend/src/components/Profile/*` — Profilo: scheda, esperienze, formazione, competenze, documenti, controlli, importazioni LinkedIn e Europass.

#### `frontend/src/components/Settings/`

- `frontend/src/components/Settings/*` — Impostazioni: AI e chiavi, ruoli e modelli, posta, connettori, plugin, manutenzione, sicurezza, sistema.

#### `frontend/src/components/Settings/fields/`

- `frontend/src/components/Settings/fields/ai.ts` — Campi della sezione «Intelligenza artificiale» delle Impostazioni (indice in ../settingsFields.ts).
- `frontend/src/components/Settings/fields/avanzate.ts` — Campi della sezione «Avanzate» delle Impostazioni (indice in ../settingsFields.ts).
- `frontend/src/components/Settings/fields/builders.ts` — Tipi e costruttori dei campi delle Impostazioni, condivisi dai file di ogni sezione.
- `frontend/src/components/Settings/fields/candidature.ts` — Campi della sezione «Candidature» delle Impostazioni (indice in ../settingsFields.ts).
- `frontend/src/components/Settings/fields/calendario.ts` — Gruppo «Calendario» della sezione «Candidature»: il feed è del profilo, la sua scheda è `CalendarFeedCard`.
- `frontend/src/components/Settings/fields/connettori.ts` — Campi della sezione «Connettori» delle Impostazioni (indice in ../settingsFields.ts).
- `frontend/src/components/Settings/fields/generale.ts` — Campi della sezione «Generale» delle Impostazioni (indice in ../settingsFields.ts).
- `frontend/src/components/Settings/fields/notifiche.ts` — Campi della sezione «Notifiche» delle Impostazioni (indice in ../settingsFields.ts).
- `frontend/src/components/Settings/fields/ricerca.ts` — Campi della sezione «Ricerca annunci» delle Impostazioni (indice in ../settingsFields.ts).
- `frontend/src/components/Settings/fields/sicurezza.ts` — Campi della sezione «Account e sicurezza» delle Impostazioni (indice in ../settingsFields.ts).
- `frontend/src/components/Settings/fields/sistema.ts` — Campi della sezione «Sistema» delle Impostazioni

#### `frontend/src/components/Sidebar/`

- `frontend/src/components/Sidebar/*` — Barra laterale: voci di navigazione, utente e firma.

#### `frontend/src/components/Sources/`

- `frontend/src/components/Sources/*` — Fonti degli annunci: elenco, proposte, aggiunta a mano, limiti, dati grezzi e «Dal tuo elenco».

#### `frontend/src/components/Tasks/`

- `frontend/src/components/Tasks/*` — Attività in corso: pulsante, avanzamento e stato dei lavori lunghi.

#### `frontend/src/components/UserSettings/`

- `frontend/src/components/UserSettings/*` — Impostazioni dell'utente: dati, password, cancellazione dell'account.

#### `frontend/src/components/Vote/`

- `frontend/src/components/Vote/*` — Voto di un annuncio: quadrante, etichetta e soglia scelta.

#### `frontend/src/components/ui/`

- `frontend/src/components/ui/*` — Mattoni di base dell'interfaccia (shadcn/ui su Radix): pulsante, finestra, tabella, menu, schede e simili, senza logica di SearchJob.

#### `frontend/src/hooks/`

- `frontend/src/hooks/autosave.ts` — Salvataggio automatico di un testo
- `frontend/src/hooks/useActiveProfile.ts` — Profilo attivo scelto dall'utente, ricordato tra le visite.
- `frontend/src/hooks/useAuth.ts` — Accesso: utente corrente, login, uscita e login automatico.
- `frontend/src/hooks/useAutosave.ts` — Salvataggio automatico di un campo di testo (schema di Notes/useNoteSync.ts).
- `frontend/src/hooks/useCopyToClipboard.ts` — source: https://usehooks-ts.com/react-hook/use-copy-to-clipboard
- `frontend/src/hooks/useCustomToast.ts` — Messaggi di conferma ed errore uniformi (toast).
- `frontend/src/hooks/useDebounced.ts` — Valore che segue l'originale solo dopo `ms` senza cambi
- `frontend/src/hooks/useExpert.ts` — Modalità esperta: «Mostra dettagli tecnici» in Impostazioni › Generale.
- `frontend/src/hooks/useFocusReturn.ts` — Fuoco a chi ha aperto (G15)
- `frontend/src/hooks/useLiveStream.ts` — Lettore SSE comune (Monitor e Collaudo).
- `frontend/src/hooks/useMobile.ts` — Punti di rottura della barra laterale (grafica 2026-11-10 §4)
- `frontend/src/hooks/useMultiUser.ts` — Modalità «più utenti»
- `frontend/src/hooks/useOnline.ts` — Collegamento con il server
- `frontend/src/hooks/useSaveStatus.ts` — Stato dell'ultimo salvataggio automatico, condiviso da tutta l'app
- `frontend/src/hooks/useSavedSearches.ts` — Ricerche salvate degli Annunci
- `frontend/src/hooks/useSignupOpen.ts` — Chiede al server se la registrazione di nuovi utenti è aperta.

#### `frontend/src/lib/`

- `frontend/src/lib/actionLog.ts` — Controllo di ogni azione
- `frontend/src/lib/agenda.ts` — Testi dell'agenda del Pannello e della spesa AI nella barra di stato
- `frontend/src/lib/apiErrors.ts` — Gestore globale degli errori delle richieste (QueryCache / MutationCache).
- `frontend/src/lib/bookmarklet.ts` — Pulsante «Salva in SearchJob» per i preferiti
- `frontend/src/lib/breadcrumbs.ts` — «Dove sei» nella testata
- `frontend/src/lib/cancel.ts` — Attese e letture in corso legate alla sessione (F14)
- `frontend/src/lib/dateWords.ts` — Data e ora in parole italiane per l'intestazione («Giovedì 3 dicembre 2026 · 10:42»), sempre a ora di Roma.
- `frontend/src/lib/dates.ts` — Date e orari per l'utente
- `frontend/src/lib/download.ts` — Scarica un documento dall'API come file.
- `frontend/src/lib/drafts.ts` — Bozze che non perdono testo (F2, F3, F13).
- `frontend/src/lib/errorText.ts` — Un solo modo di trasformare un errore in una frase per l'utente.
- `frontend/src/lib/italian.ts` — Testi in italiano comuni alle pagine
- `frontend/src/lib/jobFilters.ts` — Filtri degli Annunci, gemelli di backend/searchjob/jobs/saved_filters.py
- `frontend/src/lib/jobMap.ts` — Mappa degli annunci: fasce di colore per tempo di tragitto e punti raggruppati per comune.
- `frontend/src/lib/notices.ts` — Un solo avviso per errore
- `frontend/src/lib/pageTransition.ts` — Passaggio animato (View Transition) solo quando cambia la pagina.
- `frontend/src/lib/pendingDelete.ts` — Elimina con Annulla (F35)
- `frontend/src/lib/queryKeys.ts` — Chiavi di cache condivise (F1, F11)
- `frontend/src/lib/recentPages.ts` — Pagine recenti per Ctrl K (F48)
- `frontend/src/lib/shortcuts.ts` — Scorciatoie da tastiera
- `frontend/src/lib/sse.ts` — Legge un flusso SSE da una POST autenticata (EventSource non sa fare POST né mandare l'header di accesso).
- `frontend/src/lib/utils.ts` — Unisce i nomi di classe CSS (`cn`: clsx e tailwind-merge).
- `frontend/src/lib/vote.ts` — Voto da 1 a 10 derivato dal punteggio 0-100.
- `frontend/src/lib/waitTask.ts` — Aspetta la fine di un lavoro lungo del server, con annullamento.
- `frontend/src/lib/workOptions.ts` — Elenchi comuni a Preferenze e Offerte

#### `frontend/src/routes/`

- `frontend/src/routes/**` — Rotte (TanStack Router): ogni file è una pagina o un contenitore e monta i componenti; l'elenco delle pagine è nel blocco generato.

#### `frontend/src/styles/`

- `frontend/src/styles/*` — Colori e misure del tema (`tokens.css`, unica fonte di colori) e tinte dei riquadri.

#### `frontend/src/vendor/leaflet/`

- `frontend/src/vendor/leaflet/**` — Leaflet 1.9.4 (BSD-2) copiato per la mappa degli annunci, con LICENSE e SOURCE.md; caricato a richiesta.

#### `frontend/src/vendor/leaflet.markercluster/`

- `frontend/src/vendor/leaflet.markercluster/**` — Leaflet.markercluster 2.0.0 (MIT) copiato: raggruppa i punti vicini sulla mappa.

#### `roles/_template/`

- `roles/*/role.yaml` — Dichiara il ruolo AI: nome, etichetta e gruppo in italiano, formato dell'uscita, limiti, modelli ammessi.
- `roles/*/system.md` — Prompt di sistema del ruolo: chi è, cosa deve e non deve fare. È contenuto, non commento.

#### `roles/assistente/skills/`

- `roles/**/skills/*.md` — Istruzioni aggiuntive del ruolo per un compito preciso, caricate solo quando servono.

#### `roles/copywriter/templates/spontanea/`

- `roles/copywriter/templates/**` — Modelli di lettera per la candidatura spontanea, uno per settore (commercio, logistica, produzione, ristorazione, sanità, ufficio, generico).

#### `roles/estrattore/`

- `roles/estrattore/nuextract.Modelfile` — Ricetta Ollama per creare il modello NuExtract locale usato dall'Estrattore.

#### `scripts/`

- `scripts/avvio_passi.py` — Passi dell'avvio con doppio clic che si possono saltare, usato da scripts/windows/passi.ps1.
- `scripts/setup_env.py` — Configurazione automatica per l'avvio con doppio clic (Windows, ma funziona ovunque).

#### `scripts/windows/`

- `scripts/windows/aggiorna.ps1` — Aggiornamento con un clic: annota la versione attuale, copia `data\`, scarica la versione nuova, dipendenze, migrazioni, interfaccia; se un passo fallisce torna com'era.
- `scripts/windows/avvia.ps1` — Avvio su Windows: prepara uv, bun e Chromium, configura `.env`, ricostruisce l'interfaccia se cambiata, copia `data\`, migra il database, avvia il server e apre il browser.
- `scripts/windows/ferma.ps1` — Spegnimento pulito: segnala lo stop al server e aspetta che chiuda.
- `scripts/windows/passi.ps1` — Passi dell'avvio con tempi nel registro e salto dei passi non necessari (decide `scripts/avvio_passi.py`).

## Elenco generato

<!-- GENERATO:INIZIO (scripts/genera_mappa.py, non modificare a mano) -->
### File del runtime (nome e righe)

- `./` — 2 file, 9 righe: Avvia SearchJob.bat (5), Ferma SearchJob.bat (4)
- `backend/` — 3 file, 3398 righe: alembic.ini (71), pyproject.toml (124), uv.lock (3203)
- `backend/searchjob/` — 7 file, 517 righe: __init__.py (0), __main__.py (42), crud.py (59), initial_data.py (23), main.py (111), models.py (156), utils.py (126)
- `backend/searchjob/actions/` — 4 file, 484 righe: __init__.py (1), investigate.py (139), models.py (29), service.py (315)
- `backend/searchjob/affinity/` — 6 file, 742 righe: __init__.py (26), api.py (75), model.py (104), models.py (20), service.py (157), skills.py (360)
- `backend/searchjob/affinity/data/` — 1 file, 5 righe: competenze.yaml (5)
- `backend/searchjob/agent_errors/` — 6 file, 635 righe: __init__.py (1), api.py (164), devlog.py (86), models.py (41), rules.py (46), service.py (297)
- `backend/searchjob/agent_errors/data/` — 1 file, 34 righe: kinds.yaml (34)
- `backend/searchjob/ai/` — 16 file, 1824 righe: __init__.py (0), catalog.py (38), configs.py (163), estimate.py (65), first_choice.py (69), first_choice_view.py (131), jsonutil.py (53), keycheck.py (120), models.py (84), preferred.py (38), recommend.py (67), reserve.py (97), role_status.py (34), roles.py (59), runner.py (752), subscription.py (54)
- `backend/searchjob/ai/providers/` — 7 file, 658 righe: __init__.py (0), anthropic.py (83), base.py (97), claude_cli.py (223), nuextract.py (143), openai_compat.py (88), schema_strict.py (24)
- `backend/searchjob/alembic/` — 3 file, 122 righe: README (1), env.py (96), script.py.mako (25)
- `backend/searchjob/alembic/versions/` — 131 file, 5940 righe: .keep (0), 0001_users.py (44), 0002_vault.py (40), 0003_tasks.py (50), 0004_profiles.py (46), 0005_ai.py (78), 0006_documents.py (59), 0007_proposals.py (46), 0008_findings.py (47), 0009_answers.py (48), 0010_generated_cv.py (47), 0011_jobs.py (70), 0012_applications.py (85), 0013_review_fixes.py (46), 0014_sources.py (65), 0015_imap.py (37), 0016_deep.py (33), 0017_search_run.py (50), 0018_learning.py (41), 0019_phase2_debt.py (43), 0020_app_settings.py (41), 0021_form_apply.py (33), 0022_replies.py (50), 0023_followup.py (35), 0024_interview_prep.py (35), 0025_notifications.py (46), 0026_assistant.py (63), 0027_feedback.py (45), 0028_connectors.py (49), 0029_plugins.py (43), 0030_dev_mode.py (33), 0031_dev_change.py (47), 0032_review_fixes.py (41), 0033_staleness.py (45), 0034_requirements.py (41), 0035_minimi_malus.py (33), 0036_limiti_fonti.py (39), 0037_ricette_fonti.py (58), 0038_contatti_annunci.py (45), 0039_recensioni.py (59), 0040_fonti_concorsi.py (28), 0041_fonte_agenzie.py (28), 0042_bonus_protetti.py (36), 0043_cv_parole_chiave.py (43), 0044_clausola_traduzioni.py (40), 0045_storie_debrief.py (68), 0046_aziende.py (64), 0047_aziende_contatti_invii.py (97), 0048_coda_spontanee.py (56), 0049_spontanee_impostazioni.py (41), 0050_esperimenti.py (64), 0051_proposte_risultati.py (55), 0052_commento_risultati.py (33), 0053_mansioni_requisiti.py (41), 0054_traduzione_cv_profilo.py (38), 0055_contatti.py (117), 0056_appunti.py (75), 0057_revisione_fase6.py (41), 0058_contatti_non_uguali.py (33), 0059_minori_fase5.py (46), 0060_tetto_cerca_con_il_sistema.py (28), 0061_scelte_proposte_catalogo.py (42), 0062_chiavi_api.py (124), 0063_ruoli_configurazioni_riserva.py (56), 0064_errori_agenti.py (57), 0065_abbonamento_proprietario.py (33), 0066_tragitti.py (43), 0067_offerte.py (42), 0068_corsi.py (69), 0069_obblighi.py (81), 0070_riassunto_corsi.py (33), 0071_prezzi_carburante.py (35), 0072_registro_azioni.py (57), 0073_avanzamento_task.py (35), 0074_fasi_documento.py (35), 0075_proposte_automatiche.py (39), 0076_impronta_cv.py (33), 0077_lettera_profilo.py (60), 0078_dettagli_tecnici.py (33), 0079_scopo_cv.py (37), 0080_lettura_documenti.py (35), 0081_lotto_caricamento.py (35), 0082_impostazioni_cv.py (33), 0083_bozza_offerta.py (35), 0084_registrazione_chiusa.py (33), 0085_indice_task_updated_at.py (33), 0086_ricerca_veloce_fts5.py (54), 0087_affinita_locale.py (59), 0088_segnali_annuncio_fantasma.py (39), 0089_soglia_affinita_tarata.py (26), 0090_utente_unico.py (33), 0091_giro_iniziale.py (33), 0092_token_di_cache_nelle_chiamate_ai.py (35), 0093_giorni_di_avviso_per_le_scadenze.py (33), 0094_ricerche_salvate.py (45), 0095_data_di_salvataggio_degli_annunci.py (33), 0096_contatti_come_crm.py (35), 0097_pulizia_dati_vecchi.py (33), 0098_tetto_pagine_modello_locale.py (35), 0099_tetto_pagine_browser.py (31), 0100_allegati_annunci.py (29), 0101_provider_liberi.py (34), 0102_identita_risposta_no.py (29), 0103_dove_analizzato.py (24), 0104_azioni_utente.py (47), 0105_soglia_voto_livelli.py (76), 0106_ricerche_salvate_complete.py (45), 0107_candidature_nota_colloquio.py (41), 0108_registro_modifiche.py (48), 0109_registro_invii_cloud.py (39), 0111_ritmo_richieste_lista_vuota.py (41), 0112_fonte_non_risponde.py (28), 0113_impara_un_sito.py (50), 0114_durata_colloquio.py (33), 0115_formato_date_utente.py (28), 0116_aziende_cv_agenzie.py (67), 0117_contatti_origine.py (28), 0118_lettura_contratto.py (54), 0119_corsi_su_misura.py (44), 0120_ricette_dei_moduli.py (77), 0121_feed_calendario.py (41), 0126_cancello_invio.py (55), 0127_referente_email.py (33), 0128_aziende_preferite.py (52), 0129_alias_risposte.py (48), 0130_indagine_online.py (98), 0131_esito_invio.py (29), 0132_apprendimento.py (33), 0133_andamento_invio.py (34), 0134_informativa.py (33), 0135_accensione.py (22)
- `backend/searchjob/api/` — 3 file, 175 righe: __init__.py (0), deps.py (85), main.py (90)
- `backend/searchjob/api/mcp_server/` — 7 file, 866 righe: __init__.py (1), codes.py (88), context.py (134), read_tools.py (223), send_tools.py (179), server.py (164), write_tools.py (77)
- `backend/searchjob/api/routes/` — 68 file, 8999 righe: __init__.py (0), actions.py (79), agencies.py (110), ai_cloud_log.py (33), ai_configs.py (99), ai_estimate.py (20), ai_settings.py (240), app_settings.py (159), applications.py (549), assistant.py (232), auto_send.py (128), backup.py (38), calendar_feed.py (87), career.py (36), catalog.py (74), catalog_setup.py (37), collaudo.py (454), companies.py (270), concorsi.py (54), connectors.py (145), contacts.py (414), contacts_crm.py (71), courses.py (116), cv.py (86), cv_studio.py (216), devmode.py (162), documents.py (379), find_sources.py (171), findings.py (45), inquiry.py (85), insights.py (163), job_attachments.py (158), job_compare.py (28), jobmap.py (17), jobs.py (293), keys.py (204), letters.py (88), login.py (146), maintenance.py (94), mcp_config.py (26), monitor.py (143), notifications.py (45), obligations.py (129), offers.py (218), plugins.py (106), private.py (63), profile_data.py (147), profile_import.py (200), profiles.py (72), proposals.py (64), saved_searches.py (148), search_estimate.py (129), settings_changes.py (52), sheet_items.py (79), sources.py (254), sources_counts.py (21), sources_learn.py (227), sources_learn_ctl.py (149), sources_limits.py (63), sources_raw.py (79), stories.py (100), tasks.py (165), updates.py (35), uploads.py (61), useractions.py (76), users.py (262), utils.py (39), vault.py (67)
- `backend/searchjob/applications/` — 34 file, 4029 righe: __init__.py (47), accounts.py (15), active_time.py (45), auto_apply.py (261), calendar_feed.py (123), calendar_token.py (52), channel.py (52), claims.py (153), export.py (83), final_check.py (143), followup.py (306), gate.py (340), ics.py (91), interview.py (84), letter.py (156), mail_accounts.py (26), mail_check.py (77), mailer.py (98), models.py (91), outside.py (58), preview.py (105), privacy_note.py (51), profile_letter.py (181), quick_apply.py (375), redact.py (166), selector.py (172), send.py (112), sent_outcome.py (162), service.py (38), sfl.py (53), snapshot.py (30), stops.py (57), stories.py (109), summary.py (117)
- `backend/searchjob/applications/forms/` — 20 file, 3611 righe: __init__.py (1), agent.py (220), captcha.py (79), consent.py (161), drift.py (151), fields.py (193), first_recipe.py (104), learning.py (79), locators.js (80), locators.py (49), mapping.py (29), models.py (47), network.py (105), outcome.py (171), recipe.py (286), relearn.py (227), replay.py (333), run.py (712), snapshot.py (132), widgets.py (452)
- `backend/searchjob/assistant/` — 7 file, 556 righe: __init__.py (1), chat.py (70), feedback.py (15), interview_sim.py (104), models.py (29), status.py (112), tools.py (225)
- `backend/searchjob/assistant/devmode/` — 8 file, 634 righe: __init__.py (2), agent.py (86), available.py (36), models.py (27), policy.py (98), rollback.py (52), run.py (114), worktree.py (219)
- `backend/searchjob/catalog/` — 12 file, 1091 righe: __init__.py (16), builtin.py (128), connector_setup.py (283), connectors.py (114), decisions.py (56), email.py (19), files.py (46), portals.py (19), providers.py (14), registry.py (134), system_search.py (207), user_sites.py (55)
- `backend/searchjob/checks/` — 3 file, 178 righe: __init__.py (0), models.py (18), rules.py (160)
- `backend/searchjob/classifications/` — 1 file, 131 righe: __init__.py (131)
- `backend/searchjob/classifications/data/` — 3 file, 1887 righe: ateco2025.csv (1048), ateco_ccnl.yaml (25), cp2021.csv (814)
- `backend/searchjob/collaudo/` — 12 file, 1684 righe: __init__.py (81), evidence.py (90), git.py (230), journal.py (85), key.py (64), ledger.py (94), lock.py (64), schemas.py (228), shots.py (76), states.py (187), store.py (356), view.py (129)
- `backend/searchjob/commute/` — 6 file, 659 righe: __init__.py (1), fuel.py (102), models.py (31), routing.py (257), service.py (119), transit.py (149)
- `backend/searchjob/companies/` — 14 file, 1312 righe: __init__.py (9), agency.py (43), auto_find.py (47), dedup.py (53), exclusions.py (105), find.py (79), letter.py (109), manual_queue.py (34), models.py (116), outreach.py (386), overview.py (185), preferred.py (48), sectors.py (56), service.py (42)
- `backend/searchjob/companies/data/` — 1 file, 74 righe: sectors.yaml (74)
- `backend/searchjob/companies/finders/` — 5 file, 150 righe: __init__.py (1), manual.py (23), osm.py (48), places.py (48), websearch.py (30)
- `backend/searchjob/connectors/` — 4 file, 172 righe: __init__.py (1), mcp_client.py (92), models.py (21), service.py (58)
- `backend/searchjob/contacts/` — 10 file, 1119 righe: __init__.py (1), actions.py (104), backfill.py (46), cleanup.py (94), crm.py (76), ingest.py (141), linkedin_import.py (152), models.py (72), reminders.py (41), service.py (392)
- `backend/searchjob/core/` — 29 file, 2449 righe: __init__.py (0), actor.py (42), audit.py (23), backup.py (210), browser.py (44), clock.py (33), config.py (102), db.py (69), dbcheck.py (89), errors.py (75), extcache.py (60), files.py (46), itdates.py (33), keyguard.py (136), keys.py (170), keys_models.py (60), logs.py (102), paths.py (10), redact.py (51), restart.py (27), security.py (44), slow_writes.py (34), startup.py (35), synced.py (149), sysinfo.py (58), task_labels.py (16), tasks.py (420), throttle.py (33), vault.py (278)
- `backend/searchjob/courses/` — 7 file, 647 righe: __init__.py (17), extract.py (100), models.py (49), score.py (76), search.py (203), suggest.py (124), summary.py (78)
- `backend/searchjob/courses/data/` — 1 file, 10 righe: pesi.yaml (10)
- `backend/searchjob/cv/` — 19 file, 2013 righe: __init__.py (22), ats.py (154), ats_pdf.py (114), docx.py (72), enrich.py (154), fidelity.py (454), keywords.py (116), models.py (32), privacy_clause.py (27), quality.py (120), refresh.py (100), render.py (195), self_facts.py (45), service.py (63), settings.py (88), tailor.py (61), text.py (50), translate.py (107), versions.py (39)
- `backend/searchjob/cv/data/` — 2 file, 73 righe: ats_rules.yaml (28), quality_rules.yaml (45)
- `backend/searchjob/cv/templates/` — 8 file, 629 righe: _moderno.css (422), ats.html.j2 (41), europass.html.j2 (36), lettera.html.j2 (17), moderno.html.j2 (50), privacy_clause.en.md (1), privacy_clause.it.md (1), stampa.html.j2 (61)
- `backend/searchjob/dashboard/` — 7 file, 620 righe: __init__.py (1), agenda.py (79), api.py (41), avvisi.py (118), keys.py (49), menu.py (24), service.py (308)
- `backend/searchjob/documents/` — 19 file, 2075 righe: __init__.py (103), attachments.py (82), classify.py (89), consent.py (103), extract.py (9), fetched.py (48), filecheck.py (170), identity.py (124), ingest.py (276), layout.py (194), manage.py (117), merge.py (22), models.py (49), naming.py (42), ocr.py (75), pairing.py (49), pdfcheck.py (298), preprocess.py (82), vision.py (143)
- `backend/searchjob/documents/data/` — 1 file, 143 righe: tipi.yaml (143)
- `backend/searchjob/documents/mrz/` — 8 file, 2790 righe: __init__.py (19), geometry.py (242), image.py (787), imageproc.py (702), ocr.py (199), pdf.py (32), pipeline.py (90), text.py (719)
- `backend/searchjob/documents/readers/` — 9 file, 777 righe: __init__.py (46), base.py (23), containers.py (55), credentials.py (83), filetype.py (71), images.py (21), office.py (82), pdf.py (126), sheets.py (270)
- `backend/searchjob/email-templates/` — 3 file, 0 righe: new_account.html (0), reset_password.html (0), test_email.html (0)
- `backend/searchjob/inquiry/` — 10 file, 2073 righe: __init__.py (30), fidelity.py (207), handoff.py (214), models.py (58), policy.py (244), relevance.py (146), service.py (705), subjects.py (89), synthesis.py (198), types.py (182)
- `backend/searchjob/inquiry/collectors/` — 14 file, 1365 righe: __init__.py (27), common.py (119), glassdoor.py (35), hn.py (50), indeed.py (38), local.py (50), news.py (54), official.py (139), pages.py (419), person.py (35), places.py (160), reddit.py (90), search.py (111), trustpilot.py (38)
- `backend/searchjob/inquiry/data/` — 3 file, 104 righe: alarm_terms.yaml (17), private_terms.yaml (63), review_sites.yaml (24)
- `backend/searchjob/insights/` — 12 file, 1266 righe: __init__.py (1), advice.py (174), compare.py (104), experiments.py (171), learning.py (75), metrics.py (196), models.py (39), proposals.py (175), report.py (257), service.py (7), stats.py (37), weekly.py (30)
- `backend/searchjob/insights/data/` — 2 file, 30 righe: experiments.yaml (22), soglie.yaml (8)
- `backend/searchjob/jobmap/` — 2 file, 64 righe: __init__.py (1), service.py (63)
- `backend/searchjob/jobs/` — 68 file, 10361 righe: __init__.py (260), adapter_sources.py (72), age_limit.py (44), antibot.py (139), ats.py (42), backfill.py (34), ccnl.py (123), classify.py (104), clean.py (52), compare.py (67), concorsi.py (204), contacts.py (278), criteria.py (119), deadlines.py (56), dedup.py (238), discovery.py (82), domains.py (86), embedded_json.py (274), endpoint_probe.py (153), esco.py (158), esco_fetch.py (281), esco_install.py (494), export.py (77), feeds.py (127), find_sources.py (388), freshness.py (72), geo.py (87), htmlreduce.py (51), json_jobs.py (99), keycheck.py (101), learning.py (279), legal.py (48), levels.py (146), limits.py (197), manual.py (294), models.py (183), occupation.py (33), photo.py (38), protected.py (39), rawdata.py (263), recipe.py (185), recipe_learn.py (110), recipe_repair.py (109), related_roles.py (114), render.py (433), reputation.py (109), requirements.py (93), requirements_check.py (126), reviews.py (58), rules.py (125), salary.py (199), saved_filters.py (66), saved_search.py (69), scam.py (117), score.py (202), search.py (538), service.py (28), site_learn_run.py (348), site_learning.py (96), site_session.py (103), site_survey.py (287), sitemap.py (187), source_failures.py (37), staleness.py (124), vat.py (167), vote.py (29), webpolicy.py (302), websearch.py (118)
- `backend/searchjob/jobs/data/` — 10 file, 604 righe: agencies.yaml (48), api_catalog.yaml (72), blocked_portals.yaml (72), ccnl.yaml (20), fisco_2026.yaml (62), legal_it.yaml (31), minimi.yaml (47), nuts3_it.yaml (111), requirements_rules.yaml (71), scam_rules.yaml (70)
- `backend/searchjob/jobs/sources/` — 26 file, 2990 righe: __init__.py (239), adzuna.py (64), agency_jsonld.py (165), arbeitnow.py (44), base.py (112), discards.py (139), email_alert.py (208), eures.py (257), extract_ai.py (280), gu_concorsi.py (86), himalayas.py (68), hn_hiring.py (71), inpa.py (119), jobicy.py (64), jooble.py (51), jsonld.py (410), pay.py (29), public_endpoint.py (59), recipe_page.py (182), reddit.py (59), remote_common.py (41), remoteok.py (60), remotive.py (47), url_place.py (41), weworkremotely.py (61), windows.py (34)
- `backend/searchjob/jobs/sources/ats/` — 20 file, 920 righe: __init__.py (60), ashby.py (44), bamboohr.py (31), breezy.py (33), common.py (14), companies.py (43), detect.py (105), factorial.py (75), greenhouse.py (20), inrecruiting.py (33), join.py (134), lever.py (32), manatal.py (46), personio.py (28), pinpoint.py (40), recruitee.py (40), smartrecruiters.py (34), teamtailor.py (46), workable.py (31), workday.py (31)
- `backend/searchjob/jobs/sources/jobspy/` — 2 file, 173 righe: __init__.py (5), indeed.py (168)
- `backend/searchjob/mail/` — 5 file, 478 righe: __init__.py (14), imap.py (96), models.py (10), replies.py (330), signals.py (28)
- `backend/searchjob/maintenance/` — 4 file, 604 righe: __init__.py (34), cleanup.py (177), schedule.py (92), service.py (301)
- `backend/searchjob/monitor/` — 8 file, 742 righe: __init__.py (52), bus.py (229), clean.py (57), failures.py (30), hooks.py (51), middleware.py (53), safe.py (54), schemas.py (216)
- `backend/searchjob/notes/` — 5 file, 445 righe: __init__.py (1), api.py (148), links.py (143), models.py (39), service.py (114)
- `backend/searchjob/notifications/` — 5 file, 389 righe: __init__.py (1), models.py (15), reminders.py (119), service.py (96), system.py (158)
- `backend/searchjob/obligations/` — 6 file, 550 righe: __init__.py (1), journal.py (182), models.py (51), public_services.py (122), rules.py (62), service.py (132)
- `backend/searchjob/obligations/data/` — 2 file, 171 righe: obblighi.yaml (95), servizi.yaml (76)
- `backend/searchjob/offers/` — 8 file, 958 righe: __init__.py (1), contract.py (137), contract_rules.py (278), market.py (94), models.py (39), negotiate.py (63), reference_pay.py (184), service.py (162)
- `backend/searchjob/offers/data/` — 1 file, 86 righe: contratto_regole.yaml (86)
- `backend/searchjob/plugins/` — 5 file, 255 righe: __init__.py (1), commands.py (25), install.py (148), library.py (62), models.py (19)
- `backend/searchjob/privacy/` — 8 file, 674 righe: __init__.py (29), consent_tokens.py (52), destination.py (90), excluded.py (51), identity_fields.py (95), pseudonymize.py (45), recognizers.py (256), sanitize.py (56)
- `backend/searchjob/profiles/` — 17 file, 1969 righe: __init__.py (69), answers.py (229), auto_accept.py (127), completeness.py (61), contacts.py (44), dates.py (55), delete.py (134), improvements.py (133), linkedin_review.py (166), manual.py (213), models.py (57), preferences.py (94), proposals.py (285), protected.py (30), quick_read.py (52), sheet.py (197), stories.py (23)
- `backend/searchjob/profiles/imports/` — 8 file, 1152 righe: __init__.py (61), common.py (127), europass.py (176), europass_export.py (245), europass_v3.py (117), linkedin.py (199), linkedin_connections.py (117), review.py (110)
- `backend/searchjob/quicksearch/` — 7 file, 386 righe: __init__.py (5), api.py (38), dates.py (83), index.py (72), sections.py (44), service.py (137), text.py (7)
- `backend/searchjob/settings/` — 9 file, 759 righe: __init__.py (1), ai_spend.py (73), changes.py (120), keys.py (204), keys_daily.py (85), models.py (120), places_quota.py (32), sections.py (63), service.py (61)
- `backend/searchjob/updates/` — 3 file, 244 righe: __init__.py (2), check.py (109), service.py (133)
- `backend/searchjob/useractions/` — 3 file, 135 righe: __init__.py (1), models.py (18), service.py (116)
- `catalog/` — 11 file, 8112 righe: aziende_ats.yaml (6705), connectors.yaml (234), isco_groups.yaml (11), keys.yaml (64), lingue.yaml (47), models.yaml (80), patenti.yaml (17), plugins.yaml (3), portals.yaml (12), providers.yaml (75), user_sites.yaml (864)
- `data-static/` — 4 file, 79 righe: aggregator-domains.txt (29), comuni.json (0), corsi.yaml (28), stipendi-riferimento.yaml (22)
- `frontend/` — 10 file, 1142 righe: bun.lock (936), bunfig.toml (5), components.json (22), index.html (17), openapi-ts.config.ts (21), package.json (65), tsconfig.build.json (4), tsconfig.json (31), tsconfig.node.json (10), vite.config.ts (31)
- `frontend/public/` — 1 file, 4 righe: favicon.svg (4)
- `frontend/public/assets/images/` — 5 file, 358 righe: fastapi-icon-light.svg (77), fastapi-icon.svg (77), fastapi-logo-light.svg (83), fastapi-logo.svg (91), favicon.png (30)
- `frontend/scripts/` — 1 file, 6 righe: routes.mjs (6)
- `frontend/src/` — 5 file, 1182 righe: index.css (387), main.tsx (60), routeTree.gen.ts (707), utils.ts (19), vite-env.d.ts (9)
- `frontend/src/assets/fonts/` — 4 file, 718 righe: GeistMono-OFL.txt (93), GeistMono-latin.woff2 (137), Inter-OFL.txt (92), InterVariable-latin.woff2 (396)
- `frontend/src/client/` — 4 file, 31368 righe: client.gen.ts (16), index.ts (4), sdk.gen.ts (6205), types.gen.ts (25143)
- `frontend/src/client/client/` — 4 file, 559 righe: client.gen.ts (161), index.ts (23), types.gen.ts (169), utils.gen.ts (206)
- `frontend/src/client/core/` — 8 file, 1066 righe: auth.gen.ts (41), bodySerializer.gen.ts (82), params.gen.ts (169), pathSerializer.gen.ts (171), queryKeySerializer.gen.ts (117), serverSentEvents.gen.ts (242), types.gen.ts (104), utils.gen.ts (140)
- `frontend/src/components/Actions/` — 2 file, 187 righe: ActionWatcher.tsx (69), InvestigateDialog.tsx (118)
- `frontend/src/components/Admin/` — 6 file, 732 righe: AddUser.tsx (212), EditUserRow.tsx (224), UsersPanel.tsx (185), addUserDefaults.ts (9), adminText.ts (33), userEdit.ts (69)
- `frontend/src/components/AgentErrors/` — 6 file, 572 righe: AgentErrorCard.tsx (238), DevErrors.tsx (61), ErrorsPanel.tsx (163), RulesPanel.tsx (75), roleLabel.ts (6), severity.tsx (29)
- `frontend/src/components/Applications/` — 28 file, 3788 righe: AppMissing.tsx (21), ApplicationDetail.tsx (254), ApplicationPane.tsx (415), ApplicationsPage.tsx (307), ApplicationsTable.tsx (190), Board.tsx (321), CvReport.tsx (67), Debrief.tsx (135), FollowupCard.tsx (63), InterventionBanner.tsx (149), InterviewPage.tsx (345), InterviewPrep.tsx (209), LetterEditor.tsx (84), PostingCopy.tsx (112), SendFact.tsx (38), SendPreviewDialog.tsx (393), UncertainBanner.tsx (89), boardColumns.ts (43), downloadIcs.ts (12), eventLog.ts (121), interview.ts (15), nextStep.ts (89), outcome.ts (22), useActiveTime.ts (81), useAppEvents.ts (15), useApplications.ts (16), useQuickApply.tsx (60), views.ts (122)
- `frontend/src/components/Assistant/` — 6 file, 729 righe: AssistantPanel.tsx (43), ChatHeader.tsx (39), ChatPanel.tsx (239), DevChanges.tsx (202), InterviewSimulation.tsx (184), chatSession.ts (22)
- `frontend/src/components/Auth/` — 2 file, 160 righe: LoginForm.tsx (122), authSchemas.ts (38)
- `frontend/src/components/Box/` — 1 file, 72 righe: Box.tsx (72)
- `frontend/src/components/Collaudo/` — 15 file, 3543 righe: AttemptForm.tsx (284), CollaudoWindow.tsx (389), ColumnPanel.tsx (149), Filters.tsx (173), GroupList.tsx (225), History.tsx (106), ItemRow.tsx (117), ItemSheet.tsx (277), MonitorRows.tsx (79), RoundHeader.tsx (173), ShotPicker.tsx (135), ShotViewer.tsx (137), model.ts (271), tema.css (988), useCollaudoStream.ts (40)
- `frontend/src/components/Common/` — 50 file, 3702 righe: AiCost.tsx (51), AiSpend.tsx (99), AppToaster.tsx (16), AuthLayout.tsx (53), Breadcrumbs.tsx (50), CatalogIcon.tsx (49), CatalogPicker.tsx (318), CatalogSystemSearch.tsx (201), ConfirmProvider.tsx (78), CountUp.tsx (66), DataTable.tsx (310), DeleteProfileDialog.tsx (141), DisabledHint.tsx (15), EmptyState.tsx (30), ErrorComponent.tsx (33), EscoDownload.tsx (114), FilePicker.tsx (61), GlobalProgress.tsx (53), HeaderClock.tsx (29), LockScreen.tsx (75), Logo.tsx (56), MaintenanceBanner.tsx (45), ManageProfilesDialog.tsx (227), NotFound.tsx (23), OfflineBanner.tsx (32), PageChange.tsx (49), PageHeader.tsx (57), PageState.tsx (149), Phases.tsx (76), PresetInput.tsx (65), ProfileSelect.tsx (53), ProfileSwitcher.tsx (47), QueryState.tsx (56), QuickChoices.tsx (30), SaveIndicator.tsx (109), SaveStatus.tsx (45), StaleInterfaceBanner.tsx (54), StatusBadge.tsx (42), StatusBar.tsx (153), Steps.tsx (20), Technical.tsx (8), UpdateBanner.tsx (80), VaultGate.tsx (113), ZonePicker.tsx (22), catalogQuery.ts (18), catalogValue.ts (34), disabledReasons.ts (65), profileManage.ts (63), radioKeys.ts (33), useRestoreGoodBackup.ts (36)
- `frontend/src/components/Companies/` — 10 file, 1843 righe: AgencyBox.tsx (349), CompanyCard.tsx (345), CompanyOverview.tsx (211), FindTab.tsx (261), ManualTab.tsx (124), PreferredCompanies.tsx (130), SpontaneousButton.tsx (66), ToSendTab.tsx (153), companyText.ts (103), overview.ts (101)
- `frontend/src/components/Connectors/` — 2 file, 350 righe: ConnectorsUse.tsx (125), Runners.tsx (225)
- `frontend/src/components/Contacts/` — 12 file, 1536 righe: AddContactDialog.tsx (147), CallDialog.tsx (80), ContactFilters.tsx (58), ContactHistory.tsx (65), ContactSheet.tsx (385), ContactsTable.tsx (179), LinkedInNetwork.tsx (114), MergeProposals.tsx (84), Relationship.tsx (118), Reminders.tsx (126), WriteEmailDialog.tsx (134), contactRows.ts (46)
- `frontend/src/components/CvStudio/` — 8 file, 1365 righe: AtsPanel.tsx (181), CvPreview.tsx (149), CvVersions.tsx (135), EnrichDialog.tsx (264), PreviewControls.tsx (90), SectionOrder.tsx (139), StudioEditor.tsx (344), sheet.ts (63)
- `frontend/src/components/Dashboard/` — 10 file, 1094 righe: Activity.tsx (47), Agenda.tsx (166), DashboardView.tsx (243), Errors.tsx (68), Funnel.tsx (50), Occupations.tsx (103), TodoList.tsx (41), TopJobs.tsx (95), Totals.tsx (109), Trend.tsx (172)
- `frontend/src/components/Insights/` — 6 file, 767 righe: AndamentoView.tsx (275), InsightsView.tsx (256), Proposals.tsx (104), VoteDistribution.tsx (79), andamentoText.ts (37), groupsNote.ts (16)
- `frontend/src/components/Jobs/` — 28 file, 4418 righe: AddJobDialog.tsx (418), CommuteLine.tsx (104), CompanyCheck.tsx (121), CompareView.tsx (203), Concorsi.tsx (316), DiscardDialog.tsx (79), InquiryDialog.tsx (113), JobAttachments.tsx (163), JobDetail.tsx (347), JobDetailPanel.tsx (87), JobFilterBar.tsx (301), JobFilters.tsx (95), JobRow.tsx (190), JobsMap.tsx (331), JobsSearchBar.tsx (85), JobsView.tsx (518), KnownContacts.tsx (120), SearchButton.tsx (18), SearchDetails.tsx (90), SearchStatus.tsx (152), SearchSummary.tsx (58), SimilarJobs.tsx (60), TransitSources.tsx (42), concorsiText.ts (172), discarded.ts (49), saveUndo.ts (34), searchRun.ts (7), useSearchRun.ts (145)
- `frontend/src/components/Jobs/Inquiry/` — 7 file, 768 righe: InquiryDelete.tsx (49), InquiryHead.tsx (175), InquiryReport.tsx (205), InquirySources.tsx (194), InquirySummary.tsx (34), inquiryText.ts (61), useInquiry.ts (50)
- `frontend/src/components/Jobs/NewSearch/` — 5 file, 1441 righe: NewSearchDialog.tsx (602), SavedSearchesMenu.tsx (227), SearchEvents.tsx (96), draft.ts (195), fields.tsx (321)
- `frontend/src/components/Levels/` — 1 file, 94 righe: LevelPicker.tsx (94)
- `frontend/src/components/Monitor/` — 8 file, 895 righe: EventList.tsx (121), EventRow.tsx (104), MonitorWindow.tsx (130), StatusHeader.tsx (98), model.ts (133), phrases.ts (245), status.ts (34), useMonitorStream.ts (30)
- `frontend/src/components/MyActions/` — 2 file, 204 righe: MyActionsButton.tsx (108), MyActionsList.tsx (96)
- `frontend/src/components/Notes/` — 8 file, 801 righe: FromNotes.tsx (74), History.tsx (95), LinkDialog.tsx (105), NotesButton.tsx (24), NotesEditor.tsx (110), NotesPanel.tsx (163), highlight.ts (42), useNoteSync.ts (188)
- `frontend/src/components/Notices/` — 4 file, 426 righe: NoticesButton.tsx (147), NoticesPanel.tsx (180), browserNotices.ts (72), links.ts (27)
- `frontend/src/components/Obligations/` — 8 file, 763 righe: ActivityJournal.tsx (109), NextDue.tsx (24), ObligationsCalendar.tsx (113), PublicServicesCard.tsx (126), SflCard.tsx (95), SummonsForm.tsx (108), SummonsList.tsx (81), SupportsCard.tsx (107)
- `frontend/src/components/Offers/` — 12 file, 1879 righe: ContractItems.tsx (77), ContractReview.tsx (257), Negotiate.tsx (167), OfferEditor.tsx (142), OfferPage.tsx (481), OffersView.tsx (191), ReferencePayRow.tsx (95), SendReply.tsx (89), contractRows.ts (83), offerForm.ts (49), offerReply.ts (138), offerRows.ts (110)
- `frontend/src/components/Onboarding/` — 6 file, 887 righe: AiStep.tsx (113), CvStep.tsx (140), DataStep.tsx (169), Wizard.tsx (301), onboardingState.ts (154), wishes.ts (10)
- `frontend/src/components/Palette/` — 4 file, 520 righe: CommandPalette.tsx (380), Shortcuts.tsx (63), hitsFor.ts (23), useShortcuts.ts (54)
- `frontend/src/components/Preferences/` — 11 file, 1032 righe: CommuteSection.tsx (201), ContractSection.tsx (40), CurrencyField.tsx (73), OtherFilters.tsx (100), PrefsActions.tsx (38), PrefsFields.tsx (129), RolesSection.tsx (39), SalaryPlaceSection.tsx (90), WorkPlaceSection.tsx (195), ZoneSection.tsx (66), usePrefsDraft.ts (61)
- `frontend/src/components/Profile/` — 47 file, 6408 righe: AnswerBank.tsx (127), Archive.tsx (226), BasicsForm.tsx (105), CompletenessWarning.tsx (47), ConnectionsImport.tsx (198), ConsentDialog.tsx (140), Contacts.tsx (106), CourseList.tsx (195), CourseProposals.tsx (169), CvAtsCheck.tsx (31), CvQuality.tsx (25), DeleteDocumentDialog.tsx (117), DocumentPreview.tsx (158), DocumentReading.tsx (272), DropZone.tsx (161), Findings.tsx (76), FreeCourses.tsx (63), Gaps.tsx (128), ImportDialog.tsx (371), Improvements.tsx (212), LinkedInReview.tsx (180), ManualEntryChooser.tsx (40), ProfileLetter.tsx (225), ProfileSheet.tsx (41), Proposals.tsx (77), ProposalsBand.tsx (63), ProtectedCategory.tsx (67), ReadWithAi.tsx (137), RecentAdditions.tsx (71), RelatedRoles.tsx (175), SectionItemForm.tsx (169), SheetDetails.tsx (328), SheetDialog.tsx (41), SheetEditor.tsx (46), SheetFieldInputs.tsx (272), SkillDemand.tsx (221), Stories.tsx (159), UploadSummaryDialog.tsx (445), completenessLinks.ts (34), courseText.ts (68), documentKind.ts (42), lastEdit.ts (38), proposalText.ts (52), readingPlan.ts (62), sheetFields.ts (384), uploadText.ts (7), useSheetSave.ts (37)
- `frontend/src/components/Settings/` — 56 file, 7075 righe: AddKeyForm.tsx (274), AffinityModelCard.tsx (54), AiSection.tsx (51), ApplicationsSection.tsx (100), AssistantSection.tsx (56), AutoSendNotice.tsx (47), BrowserNoticesSwitch.tsx (45), CalendarFeedCard.tsx (176), CloudLog.tsx (89), ConnectorSetupCard.tsx (196), ConnectorsSection.tsx (199), CustomConnectorForm.tsx (114), FirstChoiceCard.tsx (103), GeneralSection.tsx (427), GmailGuide.tsx (50), JobSearchSection.tsx (86), KeyRisk.tsx (11), KeyRow.tsx (354), KeysSection.tsx (123), KeysUnreadable.tsx (71), LocalExtractorGuide.tsx (77), MailSection.tsx (385), MaintenanceCard.tsx (203), McpServerCard.tsx (48), ModelOffers.tsx (190), MovedToLinks.tsx (17), NotificationsSection.tsx (150), PluginLibrary.tsx (91), PluginsSection.tsx (119), PrivacyNoteField.tsx (69), RegistroSection.tsx (359), RoleConfigSelect.tsx (179), RoleModelRow.tsx (181), RolesSection.tsx (174), SaveFromSite.tsx (33), SectionMenu.tsx (53), SecuritySection.tsx (67), SettingsGroup.tsx (250), SettingsSearch.tsx (69), SettingsSections.tsx (100), SettingsUi.tsx (182), SubscriptionNotice.tsx (40), SystemSection.tsx (95), UpdateCard.tsx (169), ValutazioneSection.tsx (287), VaultBox.tsx (163), errorText.ts (2), keyGuess.ts (24), keysFormat.ts (106), localExtractor.ts (19), numberInput.ts (62), saveQueue.ts (87), settingsFields.ts (60), settingsLog.ts (130), settingsSectionList.ts (111), useAppSettings.ts (98)
- `frontend/src/components/Settings/fields/` — 12 file, 975 righe: ai.ts (60), avanzate.ts (30), builders.ts (71), calendario.ts (15), candidature.ts (269), generale.ts (65), notifiche.ts (48), registro.ts (22), ricerca.ts (143), sicurezza.ts (78), sistema.ts (27), valutazione.ts (147)
- `frontend/src/components/Sidebar/` — 5 file, 477 righe: AppSidebar.tsx (208), Firma.tsx (8), Main.tsx (133), User.tsx (118), active.ts (10)
- `frontend/src/components/Sources/` — 19 file, 2539 righe: AiReadingSwitch.tsx (101), AtsCompanySearch.tsx (57), EmailAlertGuide.tsx (75), FindSources.tsx (185), LearnedForms.tsx (145), LimitsSection.tsx (236), PaceFields.tsx (172), ProposalRow.tsx (126), RawDataLinks.tsx (85), ReviewsDialog.tsx (70), SourceStatusBadge.tsx (28), SourcesTab.tsx (112), SourcesTable.tsx (531), UserSitesCard.tsx (229), emailPortals.ts (22), localPages.ts (16), sourceLabels.ts (50), sourceRows.ts (141), userSites.ts (158)
- `frontend/src/components/Sources/Learn/` — 13 file, 1567 righe: CorrectForm.tsx (169), ForgetSession.tsx (91), LearnDialog.tsx (405), LearnDiary.tsx (58), LearnPreview.tsx (72), LearnQuestion.tsx (84), LearnRecipe.tsx (39), LearnRowInfo.tsx (103), LearnStart.tsx (68), ReviewAgain.tsx (46), learnState.ts (237), useProfileLearning.ts (31), useSiteLearning.ts (164)
- `frontend/src/components/Tasks/` — 5 file, 308 righe: ActivityButton.tsx (131), TaskProgress.tsx (46), runningTask.ts (11), useActiveTasks.ts (66), useHandoffWarning.ts (54)
- `frontend/src/components/UserSettings/` — 4 file, 415 righe: ChangePassword.tsx (145), DeleteAccount.tsx (14), DeleteConfirmation.tsx (82), UserInformation.tsx (174)
- `frontend/src/components/Vote/` — 3 file, 219 righe: Quadrant.tsx (105), VoteBadge.tsx (48), VoteThresholdPicker.tsx (66)
- `frontend/src/components/ui/` — 30 file, 2972 righe: alert-dialog.tsx (115), alert.tsx (104), avatar.tsx (38), badge.tsx (74), button.tsx (100), card.tsx (72), checkbox.tsx (30), command.tsx (111), dialog.tsx (141), dropdown-menu.tsx (108), empty.tsx (53), form.tsx (164), input.tsx (22), label.tsx (24), loading-button.tsx (10), password-input.tsx (51), popover.tsx (43), progress.tsx (115), select.tsx (150), separator.tsx (26), sheet.tsx (121), sidebar.tsx (759), skeleton.tsx (51), sonner.tsx (57), switch.tsx (34), table.tsx (86), tabs.tsx (125), toggle-group.tsx (83), toggle.tsx (46), tooltip.tsx (59)
- `frontend/src/hooks/` — 17 file, 787 righe: autosave.ts (53), useActiveProfile.ts (46), useAuth.ts (90), useAutosave.ts (24), useCopyToClipboard.ts (32), useCustomToast.ts (21), useDebounced.ts (11), useExpert.ts (6), useFocusReturn.ts (21), useLiveStream.ts (133), useMobile.ts (47), useMultiUser.ts (14), useNow.ts (11), useOnline.ts (130), useSaveStatus.ts (58), useSavedSearches.ts (76), useSignupOpen.ts (14)
- `frontend/src/lib/` — 29 file, 1796 righe: actionLog.ts (79), agenda.ts (101), apiErrors.ts (87), bookmarklet.ts (48), breadcrumbs.ts (47), cancel.ts (11), confirmClose.ts (23), dateFormat.ts (33), dateWords.ts (61), dates.ts (187), download.ts (49), drafts.ts (28), errorText.ts (72), italian.ts (5), jobFilters.ts (156), jobMap.ts (158), notices.ts (24), pageTransition.ts (38), pendingDelete.ts (142), queryKeys.ts (121), recentPages.ts (53), sessionRejected.ts (18), shortcuts.ts (62), sse.ts (52), textSize.ts (40), utils.ts (6), vote.ts (31), waitTask.ts (46), workOptions.ts (18)
- `frontend/src/routes/` — 9 file, 921 righe: __root.tsx (26), _layout.tsx (189), collaudo.tsx (17), importa.tsx (124), login.tsx (64), monitor.tsx (16), recover-password.tsx (132), reset-password.tsx (158), signup.tsx (195)
- `frontend/src/routes/_layout/` — 23 file, 2719 righe: admin.tsx (143), annunci.tsx (194), annunci_.confronta.tsx (77), aziende.tsx (218), candidatura.colloquio.$id.tsx (54), candidatura.offerta.$id.tsx (53), candidature.tsx (69), collegamenti.tsx (92), componenti.tsx (319), connettori.tsx (8), contatti.tsx (192), cv.tsx (420), errori.tsx (16), index.tsx (114), obblighi.tsx (89), offerte.tsx (52), preferenze.tsx (139), profilo.tsx (254), risultati.tsx (9), settings.$section.tsx (69), settings.index.tsx (22), settings.tsx (44), statistiche.tsx (72)
- `frontend/src/styles/` — 2 file, 180 righe: tints.ts (27), tokens.css (153)
- `frontend/src/vendor/leaflet/` — 5 file, 15180 righe: LICENSE (26), SOURCE.md (13), leaflet-src.esm.d.ts (59), leaflet-src.esm.js (14420), leaflet.css (662)
- `frontend/src/vendor/leaflet.markercluster/` — 5 file, 104 righe: LICENSE (20), MarkerCluster.Default.css (39), SOURCE.md (13), leaflet.markercluster.d.ts (26), leaflet.markercluster.js (6)
- `frontend/src/vendor/leaflet/images/` — 3 file, 16 righe: layers-2x.png (8), layers.png (3), marker-icon.png (5)
- `roles/_template/` — 2 file, 21 righe: role.yaml (14), system.md (7)
- `roles/analista_documenti/` — 2 file, 54 righe: role.yaml (23), system.md (31)
- `roles/assistente/` — 2 file, 63 righe: role.yaml (27), system.md (36)
- `roles/assistente/skills/` — 2 file, 99 righe: andamento.md (11), guida.md (88)
- `roles/cacciatore/` — 2 file, 35 righe: role.yaml (21), system.md (14)
- `roles/cacciatore/skills/` — 2 file, 41 righe: recipe.md (27), reviews.md (14)
- `roles/coach_colloquio/` — 2 file, 62 righe: role.yaml (43), system.md (19)
- `roles/coach_colloquio/skills/` — 1 file, 17 righe: storie.md (17)
- `roles/consigliere/` — 2 file, 33 righe: role.yaml (21), system.md (12)
- `roles/copywriter/` — 2 file, 45 righe: role.yaml (11), system.md (34)
- `roles/copywriter/skills/` — 8 file, 98 righe: contatto.md (10), generica.md (15), riadatta.md (13), risposta_aperta.md (10), segnalazione.md (12), sollecito.md (10), spontanea.md (11), trattativa.md (17)
- `roles/copywriter/templates/spontanea/` — 7 file, 7 righe: commercio.md (1), generico.md (1), logistica.md (1), produzione.md (1), ristorazione.md (1), sanita.md (1), ufficio.md (1)
- `roles/correttore/` — 2 file, 27 righe: role.yaml (13), system.md (14)
- `roles/correttore/skills/` — 1 file, 15 righe: regola.md (15)
- `roles/esploratore/` — 2 file, 43 righe: role.yaml (25), system.md (18)
- `roles/estrattore/` — 3 file, 56 righe: nuextract.Modelfile (8), role.yaml (35), system.md (13)
- `roles/estrattore/skills/` — 2 file, 15 righe: nuextract.md (1), requisiti_bando.md (14)
- `roles/indagatore/` — 2 file, 44 righe: role.yaml (25), system.md (19)
- `roles/intervistatore/` — 2 file, 43 righe: role.yaml (20), system.md (23)
- `roles/lettore_contratto/` — 2 file, 54 righe: role.yaml (28), system.md (26)
- `roles/lettore_corsi/` — 2 file, 29 righe: role.yaml (17), system.md (12)
- `roles/lettore_foto/` — 2 file, 22 righe: role.yaml (12), system.md (10)
- `roles/lettore_foto/skills/` — 1 file, 11 righe: solo_testo.md (11)
- `roles/mappatore_campi/` — 2 file, 44 righe: role.yaml (23), system.md (21)
- `roles/rafforza_cv/` — 2 file, 33 righe: role.yaml (23), system.md (10)
- `roles/rafforza_cv/skills/` — 2 file, 20 righe: domande.md (12), punti.md (8)
- `roles/redattore_cv/` — 2 file, 50 righe: role.yaml (24), system.md (26)
- `roles/redattore_cv/skills/` — 1 file, 22 righe: traduzione.md (22)
- `roles/reputazione_soggetto/` — 2 file, 71 righe: role.yaml (46), system.md (25)
- `roles/reputazione_soggetto/skills/` — 1 file, 8 righe: persona.md (8)
- `roles/revisore/` — 2 file, 35 righe: role.yaml (19), system.md (16)
- `roles/revisore/skills/` — 1 file, 7 righe: traduzione.md (7)
- `roles/revisore_linkedin/` — 2 file, 51 righe: role.yaml (25), system.md (26)
- `roles/selezionatore/` — 2 file, 45 righe: role.yaml (13), system.md (32)
- `roles/smistatore/` — 2 file, 24 righe: role.yaml (12), system.md (12)
- `roles/sviluppatore/` — 1 file, 16 righe: system.md (16)
- `roles/valutatore/` — 2 file, 73 righe: role.yaml (42), system.md (31)
- `roles/valutatore_lotto/` — 2 file, 59 righe: role.yaml (35), system.md (24)
- `scripts/` — 2 file, 482 righe: avvio_passi.py (227), setup_env.py (255)
- `scripts/windows/` — 4 file, 501 righe: aggiorna.ps1 (179), avvia.ps1 (189), ferma.ps1 (10), passi.ps1 (123)

Totale: 1490 file, 210163 righe.

### Import tra i moduli del backend

- actions → agent_errors, ai, core, jobs, notifications, privacy, profiles
- affinity → api, core, jobs, monitor, profiles
- agent_errors → ai, api, privacy, profiles
- ai → agent_errors, catalog, core, monitor, notifications, privacy, profiles
- alembic → core
- api → actions, affinity, agent_errors, ai, applications, assistant, catalog, checks, collaudo, commute, companies, connectors, contacts, core, courses, cv, dashboard, documents, inquiry, insights, jobmap, jobs, mail, maintenance, monitor, notes, notifications, obligations, offers, plugins, privacy, profiles, quicksearch, settings, updates, useractions
- applications → agent_errors, ai, catalog, companies, contacts, core, cv, documents, insights, jobs, mail, monitor, notifications, privacy, profiles, settings
- assistant → actions, ai, applications, connectors, core, cv, documents, jobs, plugins, privacy, profiles, settings
- catalog → ai, applications, companies, connectors, core, jobs, privacy, profiles, settings
- checks → ai, applications, core, documents, profiles
- collaudo → core, monitor
- commute → core, jobs, profiles, settings
- companies → agent_errors, ai, applications, contacts, core, cv, documents, insights, jobs, mail, monitor, notifications, privacy, profiles, settings
- connectors → core, jobs
- contacts → agent_errors, ai, applications, companies, core, cv, jobs, mail, notes, privacy, profiles
- core → catalog, quicksearch
- courses → affinity, ai, core, jobs, privacy, profiles
- cv → agent_errors, ai, core, documents, jobs, profiles, settings
- dashboard → agent_errors, ai, api, applications, companies, connectors, contacts, core, insights, jobs, notifications, obligations, profiles, settings
- documents → ai, companies, core, cv, monitor, privacy, profiles
- inquiry → ai, core, jobs, notifications, privacy, settings
- insights → affinity, ai, applications, companies, core, courses, jobs, notifications, offers, profiles, settings
- jobmap → commute, companies, jobs
- jobs → actions, affinity, ai, applications, catalog, classifications, commute, companies, contacts, core, cv, documents, mail, monitor, notifications, privacy, profiles, settings
- mail → ai, applications, catalog, companies, contacts, core, jobs, notifications, privacy, profiles
- maintenance → applications, contacts, core, documents, jobs, notes, notifications, profiles, quicksearch, settings
- monitor → core
- notes → api, applications, contacts, jobs, profiles
- notifications → applications, core, jobs, profiles, settings
- obligations → applications, core, courses, jobs, notifications, profiles
- offers → agent_errors, ai, applications, commute, core, cv, documents, jobs, privacy, profiles
- plugins → ai, catalog, core, profiles
- profiles → affinity, agent_errors, ai, applications, connectors, contacts, core, cv, documents, jobs, monitor, notifications, privacy, settings
- quicksearch → api, applications, companies, contacts, core, jobs, profiles
- settings → ai, catalog, core, jobs
- updates → core
- useractions → core, jobs

### Percorsi pubblici dell'API

- `actions.py`: POST /actions/log, GET /actions/failures, POST /actions/{log_id}/seen, GET /actions/{log_id}, POST /actions/{log_id}/investigate
- `agencies.py`: POST /profiles/{profile_id}/agencies, PATCH /agencies/{agency_id}, POST /agencies/{agency_id}/called, DELETE /agencies/{agency_id}
- `ai_cloud_log.py`: GET /ai/cloud-log
- `ai_configs.py`: GET /ai/configs, POST /ai/configs, PATCH /ai/configs/{config_id}, DELETE /ai/configs/{config_id}, POST /ai/configs/{config_id}/activate
- `ai_estimate.py`: GET /ai/estimate
- `ai_settings.py`: GET /ai/connections, POST /ai/connections, DELETE /ai/connections/{conn_id}, POST /ai/connections/{conn_id}/verify, GET /ai/spend, GET /ai/level, PUT /ai/level, GET /ai/roles, GET /ai/first-choice, PUT /ai/roles/{role}, POST /ai/roles/reset
- `app_settings.py`: GET /settings/app, GET /settings/app/auto-send, PUT /settings/app, POST /settings/app/reset
- `applications.py`: POST /profiles/{profile_id}/jobs/{job_id}/apply, POST /applications/{application_id}/confirm, POST /applications/{application_id}/send, PUT /applications/{application_id}/preview, DELETE /applications/{application_id}, POST /profiles/{profile_id}/applications/outside, GET /profiles/{profile_id}/applications, GET /profiles/{profile_id}/applications/export, GET /settings/mail, PUT /settings/mail, DELETE /settings/mail/{address}, POST /settings/mail/{address}/verify, POST /settings/mail/{address}/test, PUT /applications/{application_id}/status, POST /applications/{application_id}/followup/send, PUT /applications/{application_id}/interview, PUT /applications/{application_id}/interview/details, GET /applications/{application_id}/interview.ics, POST /applications/{application_id}/active-time, POST /applications/{application_id}/interview/prep, GET /applications/{application_id}/interview/prep, GET /applications/{application_id}/events, GET /applications/{application_id}/posting, GET /applications/{application_id}/cv, GET /application-events/{event_id}/screenshot
- `assistant.py`: GET /profiles/{profile_id}/conversations, POST /profiles/{profile_id}/conversations, GET /conversations/{conversation_id}/messages, DELETE /conversations/{conversation_id}, POST /conversations/{conversation_id}/messages, POST /chat-messages/{message_id}/confirm, GET /feedback, POST /applications/{application_id}/simulation, POST /conversations/{conversation_id}/answer
- `auto_send.py`: POST /applications/{application_id}/outcome, GET /form-recipes, POST /form-recipes/{recipe_id}/confirm, DELETE /form-recipes/{recipe_id}
- `backup.py`: POST /backup, POST /backup/restore
- `calendar_feed.py`: GET /calendar/{token}/searchjob.ics, GET /profiles/{profile_id}/calendar-feed, POST /profiles/{profile_id}/calendar-feed, DELETE /profiles/{profile_id}/calendar-feed, GET /profiles/{profile_id}/calendar.ics, GET /profiles/{profile_id}/jobs/{job_id}/scadenza.ics
- `career.py`: GET /profiles/{profile_id}/related-roles, POST /profiles/{profile_id}/linkedin-review
- `catalog.py`: GET /catalog/system-search/status, GET /catalog/{tipo}, POST /catalog/{tipo}/system-search, POST /catalog/{tipo}/proposals/{decision}
- `catalog_setup.py`: POST /catalog/connettori/{item_id}/verify, POST /catalog/connettori/{item_id}/save
- `collaudo.py`: GET /collaudo/voci, GET /collaudo/giri, POST /collaudo/giri, GET /collaudo/stato, GET /collaudo/voci/{voce}/storia, POST /collaudo/inizio, POST /collaudo/esiti, GET /collaudo/missioni, POST /collaudo/verdetti, POST /collaudo/pr, GET /collaudo/git, POST /collaudo/screenshot, GET /collaudo/screenshot/{giro}/{voce}/{nome}, GET /collaudo/monitor/{giro}/{voce}/{prova}, GET /collaudo/config, GET /collaudo/stream
- `companies.py`: GET /companies/sectors, POST /profiles/{profile_id}/companies/find, GET /profiles/{profile_id}/companies, POST /profiles/{profile_id}/companies/reputation, POST /profiles/{profile_id}/outreach, GET /profiles/{profile_id}/outreach, POST /profiles/{profile_id}/outreach/approve, GET /profiles/{profile_id}/companies/preferred, POST /profiles/{profile_id}/companies/preferred, DELETE /companies/preferred/{preferred_id}, POST /outreach/{outreach_id}/manual, POST /companies/{company_id}/contacts, GET /profiles/{profile_id}/companies/overview, POST /profiles/{profile_id}/companies/ensure, PUT /companies/{company_id}/notes, DELETE /companies/{company_id}/block, POST /companies/{company_id}/block
- `concorsi.py`: GET /profiles/{profile_id}/concorsi, POST /profiles/{profile_id}/concorsi/{job_id}/bando, POST /profiles/{profile_id}/concorsi/{job_id}/requisiti-ai
- `connectors.py`: GET /connectors, POST /connectors, POST /connectors/{connector_id}/verify, PUT /connectors/{connector_id}, PUT /connectors/{connector_id}/tools/{tool}/trust, DELETE /connectors/{connector_id}, POST /connectors/{connector_id}/tools/{tool}/call
- `contacts.py`: GET /profiles/{profile_id}/address-book, GET /contacts/{contact_id}, POST /profiles/{profile_id}/address-book, PATCH /contacts/{contact_id}, DELETE /contacts/{contact_id}, GET /profiles/{profile_id}/address-book/linkedin, DELETE /profiles/{profile_id}/address-book/linkedin, GET /profiles/{profile_id}/address-book/merge-proposals, POST /contacts/merge, POST /contacts/{contact_id}/draft, POST /contacts/{contact_id}/email, POST /contacts/{contact_id}/call, POST /contacts/{contact_id}/reminders, PATCH /reminders/{reminder_id}, DELETE /reminders/{reminder_id}, POST /contacts/merge-dismiss
- `contacts_crm.py`: GET /profiles/{profile_id}/jobs/{job_id}/known-contacts, POST /contacts/{contact_id}/referral-draft
- `courses.py`: POST /profiles/{profile_id}/courses/search, GET /profiles/{profile_id}/courses/suggestions, POST /profiles/{profile_id}/courses/suggest, GET /profiles/{profile_id}/courses/taken, POST /profiles/{profile_id}/courses/taken, POST /profiles/{profile_id}/courses/{course_id}/summary, GET /profiles/{profile_id}/improvements, POST /profiles/{profile_id}/improvements/dismiss, POST /profiles/{profile_id}/improvements/restore
- `cv.py`: POST /profiles/{profile_id}/cv, POST /profiles/{profile_id}/cv/ats, GET /profiles/{profile_id}/cv, GET /profiles/{profile_id}/cv/status
- `cv_studio.py`: GET /profiles/{profile_id}/cv/settings, PUT /profiles/{profile_id}/cv/settings, PUT /profiles/{profile_id}/sheet/{section}, POST /profiles/{profile_id}/cv/txt, POST /profiles/{profile_id}/cv/ats-check, POST /profiles/{profile_id}/cv/{cv_id}/duplicate, DELETE /profiles/{profile_id}/cv/{cv_id}, POST /profiles/{profile_id}/cv/preview, POST /profiles/{profile_id}/cv/photo, POST /profiles/{profile_id}/cv/enrich/questions, POST /profiles/{profile_id}/cv/enrich/points, POST /profiles/{profile_id}/cv/known-skill
- `devmode.py`: GET /settings/dev-mode, PUT /settings/dev-mode, POST /dev-changes, GET /dev-changes, GET /dev-changes/{change_id}, POST /dev-changes/{change_id}/apply, POST /dev-changes/{change_id}/undo, POST /dev-changes/{change_id}/discard
- `documents.py`: POST /profiles/{profile_id}/documents, GET /profiles/{profile_id}/documents, GET /profiles/{profile_id}/archive, POST /documents/{document_id}/analyze, DELETE /documents/{document_id}/cloud-image, GET /documents/{document_id}/download, GET /documents/{document_id}/view, GET /documents/{document_id}/text, GET /profiles/{profile_id}/quick-read, GET /documents/{document_id}/reading, GET /documents/{document_id}/page-image, GET /documents/{document_id}/data, DELETE /documents/{document_id}, POST /documents/{document_id}/pair, GET /documents/group/{group_id}/pdf
- `find_sources.py`: POST /profiles/{profile_id}/sources/find, POST /profiles/{profile_id}/sources/reviews, GET /sources/reviews/{domain}, POST /profiles/{profile_id}/sources/activate, GET /profiles/{profile_id}/sources/user-sites, POST /sources/{source_id}/fallback
- `findings.py`: GET /profiles/{profile_id}/findings, POST /profiles/{profile_id}/findings/run, POST /findings/{finding_id}/status
- `inquiry.py`: POST /jobs/{job_id}/inquiry, GET /jobs/{job_id}/inquiry, POST /jobs/{job_id}/inquiry/paste, DELETE /jobs/{job_id}/inquiry
- `insights.py`: GET /profiles/{profile_id}/insights, GET /profiles/{profile_id}/insights/proposals, POST /insights/proposals/{proposal_id}/{action}, GET /profiles/{profile_id}/andamento, POST /profiles/{profile_id}/andamento/testo
- `job_attachments.py`: GET /profiles/{profile_id}/jobs/{job_id}/attachments, POST /profiles/{profile_id}/jobs/{job_id}/attachments/search, POST /profiles/{profile_id}/jobs/{job_id}/attachments/save
- `job_compare.py`: POST /profiles/{profile_id}/jobs/compare
- `jobmap.py`: GET /profiles/{profile_id}/map
- `jobs.py`: POST /profiles/{profile_id}/jobs, POST /profiles/{profile_id}/jobs/photo, GET /profiles/{profile_id}/jobs, GET /commute/fuel-prices, GET /profiles/{profile_id}/jobs/{job_id}/commute, POST /profiles/{profile_id}/jobs/{job_id}/commute, GET /profiles/{profile_id}/jobs/{job_id}/company, POST /profiles/{profile_id}/jobs/{job_id}/company, GET /profiles/{profile_id}/jobs/export, POST /jobs/{job_id}/status, POST /profiles/{profile_id}/search, GET /profiles/{profile_id}/search/last, GET /profiles/{profile_id}/suggestions, GET /profiles/{profile_id}/gaps
- `keys.py`: GET /keys, POST /keys/verify, POST /keys, PATCH /keys/{key_id}, DELETE /keys/{key_id}, POST /keys/{key_id}/verify
- `letters.py`: GET /profiles/{profile_id}/letter, POST /profiles/{profile_id}/letter/generate, PUT /profiles/{profile_id}/letter, POST /profiles/{profile_id}/letter/adapt, GET /letters/{letter_id}/pdf
- `login.py`: POST /login/access-token, POST /login/auto, POST /login/test-token, POST /password-recovery/{email}, POST /reset-password/, POST /password-recovery-html-content/{email}
- `maintenance.py`: GET /maintenance, POST /maintenance/run, GET /maintenance/cleanup, POST /maintenance/cleanup, POST /maintenance/restore
- `mcp_config.py`: GET /mcp/config
- `monitor.py`: GET /monitor/stream, GET /monitor/status
- `notifications.py`: GET /profiles/{profile_id}/notifications, POST /notifications/{notification_id}/read, POST /profiles/{profile_id}/notifications/read-all
- `obligations.py`: GET /profiles/{profile_id}/supports, PUT /profiles/{profile_id}/supports, GET /profiles/{profile_id}/public-services, GET /profiles/{profile_id}/obligations, POST /profiles/{profile_id}/obligations/done, POST /profiles/{profile_id}/obligations/undo, GET /profiles/{profile_id}/summons, POST /profiles/{profile_id}/summons, POST /summons/{summons_id}/done, GET /profiles/{profile_id}/journal
- `offers.py`: GET /profiles/{profile_id}/offers/compare, POST /profiles/{profile_id}/offers/compare, PUT /applications/{application_id}/offer, POST /applications/{application_id}/offer/draft, GET /applications/{application_id}/offer/contacts, GET /applications/{application_id}/offer/market, GET /applications/{application_id}/offer/contract, GET /applications/{application_id}/offer/contract/documents, POST /applications/{application_id}/offer/contract/file, POST /applications/{application_id}/offer/contract, GET /applications/{application_id}/offer/reference
- `plugins.py`: GET /plugins, POST /plugins, POST /plugins/library/{item_id}, PUT /plugins/{plugin_id}, DELETE /plugins/{plugin_id}, POST /profiles/{profile_id}/plugins/{plugin_id}/commands/{command_id}
- `private.py`: POST /private/users/, POST /private/monitor/demo
- `profile_data.py`: GET /profiles/{profile_id}/preferences, PUT /profiles/{profile_id}/preferences, GET /profiles/{profile_id}/completeness, GET /profiles/{profile_id}/contacts, PUT /profiles/{profile_id}/contacts, GET /profiles/{profile_id}/answers, POST /profiles/{profile_id}/answers, GET /profiles/{profile_id}/answers/suggestions, POST /profiles/{profile_id}/answers/{pending_id}/alias, GET /profiles/{profile_id}/protected-category, PUT /profiles/{profile_id}/protected-category
- `profile_import.py`: POST /profiles/{profile_id}/import, POST /profiles/{profile_id}/import/connections, POST /profiles/{profile_id}/import/apply, GET /profiles/{profile_id}/europass.xml, GET /ai-advice
- `profiles.py`: GET /profiles/, POST /profiles/, GET /profiles/{profile_id}, PATCH /profiles/{profile_id}, GET /profiles/{profile_id}/delete-summary, DELETE /profiles/{profile_id}
- `proposals.py`: GET /profiles/{profile_id}/proposals, POST /proposals/{proposal_id}/accept, POST /proposals/{proposal_id}/reject, POST /proposals/{proposal_id}/undo
- `saved_searches.py`: GET /profiles/{profile_id}/saved-searches, POST /profiles/{profile_id}/saved-searches, PATCH /profiles/{profile_id}/saved-searches/{search_id}, POST /profiles/{profile_id}/saved-searches/{search_id}/duplicate, POST /profiles/{profile_id}/saved-searches/{search_id}/run, DELETE /profiles/{profile_id}/saved-searches/{search_id}
- `search_estimate.py`: POST /profiles/{profile_id}/search-estimate, GET /profiles/{profile_id}/search/events
- `settings_changes.py`: GET /settings/changes, POST /settings/changes/{change_id}/undo, GET /settings/levels, GET /settings/export, POST /settings/import
- `sheet_items.py`: POST /profiles/{profile_id}/sheet/{section}/items, PUT /profiles/{profile_id}/sheet/{section}/items/{index}, POST /profiles/{profile_id}/sheet/{section}/items/{index}/restore, POST /profiles/{profile_id}/sheet/{section}/items/{index}/remove
- `sources.py`: GET /profiles/{profile_id}/sources, POST /profiles/{profile_id}/sources, PATCH /sources/{source_id}, DELETE /sources/{source_id}, POST /profiles/{profile_id}/sources/discover, POST /profiles/{profile_id}/sources/manual, GET /sources/ats-companies, POST /sources/{source_id}/relearn
- `sources_counts.py`: GET /profiles/{profile_id}/sources/counts
- `sources_learn.py`: POST /sources/{source_id}/learn, GET /sources/{source_id}/learn, POST /sources/{source_id}/learn/answer, POST /sources/{source_id}/learn/confirm, POST /sources/{source_id}/learn/redo-login, DELETE /sources/{source_id}/session, GET /profiles/{profile_id}/learning
- `sources_learn_ctl.py`: POST /sources/{source_id}/learn/pause, POST /sources/{source_id}/learn/step, POST /sources/{source_id}/learn/review, POST /sources/{source_id}/learn/correct
- `sources_limits.py`: GET /settings/sources-limits, PUT /settings/sources-limits
- `sources_raw.py`: GET /profiles/{profile_id}/sources/raw, GET /sources/{source_id}/raw, DELETE /sources/{source_id}/raw
- `stories.py`: GET /profiles/{profile_id}/stories, POST /profiles/{profile_id}/stories/propose, POST /profiles/{profile_id}/stories, PUT /stories/{story_id}, DELETE /stories/{story_id}, POST /applications/{application_id}/debrief, GET /applications/{application_id}/debrief
- `tasks.py`: GET /tasks/active, GET /tasks/{task_id}, POST /tasks/{task_id}/stop, POST /tasks/{task_id}/postpone, POST /tasks/{task_id}/run-now, POST /tasks/{task_id}/retry
- `updates.py`: GET /updates/, POST /updates/check, POST /updates/apply, DELETE /updates/failure
- `uploads.py`: GET /profiles/{profile_id}/uploads/latest, GET /profiles/{profile_id}/uploads/{batch}
- `useractions.py`: GET /profiles/{profile_id}/user-actions, POST /profiles/{profile_id}/user-actions, POST /user-actions/{action_id}/undo, POST /profiles/{profile_id}/user-actions/saved-jobs/{job_id}/undo
- `users.py`: GET /users/, POST /users/, PATCH /users/me, PATCH /users/me/password, GET /users/me, DELETE /users/me, GET /users/signup-open, POST /users/signup, GET /users/{user_id}, PATCH /users/{user_id}, DELETE /users/{user_id}
- `utils.py`: POST /utils/test-email/, GET /utils/health-check/, GET /utils/startup-status/
- `vault.py`: GET /vault/status, POST /vault/setup, POST /vault/unlock, POST /vault/reset-keys, POST /vault/lock

### Ruoli AI

- analista_documenti: 1 prompt (0 skill)
- assistente: 3 prompt (2 skill)
- cacciatore: 3 prompt (2 skill)
- coach_colloquio: 2 prompt (1 skill)
- consigliere: 1 prompt (0 skill)
- copywriter: 16 prompt (8 skill)
- correttore: 2 prompt (1 skill)
- esploratore: 1 prompt (0 skill)
- estrattore: 3 prompt (2 skill)
- indagatore: 1 prompt (0 skill)
- intervistatore: 1 prompt (0 skill)
- lettore_contratto: 1 prompt (0 skill)
- lettore_corsi: 1 prompt (0 skill)
- lettore_foto: 2 prompt (1 skill)
- mappatore_campi: 1 prompt (0 skill)
- rafforza_cv: 3 prompt (2 skill)
- redattore_cv: 2 prompt (1 skill)
- reputazione_soggetto: 2 prompt (1 skill)
- revisore: 2 prompt (1 skill)
- revisore_linkedin: 1 prompt (0 skill)
- selezionatore: 1 prompt (0 skill)
- smistatore: 1 prompt (0 skill)
- sviluppatore: 1 prompt (0 skill)
- valutatore: 1 prompt (0 skill)
- valutatore_lotto: 1 prompt (0 skill)

### Pagine dell'interfaccia

`/`, `/admin`, `/annunci`, `/annunci/confronta`, `/aziende`, `/candidatura/colloquio/$id`, `/candidatura/offerta/$id`, `/candidature`, `/collaudo`, `/collegamenti`, `/componenti`, `/connettori`, `/contatti`, `/cv`, `/errori`, `/importa`, `/login`, `/monitor`, `/obblighi`, `/offerte`, `/preferenze`, `/profilo`, `/recover-password`, `/reset-password`, `/risultati`, `/settings`, `/settings`, `/settings/$section`, `/signup`, `/statistiche`
<!-- GENERATO:FINE -->
