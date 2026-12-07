# Architettura

Schema di SearchJob per chi riprende il lavoro. I dettagli e i perché sono nello spec principale:
[`superpowers/specs/2026-11-08-searchjob-design.md`](superpowers/specs/2026-11-08-searchjob-design.md).
Lo stato e i prossimi passi sono in [`roadmap.md`](roadmap.md). Questo file si aggiorna quando cambia la struttura.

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
| connectors | connettori MCP verso servizi esterni |
| contacts | rubrica dei contatti; `crm.py`: legame, «risentirsi ogni N settimane» (in «Da fare oggi»), chi conosco nell'azienda di un annuncio e bozza di segnalazione (fedele, invio solo dall'utente) |
| courses | corsi gratuiti e finanziati per le lacune |
| dashboard | panoramica in sola lettura, senza token |
| insights | analisi dei risultati delle candidature |
| notes | appunti, solo locali, mai all'AI |
| notifications | notifiche in app; avvisi del sistema operativo (`system.show`, testo solo in ambiente o argomenti) e del browser; promemoria di colloqui e scadenze (`reminders.py`, una volta l'ora) |
| obligations | obblighi NASpI/ADI e registro delle ricerche; `public_services.py`: servizi pubblici e avvisi normativi da `data/servizi.yaml` (fonte e data), scelti con regione ed età facoltative |
| offers | confronto offerte e trattativa |
| plugins | plugin dichiarativi (ruoli, comandi, connettori) |
| updates | controllo delle versioni nuove su GitHub (solo git, nessun dato dell'utente), richiesta di aggiornamento (codice 4) e avviso di aggiornamento non riuscito |
| collaudo | registro del collaudo (solo amministratore): voci versionate in `docs/collaudo/`, esiti e prove in un registro su file **fuori da `data/`** (solo in aggiunta, con blocco; chiave locale `.chiave-carlo` per lo script; una colonna per server: A scrive «capo», B scrive «carlo»); screenshot in WebP (`shots.py`); importa solo `core` |
| api | rotte FastAPI che collegano i moduli all'interfaccia |
| api/mcp_server | server MCP (`python -m searchjob mcp`, stdio) per Claude Desktop: stesse funzioni delle rotte, uscite pseudonimizzate, invii solo con `confirm: true` e il codice del riepilogo |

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
- **Ruolo AI:** cartella `roles/<ruolo>/` copiata da `roles/_template/` (`role.yaml`, `system.md`, eventuali `skills/`),
  chiamata con `ai.runner.run_role`; `tests/ai/test_role_labels.py` vuole etichetta e gruppo in italiano.
- **Confini tra moduli:** ogni modulo espone i nomi usati dagli altri nel suo `__init__.py` (già fatto per
  `profiles`, `cv`, `privacy`); pubblici anche `models`, `service`, `api`, `schemas` e `ai.runner`.
  `tests/test_boundaries.py` conta gli import di file interni di un altro modulo: non possono superare il numero
  in `backend/confini-base.txt` e, quando scendono, la base si abbassa.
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
  `companies/preferred.py`, fermate con codice `applications/stops.py` (`STOP_CODES`, `stop`, per «Andamento»). Finché una tappa non scrive la logica la firma fallisce in modo sicuro (blocco, `Missing`,
  «a mano», «incerto») e `auto_send_enabled` resta spento: nessun pezzo è registrato (lo fa solo I11). Test di
  contratto in `tests/applications/test_invio_contratti.py`.
- **Banca delle risposte (I7):** `resolve` (profilo, formulazione esatta, alias confermato; somiglianza solo senza
  `auto`), alias in `answer_alias` (`confirm_alias`, `suggest_alias`), risposte aperte di motivazione dalla lettera
  verificata in `applications/letter.py::open_answer`. L'aggancio al modulo e la conferma degli alias nell'interfaccia
  non ci sono ancora. Il `ref` della banca è `answer:<id>`: `profiles.answer_origin` lo legge per il cancello (I2).
- **Cancello `pre` e limiti (tappa I1a):** `_send_due` esce subito con `[]` se `gate.auto_send_enabled()` è spento
  (oggi sempre: nessun pezzo registrato) o fuori dalle ore permesse (`gate.in_hours`, feriali 8–19, ora di Roma); il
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
  `Application.outcome` (migrazione 0130: `confermata`, `in_attesa`, `incerto`; vuoto = non tracciato); il periodico
  `poll_outcomes` (ogni 5 minuti) decide le `in_attesa`: risposta dell'azienda dopo il clic → `confermata`, 30 minuti
  senza → `incerto`. `incerto` avvisa («Invio da verificare») e `blocks_auto` ferma ogni nuovo invio automatico di
  quella candidatura (`gate.pre`, `gate.final`, `run_form` prima del browser). Una sfida aperta dal clic, un crash
  dopo `invio_in_corso` e ogni `stops.stop(…, "esito_incerto", …)` (anche il canale email di I3) segnano `incerto`.
  Il pezzo `outcome` non è registrato (lo fa I11).
- **Apprendimento ed esportazione (tappa I9):** `insights/learning.tune_min_vote` (dal periodico di «Da solo») sposta il
  voto minimo di 1, tra 7 e 9, dopo 30 esiti chiusi successivi all'ultimo cambio, con il motivo nel registro
  (`setting_change.reason`, migrazione 0131); il tetto resta al massimo 5. Esperimenti: 30 invii per variante (tetto
  60), colonne del CV e varianti anche nel ramo modulo. `applications/followup.py`: sollecito unico, solo per il
  canale email, mai a chi è escluso o ha chiesto di non essere contattato; da solo dopo 7 giorni lavorativi con
  `auto_send_enabled()`. Esportazione: `GET /profiles/{id}/applications/export` (`applications/export.py`).
- **Aziende preferite (tappa I1c):** tabella `company_preferred` (migrazione 0128), `companies/preferred.py`
  (`preferred`, `add`, `listed`, `remove`; nome riconosciuto come in `excluded`, che viene prima), API
  `/profiles/{id}/companies/preferred`. In «Da solo» `gate.pre` chiede la conferma: l'anteprima resta, notifica
  «pronta», fuori dal tetto del giorno; `gate.final(auto=True)` ricontrolla prima del clic sul modulo. Le spontanee
  accodate da sole (modalità C) tornano bozze al momento dell'invio; `Outreach.confirmed` segna quelle approvate dal
  capo. I solleciti partono solo dal suo clic. Il pezzo «preferite» lo registra I11.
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
- **Client TypeScript:** generato da `scripts/client.sh` dall'OpenAPI del backend; `prepr.sh` lo rigenera
  (`--verifica`) e si ferma se differisce da quello committato.

## Strumenti di sviluppo
- **Controlli:**
  - `scripts/quick.sh`: test, lint e build senza E2E;
  - `scripts/check.sh`: con gli E2E. Dal 03/12/2026 entrambi girano su GitHub Actions, non sul PC: in locale solo
    il file di test che si sta scrivendo e il lint dei file toccati (AGENTS.md, «Ogni task»);
  - `scripts/e2e.sh`: gli E2E sull'interfaccia compilata (`vite build` una volta per esecuzione) servita dal
    backend delle prove su :8010, come nell'app vera, con database e `data/` propri in una cartella temporanea,
    mai l'app vera; `--dev` usa invece il server di sviluppo di Vite su :5180 (solo in locale, errore 420); il setup chiude il giro iniziale e crea un profilo; un test fallito
    lascia la schermata in `frontend/test-results/`, caricata come artefatto del job; la traccia è spenta e si accende
    per una diagnosi con `--trace retain-on-failure` (errore 424);
  - `.github/workflows/check.yml`: verifica su GitHub Actions per ogni PR verso `main`, su Linux e Windows (check.sh senza E2E + 3 giri di E2E per sistema); gratuita perché il repo è pubblico. Si lancia anche a mano (`gh workflow run Verifica -R volog99/SearchJob --ref <branch>`), utile quando il PC non ha memoria per gli E2E.
  - i test del backend usano un database in una cartella temporanea per processo: due suite insieme non si
    toccano;
  - `scripts/prepr.sh`: residui di debug, client TypeScript allineato all'API, tipi, avviso sulla roadmap.
- **Altro:**
  - `third_party/`: progetti open source da cui si copia e si adatta, mai importati a runtime;
  - mappa dei progetti in `riuso/`.
