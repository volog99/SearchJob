# Fase 2 — Ricerca automatica: piano di implementazione

**Stato:** eseguito. Unito a `main` il 09/11/2026 (ultimo commit della fase: `b401017`, correzioni della revisione finale); retrospettiva in `docs/ottimizzazione/fase-2.md`. Le caselle qui sotto non sono state spuntate a posteriori: fa fede questa riga (inventario del 02/12/2026, punto 9).

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Quando l'utente preme "Avvia ricerca", o una volta al giorno in automatico, SearchJob:
1. raccoglie annunci dalle fonti attive (avvisi email dei portali, API Adzuna e Jooble, pagine
   aziendali/CPI, siti di selezione ATS);
2. elimina i doppioni, controlla che i link siano attivi e scarta in locale gli annunci esclusi;
3. assegna i punteggi con l'AI a lotti, spendendo pochi token;
4. propone nuove fonti con la ricerca web, segnala le truffe, impara dagli annunci scartati e suggerisce
   corsi per le lacune ricorrenti.

**Architecture:** Nuovo sotto-modulo `searchjob/jobs/sources/`: un adattatore per tipo di fonte, con
un'interfaccia comune e un registro. Il resto della pipeline è così diviso:
- `jobs/dedup.py` deduplica;
- `jobs/search.py` coordina la ricerca come task in background (`core/tasks.py`);
- `jobs/discovery.py` scopre nuove fonti.

L'AI interviene solo nel punteggio a lotti, nell'analisi approfondita dei migliori annunci e nella
classificazione delle pagine trovate che non hanno né dati strutturati né un ATS riconosciuto.

**Tech Stack:**
- già presenti: FastAPI, SQLModel, httpx;
- nuove: `imap-tools` (IMAP, zero dipendenze) e `ddgs` (ricerca web senza chiave);
- solo per i test: `respx` (finte risposte httpx).

**Spec:** `docs/superpowers/specs/2026-11-08-searchjob-design.md` §7 (fonti, scoperta, ricerca,
anti-truffa, apprendimento) e §10 (impostazioni fonti). Riuso: `docs/riuso/2026-11-08-ricerca-fasi-2-4.md`.

## Global Constraints

- Tutte le regole di `CLAUDE.md` restano valide:
  - pseudonimizzazione prima di ogni provider cloud;
  - nessun campo obbligatorio;
  - test senza rete né token (`respx`, fixture locali, `FakeProvider`);
  - `third_party/` mai importato a runtime.
- **Termini d'uso:**
  - nessuno scraping di LinkedIn, Indeed o InfoJobs: per quei portali si usano solo gli avvisi email;
  - le pagine web si leggono solo se `robots.txt` lo consente, con al massimo 1 richiesta ogni 2
    secondi per dominio e `User-Agent: SearchJob/1.0 (uso personale)`.
- **IMAP in sola lettura:** solo la cartella o l'etichetta configurata, nessun messaggio segnato come
  letto, il corpo delle email non viene conservato (solo gli annunci estratti).
- **Soglie dallo spec:**
  - punteggio di soglia 70;
  - scoperta fonti ogni 30 giorni, ricerca ogni giorno;
  - motivi di scarto: «troppo lontano», «stipendio», «ruolo», «azienda», «altro».
- **Token:**
  - Valutatore a lotti da 10 annunci, con livello forzato `economico`;
  - analisi approfondita solo per gli annunci sopra soglia e mai ripetuta sullo stesso annuncio;
  - il Cacciatore viene chiamato solo per le pagine che non hanno né JSON-LD né un ATS riconosciuto.
- **Regole dalla retrospettiva della Fase 1:**
  - `scripts/quick.sh` dopo ogni modifica e `scripts/check.sh` una volta a fine task;
  - ogni migrazione provata su un database vuoto prima del commit;
  - revisione leggera a fine milestone;
  - interfaccia di ogni milestone in un unico passaggio, con un solo giro di E2E.

## Review Focus

1. **Fonte giù, lenta o modificata** (timeout, HTML cambiato, IMAP con credenziali sbagliate). La fonte
   passa in stato `errore` con il messaggio, la ricerca continua con le altre e il riepilogo lo
   segnala. Test nei Task 3, 5 e 9.
2. **Profilo senza ruoli né zona.** La ricerca usa i ruoli dedotti dalla scheda; se anche la scheda è
   vuota fa una ricerca ampia, senza errori. Test nei Task 9 e 12.
3. **Stesso annuncio da 3 fonti** (avviso LinkedIn, pagina aziendale, Adzuna) con titoli scritti in
   modo leggermente diverso. Deve restare un solo annuncio, con i campi completati dalle varie fonti.
   Test nel Task 6.
4. **Email di avviso con layout sconosciuto o caratteri strani** (charset, HTML rotto). Si usa il
   ripiego oggetto + primo link, senza eccezioni. Test nel Task 3.
5. **Due ricerche avviate insieme** (pulsante più ricerca pianificata). Una sola deve girare e nessun
   annuncio va valutato due volte. Test nel Task 9.

---

## Struttura dei file

```
backend/searchjob/jobs/sources/{__init__.py (registro), base.py, email_alert.py, jsonld.py,
                                adzuna.py, jooble.py, ats/{__init__.py,detect.py,inrecruiting.py,
                                greenhouse.py,lever.py,workday.py,smartrecruiters.py,personio.py}}
backend/searchjob/jobs/{dedup.py, search.py, discovery.py, websearch.py, esco.py, learning.py,
                        scam.py (estende score.scam_signals), models.py (+Source, SearchRun)}
backend/searchjob/mail/imap.py
roles/{valutatore_lotto, cacciatore}/{role.yaml,system.md}
data-static/corsi.yaml
backend/tests/fixtures/{email/*.eml, pages/*.html, ats/*.json}
frontend/src/components/Jobs/{SourcesPanel,SearchSummary,DiscardDialog}.tsx
frontend/src/components/Profile/Gaps.tsx
```

---

## Milestone A — Fondamenta delle fonti (Task 1–6)

### Task 1: Debito della Fase 1 (4 problemi minori)

**Files:**
- Modify: `api/routes/tasks.py`, `core/vault.py`, `ai/runner.py`, `api/routes/ai_settings.py`.
- Test: `backend/tests/test_phase1_debt.py`.

- [ ] **Step 1:** Scrivere i test:
  - `test_task_of_other_user_404`: si legge il `profile_id` dal payload; i task senza profilo sono
    visibili solo all'amministratore;
  - `test_wrong_unlock_keeps_vault_unlocked`: un tentativo sbagliato non blocca una cassaforte già
    aperta;
  - `test_remote_base_url_is_not_local`: un provider `ollama` con host diverso da
    localhost/127.0.0.1/::1/host.docker.internal è trattato come cloud e il testo viene pseudonimizzato;
  - `test_ai_settings_write_requires_superuser`: un utente normale riceve 403 su POST/DELETE/PUT, mentre
    le GET restano accessibili.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare:
  - `is_local(conn) -> bool` basato sull'host di `base_url` o sull'URL predefinito;
  - `Vault.unlock` che non tocca `_key` se la password è sbagliata e la cassaforte è già aperta;
  - nelle route di scrittura di `ai_settings`, la dipendenza `get_current_active_superuser`;
  - il controllo del proprietario in `tasks.py`.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS. Poi `scripts/quick.sh`.
- [ ] **Step 5:** Commit: `fix: debito Fase 1 (permessi task, sblocco cassaforte, provider locale da host, impostazioni AI admin)`.

### Task 2: Modello `Source`, annuncio grezzo e registro degli adattatori

**Files:**
- Create: `jobs/sources/base.py`, `jobs/sources/__init__.py`.
- Modify: `jobs/models.py` (`Source`; campi aggiunti a `Job`).
- Test: `backend/tests/jobs/test_sources_base.py`.

**Interfaces:**
- Produces:
  - `RawJob(BaseModel)`, che estende `JobPosting` con:
    - `source_kind: str`;
    - `external_id: str|None`;
    - `fetched_at: datetime`;
    - `raw: dict` (mai il corpo di un'email).
  - `class SourceAdapter(Protocol)`:
    - `kind: str`;
    - `fetch(source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]`.
  - `SearchQuery(roles: list[str], zone: str|None, radius_km: int|None, keywords: list[str])`.
  - `register_adapter(adapter)`, `get_adapter(kind) -> SourceAdapter`.
  - Tabella `Source(id, profile_id, kind, name, config JSON, status: "attiva"|"disattiva"|"proposta"|"errore", last_error, last_run_at, created_at)`.
  - Il campo `config` contiene:
    - `url` e `tenant` per le pagine e gli ATS;
    - `folder` per IMAP;
    - il riferimento alla chiave nella cassaforte per le API (`secret_name`).
  - Campi aggiunti a `Job`:
    - `source_id|None`;
    - `canonical_key: str|None` (indice);
    - `fingerprint: int|None`;
    - `posted_at: datetime|None`;
    - `active: bool = True`.
  - `normalize(raw: RawJob) -> JobPosting`: pulisce gli spazi, ricava `comune` con
    `jobs/geo.find_comune` a partire da `location`, converte lo stipendio con `parse_salary_it`.
  - API:
    - `GET /profiles/{id}/sources`;
    - `POST /profiles/{id}/sources` (aggiunta manuale: kind + config);
    - `PATCH /sources/{id}` (attiva o disattiva);
    - `DELETE /sources/{id}`.
  - Le fonti predefinite vengono create alla prima lettura: `email_alert` disattiva finché IMAP non è
    configurato, `manual`.

- [ ] **Step 1:** Scrivere i test:
  - `test_normalize_extracts_comune_and_salary`;
  - `test_source_crud_ownership`;
  - `test_unknown_adapter_kind_raises`;
  - `test_default_sources_created_once`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce e la migrazione `0014_sources`, provata su un database vuoto.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS. Poi `scripts/quick.sh`.
- [ ] **Step 5:** Commit: `feat(jobs): fonti con adattatori e annuncio grezzo normalizzato`.

### Task 3: IMAP e avvisi email dei portali

**Files:**
- Create: `mail/imap.py`, `jobs/sources/email_alert.py`.
- Create: `backend/tests/fixtures/email/{linkedin.eml,indeed.eml,infojobs.eml,sconosciuto.eml,charset_rotto.eml}`.
  Sono email **finte**, scritte riproducendo il markup degli avvisi; nessuna email reale.
- Modify: `applications/models.py` (`MailAccount` + `imap_host`, `imap_port=993`, `alerts_folder="Annunci"`),
  `api/routes/applications.py` (impostazioni IMAP), `components/Settings/MailSection.tsx`.
- Test: `backend/tests/jobs/test_email_alert.py`.

**Interfaces:**
- Produces:
  - `fetch_alert_messages(account, password, folder, since: date) -> list[AlertMessage(sender, subject, html, text, date)]`:
    usa `imap-tools`, `mark_seen=False` e legge solo la cartella indicata.
  - `parse_alert(msg: AlertMessage) -> list[RawJob]`. Porta `third_party/job-radar-agent/job_radar/sources/email_alerts.py`
    (con `html.parser`) e la tabella `BOARDS`/regex ID di `third_party/JobRadar/jobradar/sources/email_alerts.py`.
    Aggiunge i mittenti italiani: infojobs.it, jobrapido, subito.it, Randstad, Adecco, Gi Group,
    Manpower, SIISL. Per un mittente sconosciuto il ripiego è oggetto + primo link di annuncio.
  - Adattatore `email_alert`: `fetch` legge le email arrivate dopo `last_run_at`, o degli ultimi 7
    giorni.
  - Credenziali IMAP: la stessa password per app dell'SMTP, salvata in `smtp:<address>`.

- [ ] **Step 1:** Scrivere i test:
  - `test_linkedin_alert_extracts_jobs_with_external_id`;
  - `test_indeed_and_infojobs_alerts`;
  - `test_unknown_sender_fallback_subject_and_link`;
  - `test_broken_charset_no_exception`;
  - `test_fetch_never_marks_seen` (IMAP finto con `MailBox` sostituito via monkeypatch);
  - `test_wrong_credentials_sets_source_error`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce; `uv add imap-tools`; migrazione `0015_imap`.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(sources): avvisi email dei portali via IMAP in sola lettura`.

### Task 4: Pagine con dati strutturati (JSON-LD `JobPosting`)

**Files:**
- Create: `jobs/sources/jsonld.py`.
- Create: `backend/tests/fixtures/pages/{annuncio_jsonld.html,graph_jsonld.html,elenco_sitemap.xml,senza_jsonld.html}`.
- Test: `backend/tests/jobs/test_jsonld.py`.

**Interfaces:**
- Produces:
  - `extract_jobpostings(html: str, url: str) -> list[RawJob]`. Gestisce `@graph`, le liste, `@type`
    come lista, `hiringOrganization`, `jobLocation.address.addressLocality`, `baseSalary`,
    `validThrough` → `expires_at` ed `employmentType`. Senza dipendenze (`html.parser` + `json`).
  - `listing_urls(base_url: str, client) -> list[str]`: legge `sitemap.xml` (anche indice di sitemap) e
    restituisce gli URL che sembrano annunci (`/lavor|job|career|posizion|offert/`), al massimo 200.
  - Adattatore `html_page`: `fetch` legge le pagine elenco dalla sitemap, oppure l'URL configurato,
    rispettando robots e il ritmo per dominio (`fetch_page` di `jobs/manual.py`, esteso con un limitatore
    per dominio).

- [ ] **Step 1:** Scrivere i test:
  - `test_single_jsonld_jobposting`;
  - `test_graph_and_type_list`;
  - `test_salary_and_valid_through`;
  - `test_page_without_jsonld_returns_empty`;
  - `test_sitemap_filters_job_urls`;
  - `test_rate_limit_per_domain` (orologio finto).
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(sources): pagine con JSON-LD JobPosting senza AI`.

### Task 5: API Adzuna e Jooble

**Files:**
- Create: `jobs/sources/adzuna.py`, `jobs/sources/jooble.py`, `backend/tests/fixtures/ats/{adzuna.json,jooble.json}`.
- Test: `backend/tests/jobs/test_api_sources.py` (con `respx`).

**Interfaces:**
- Produces:
  - Adattatori `api_adzuna` e `api_jooble`, portati da `third_party/JobRadar/jobradar/sources/aggregators.py`:
    - Adzuna con paese `it` e `what`/`where`/`distance`;
    - Jooble con POST JSON `keywords`/`location`/`radius`.
  - Chiavi nella cassaforte: `api:adzuna` (`app_id:app_key`) e `api:jooble`.
  - API: `PUT /settings/sources/keys` (solo per l'amministratore).

- [ ] **Step 1:** Scrivere i test:
  - `test_adzuna_maps_fields_and_salary`;
  - `test_jooble_maps_fields`;
  - `test_missing_key_sets_source_error_message`;
  - `test_timeout_sets_error_not_raise`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce; `uv add --dev respx`.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(sources): API Adzuna e Jooble`.

### Task 6: Deduplica

**Files:**
- Create: `jobs/dedup.py`; `data-static/aggregator-domains.txt` (copiato da `third_party/career-ops/data-static/`).
- Test: `backend/tests/jobs/test_dedup.py`.

**Interfaces:**
- Produces:
  - `native_id(url) -> str|None`: regex degli ID di LinkedIn, Indeed, InfoJobs e Glassdoor, da JobRadar.
  - `canonical_key(url) -> str|None`: toglie i parametri di tracciamento e `/apply` e unifica gli host
    di Workday, SmartRecruiters e Greenhouse. Porta `third_party/AIHawk/src/aihawk/key.sql` e
    `ai-job-search/tools/job_key.py`.
  - `simhash(text) -> int` e `near_duplicate(a, b) -> bool` (distanza di Hamming ≤ 3), da
    `career-ops/fingerprint-core.mjs`.
  - `same_job(a: JobPosting, b: JobPosting) -> bool`:
    1. stesso ID nativo o stessa chiave canonica;
    2. altrimenti azienda normalizzata (`normalize_name` di `profiles/sheet.py`) uguale, titolo con
       somiglianza ≥ 0.85 (`difflib`) e stesso comune o comune mancante;
    3. altrimenti testo quasi uguale (SimHash).
  - `merge(primary: JobPosting, other: JobPosting) -> JobPosting`: tiene il primo valore non vuoto di
    ogni campo; per la descrizione tiene la più lunga.
  - `upsert_jobs(session, profile, raws: list[RawJob]) -> tuple[new: list[Job], merged: int]`.

- [ ] **Step 1:** Scrivere i test:
  - `test_same_job_from_three_sources_merged_once` (Review Focus 3);
  - `test_tracking_params_ignored`;
  - `test_different_jobs_same_company_kept`;
  - `test_merge_fills_missing_fields`;
  - `test_aggregator_url_not_used_as_identity`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS. Poi `scripts/check.sh` e revisione leggera della
      milestone.
- [ ] **Step 5:** Commit: `feat(jobs): deduplica tra fonti (ID nativi, chiave canonica, fuzzy, SimHash)`.
      PR della Milestone A, unita quando è verde.

---

## Milestone B — Ricerca e punteggio (Task 7–9)

### Task 7: Scanner dei siti di selezione (ATS) pubblici

**Files:**
- Create: `jobs/sources/ats/{detect.py,inrecruiting.py,greenhouse.py,lever.py,workday.py,smartrecruiters.py,personio.py}`.
- Create: `backend/tests/fixtures/ats/*.json` (risposte finte).
- Test: `backend/tests/jobs/test_ats.py`.

**Interfaces:**
- Produces:
  - `detect_ats(url) -> tuple[kind, tenant]|None`, portato da `third_party/career-ops/ats-vendor.mjs`.
  - Un adattatore `ats_<piattaforma>` per ciascun sistema, portato da
    `third_party/career-ops/providers/<nome>.mjs`. Per Workday si usa anche
    `job-ops/career-boards/workday/src/workday-url-to-cxs.ts`. Parametri:
    - InRecruiting: `<tenant>.intervieweb.it`;
    - Greenhouse: `boards-api`;
    - Lever: `api.lever.co/v0/postings`;
    - Workday: CXS;
    - SmartRecruiters: `api.smartrecruiters.com/v1/companies/{c}/postings`;
    - Personio: `{c}.jobs.personio.de/xml`.
  - Il canale di candidatura è sempre `form`, con `apply_url` del sito di selezione.

- [ ] **Step 1:** Scrivere i test:
  - `test_detect_each_vendor`;
  - un `test_<vendor>_maps_postings` per ciascun sistema;
  - `test_filter_by_query_roles_locally` (prima della raccolta si tengono solo i titoli pertinenti);
  - `test_vendor_http_error_sets_source_error`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(sources): scanner ATS (InRecruiting, Greenhouse, Lever, Workday, SmartRecruiters, Personio)`.

### Task 8: Valutatore a lotti e livello forzato per ruolo

**Files:**
- Create: `roles/valutatore_lotto/{role.yaml,system.md}`, una versione compatta del prompt di
  `roles/valutatore/system.md` che lavora su annunci già strutturati.
- Modify: `ai/recommend.py` (`RoleRequirements.level: Level|None`), `ai/runner.py` (usa il livello del
  ruolo se è indicato).
- Modify: `jobs/score.py` (`score_batch`).
- Test: `backend/tests/jobs/test_batch_score.py`.

**Interfaces:**
- Produces:
  - Output del ruolo `valutatore_lotto`: `{"results":[{"id","fit","pros","gaps","scam_flags"}]}`, con
    al massimo 10 elementi.
  - `score_batch(session, profile, jobs: list[Job]) -> list[JobMatch]`:
    1. lotti da 10, livello `economico`;
    2. un `id` mancante o non valido → quell'annuncio torna in coda per il lotto successivo, senza
       inventare punteggi;
    3. `score_job` (punteggio finale con ATS e preferenze) per ogni risultato.
  - `deep_analyze(session, profile, job)`: ruolo `valutatore` esistente sui soli annunci con
    `score ≥ soglia` che non hanno già `JobMatch.deep`. Il campo `deep: bool` viene aggiunto a `JobMatch`.

- [ ] **Step 1:** Scrivere i test:
  - `test_batch_of_23_makes_3_calls`;
  - `test_role_level_forces_economico_model`;
  - `test_missing_id_requeued_not_invented`;
  - `test_deep_only_above_threshold_and_once`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce; migrazione `0016_deep`.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(jobs): Valutatore a lotti economico e analisi approfondita una sola volta`.

### Task 9: Pipeline di ricerca, pianificazione e API

**Files:**
- Create: `jobs/search.py`.
- Modify: `jobs/models.py` (`SearchRun`), `core/tasks.py` (pianificazione periodica), `api/routes/jobs.py`.
- Test: `backend/tests/jobs/test_search.py`.

**Interfaces:**
- Produces:
  - `build_query(profile) -> SearchQuery`:
    - ruoli dalle preferenze, altrimenti da `basics.label` e dai ruoli della scheda;
    - zona dalle preferenze, altrimenti dalla città della scheda;
    - tutto vuoto → ricerca ampia (Review Focus 2).
  - `run_search(session, profile) -> SearchRun`:
    1. per ogni fonte attiva, `adapter.fetch`; un errore aggiorna `Source.status="errore"` e la ricerca
       continua;
    2. `upsert_jobs`;
    3. `link_alive` (riusato da `applications/quick_apply.py`) per i nuovi annunci che hanno un URL;
    4. `hard_exclusions` e filtro sulla distanza;
    5. `score_batch`;
    6. `deep_analyze`.
  - Tabella `SearchRun(id, profile_id, started_at, finished_at, collected, new, merged, excluded, scored, above_threshold, errors JSON, status)`.
  - Lock per profilo: se c'è già una `SearchRun` con `status="in_corso"` da meno di 30 minuti, non si
    avvia una seconda ricerca (Review Focus 5).
  - `schedule_due()`: chiamata dal worker ogni minuto; avvia `search.run` per i profili che non hanno
    ricerche nelle ultime 24 ore e `discovery.run` per quelli fermi da 30 giorni.
  - API:
    - `POST /profiles/{id}/search` → Task;
    - `GET /profiles/{id}/search/last` → `SearchRun`.

- [ ] **Step 1:** Scrivere i test:
  - `test_pipeline_counts_and_threshold`;
  - `test_failing_source_does_not_stop_others`;
  - `test_concurrent_search_runs_once`;
  - `test_empty_profile_broad_search_no_error`;
  - `test_dead_link_marks_job_inactive`;
  - `test_schedule_due_daily`.

  Tutti con adattatori finti registrati nel test.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce; migrazione `0017_search_run`.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS. Poi `scripts/check.sh` e revisione leggera.
- [ ] **Step 5:** Commit: `feat(jobs): ricerca automatica pianificata con riepilogo`. PR della Milestone B,
      unita quando è verde.

---

## Milestone C — Scoperta fonti (Task 10–12)

### Task 10: Ricerca web

**Files:**
- Create: `jobs/websearch.py`.
- Test: `backend/tests/jobs/test_websearch.py`.

**Interfaces:**
- Produces:
  - `SearchBackend(Protocol).search(query: str, max_results=10) -> list[WebResult(url, title, snippet)]`.
  - Implementazioni:
    - `DdgsBackend`, predefinito, senza chiave (`uv add ddgs`);
    - `TavilyBackend`, con chiave `api:tavily` (POST `api.tavily.com/search` via httpx).
  - `get_backend()`: Tavily se c'è la chiave, altrimenti ddgs.
  - Un errore restituisce `[]` con un messaggio salvato.
  - La ricerca integrata del provider AI richiede il tool use, che arriverà nella Fase 3.

- [ ] **Step 1:** Scrivere i test:
  - `test_tavily_maps_results` (`respx`);
  - `test_ddgs_backend_wraps_library` (libreria sostituita via monkeypatch);
  - `test_backend_error_returns_empty`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(jobs): ricerca web con ddgs o Tavily`.

### Task 11: Sinonimi e competenze ESCO in italiano

**Files:**
- Create: `jobs/esco.py`, `scripts/esco_download.py`, `backend/tests/fixtures/esco/occupations_it_mini.csv`.
- Test: `backend/tests/jobs/test_esco.py`.

**Interfaces:**
- Produces:
  - `load_index(path=data/esco) -> EscoIndex|None`: legge `occupations_it.csv` (`preferredLabel`,
    `altLabels`, `conceptUri`) e `skills_it.csv`.
  - Se il file manca restituisce `None`. Ogni funzione che lo usa ha un ripiego senza ESCO.
  - `synonyms(role: str) -> list[str]`: sinonimi da `altLabels`, al massimo 8.
  - `skill_group(skill: str) -> str|None`.
  - `scripts/esco_download.py`: scarica l'export CSV ufficiale in italiano in `data/esco/` (passo manuale
    descritto in `docs/avvio.md`).

- [ ] **Step 1:** Scrivere i test:
  - `test_synonyms_from_alt_labels` (con la fixture ridotta);
  - `test_missing_index_returns_none_and_fallback`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(jobs): sinonimi ESCO in italiano (facoltativi)`.

### Task 12: Scoperta fonti con il Cacciatore

**Files:**
- Create: `jobs/discovery.py`, `roles/cacciatore/{role.yaml,system.md}` (classifica una pagina: è un
  elenco di annunci? come si legge?).
- Modify: `api/routes/jobs.py`.
- Test: `backend/tests/jobs/test_discovery.py`.

**Interfaces:**
- Produces:
  - `discovery_queries(profile) -> list[str]`: al massimo 12 query, per esempio:
    - `site:intervieweb.it <ruolo> <provincia>`;
    - `"lavora con noi" <settore> <provincia>`;
    - `site:myworkdayjobs.com Italia <ruolo>`;
    - agenzie e CPI della provincia.

    I ruoli vengono da `build_query`, più i sinonimi ESCO se l'indice è disponibile.
  - `classify_url(url, client) -> ProposedSource|None`, in quest'ordine:
    1. `detect_ats` → `ats_<kind>`;
    2. pagina con JSON-LD `JobPosting` o sitemap con annunci → `html_page`;
    3. robots non consente la lettura → scartata;
    4. altrimenti ruolo `cacciatore` sul testo ripulito della pagina, al massimo 6.000 caratteri:
       solo se indica `is_job_listing=true` → `html_page`.
  - `run_discovery(session, profile) -> list[Source]`: crea fonti con `status="proposta"`, senza
    duplicare quelle già presenti (stesso dominio e kind).
  - API: `POST /profiles/{id}/sources/discover` → Task.

- [ ] **Step 1:** Scrivere i test:
  - `test_queries_from_profile_and_esco`;
  - `test_ats_url_classified_without_ai` (`FakeProvider.calls` vuoto);
  - `test_jsonld_page_classified_without_ai`;
  - `test_robots_disallow_skipped`;
  - `test_ai_used_only_for_unknown_pages`;
  - `test_no_duplicate_proposals`;
  - `test_empty_profile_still_generates_queries`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS. Poi `scripts/check.sh` e revisione leggera.
- [ ] **Step 5:** Commit: `feat(jobs): scoperta fonti con ricerca web, ATS, JSON-LD e Cacciatore`.
      PR della Milestone C, unita quando è verde.

---

## Milestone D — Qualità e interfaccia (Task 13–16)

### Task 13: Anti-truffa esteso

**Files:**
- Create: `jobs/scam.py` (sostituisce `scam_signals` di `jobs/score.py`, che resta come alias).
- Create: `data-static/stipendi-riferimento.yaml` (fasce indicative per alcuni ruoli comuni).
- Test: `backend/tests/jobs/test_scam.py`.

**Interfaces:**
- Produces:
  - `scam_signals(posting, text) -> list[str]`. Oltre alle regole attuali aggiunge:
    - "task scam" (mi piace, recensioni o video pagati);
    - gruppi WhatsApp o Telegram;
    - depositi o "attivazione" a pagamento;
    - corsi o materiali a pagamento;
    - money muling (ricevere e girare bonifici);
    - offerta senza colloquio né contratto;
    - dominio dell'email incoerente con l'azienda (email gratuita per aziende con un sito proprio);
    - stipendio oltre 2 volte il massimo della fascia di riferimento.

    I segnali sono adattati da `third_party/career-ops/modes/oferta-signals/*`.

- [ ] **Step 1:** Scrivere un test per segnale, più `test_legit_posting_no_signals`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(jobs): segnali di truffa italiani estesi`.

### Task 14: Apprendimento dagli scarti, lacune → corsi

**Files:**
- Create: `jobs/learning.py`, `data-static/corsi.yaml` (link di ricerca parametrici: portale GOL della
  regione, Federica, EduOpen, Syllabus, SIISL; indicizzati per gruppo di competenza).
- Modify: `api/routes/jobs.py` (motivo obbligatorio tra quelli dello spec, più una nota facoltativa).
- Test: `backend/tests/jobs/test_learning.py`.

**Interfaces:**
- Produces:
  - `record_discard(session, match, reason, note)`.
  - `learned_adjustments(profile) -> dict`: per ogni motivo, una piccola penalità sugli annunci simili:
    - «troppo lontano» → distanza;
    - «stipendio» → soglia di stipendio;
    - «ruolo» → parole del titolo;
    - «azienda» → azienda.

    La penalità per motivo va da -2 a -10 e viene applicata da `soft_adjustment`.
  - `preference_suggestions(profile) -> list[Suggestion]`: per esempio 3 scarti «troppo lontano» →
    "Vuoi ridurre il raggio a X km?". Le suggestioni non si applicano mai da sole.
  - `recurring_gaps(profile, min_count=3) -> list[Gap(skill, count, courses)]`: aggregate dalle `gaps`
    dei `JobMatch` degli ultimi 60 giorni; i corsi vengono da `corsi.yaml`, scelti per regione e gruppo
    ESCO.
  - API:
    - `GET /profiles/{id}/suggestions`;
    - `GET /profiles/{id}/gaps`.

- [ ] **Step 1:** Scrivere i test:
  - `test_discard_reason_lowers_similar_scores`;
  - `test_suggestion_after_three_distance_discards`;
  - `test_recurring_gap_with_courses`;
  - `test_no_data_no_suggestions_no_error`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce; migrazione `0018_learning`, se servono nuove colonne.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(jobs): apprendimento dagli scarti e lacune con corsi suggeriti`.

### Task 15: Interfaccia Annunci e Profilo (un unico passaggio)

**Files:**
- Create: `components/Jobs/{SourcesPanel,SearchSummary,DiscardDialog}.tsx`, `components/Profile/Gaps.tsx`.
- Modify: `routes/_layout/annunci.tsx`, `routes/_layout/index.tsx`, `components/Settings/MailSection.tsx`
  (IMAP).
- Test: `frontend/tests/search.spec.ts`.

**Interfaces:**
- Consumes: le API dei Task 2, 5, 9, 12 e 14 (client rigenerato una sola volta all'inizio del task).
- Produces:
  - Pagina Annunci, dall'alto:
    1. "Avvia ricerca" con lo stato in corso;
    2. riepilogo dell'ultima ricerca (raccolti → nuovi → esclusi → valutati → sopra soglia, più le fonti
       in errore);
    3. pannello Fonti: caselle attiva/disattiva, "Trova nuove fonti", etichetta "Proposta nuova",
       messaggio d'errore;
    4. filtri (Sopra soglia, Nuovi, Salvati, Tutti);
    5. "Scarta" che apre la scelta del motivo.
  - Profilo: riquadro "Competenze richieste spesso" con i corsi e le suggestioni da confermare.

- [ ] **Step 1:** Scrivere i test E2E (risposte API simulate dove servono AI o rete):
  - `search.spec.ts::avvia ricerca mostra riepilogo`;
  - `::attiva fonte proposta`;
  - `::scarta con motivo`;
  - `::lacune con corsi nel profilo`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare i componenti.
- [ ] **Step 4:** Eseguire `scripts/check.sh` (un solo giro). Atteso: tutto verde.
- [ ] **Step 5:** Commit: `feat(ui): ricerca automatica, fonti, scarti con motivo, lacune`.

### Task 16: Chiusura della fase

**Files:**
- Modify: `docs/avvio.md` (avvisi email: come creare gli avvisi sui portali e la cartella "Annunci";
  chiavi Adzuna, Jooble e Tavily facoltative; download ESCO), `docs/ottimizzazione/fase-2.md`,
  `README.md`.

- [ ] **Step 1:** Scrivere la retrospettiva token per task e milestone e applicare le ottimizzazioni a
      regole, script o skill.
- [ ] **Step 2:** Eseguire `scripts/check.sh` e la prova reale via API sul server avviato: fonti
      `html_page` su una fixture servita in locale, ricerca, riepilogo.
- [ ] **Step 3:** Revisione finale indipendente dell'intero branch, poi un solo passaggio di correzione
      con test RED→GREEN.
- [ ] **Step 4:** Commit e PR della Milestone D, unita quando è verde.
