# Fase 1 — Profilo e prima candidatura: piano di implementazione

**Stato:** eseguito. Unito a `main` l'08/11/2026 (ultimo commit della fase: `c560c6b`, milestone D); retrospettiva in `docs/ottimizzazione/fase-1.md`. Le caselle qui sotto non sono state spuntate a posteriori: fa fede questa riga (inventario del 02/12/2026, punto 9).

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Al termine della fase l'utente avvia SearchJob in locale ed entra con il login. Poi può:
- collegare un provider AI;
- creare uno o più profili;
- caricare i documenti e ottenere la scheda personale, i controlli e l'archivio con nomi
  automatici;
- impostare preferenze, contatti e banca risposte;
- generare il CV (Europass e moderno, in PDF e DOCX);
- incollare un annuncio e ottenere un punteggio;
- inviare una candidatura veloce via email.

**Architecture:** Monolite FastAPI (package `searchjob`) con SQLModel su SQLite. Lo scheletro
(login, utenti, migrazioni, frontend React, Docker, test) viene da
`third_party/full-stack-fastapi-template`. I moduli di dominio (`privacy`, `ai`, `profiles`,
`documents`, `cv`, `jobs`, `applications`) espongono funzioni pubbliche piccole. L'AI passa sempre
da `ai.runner.run_role()`, che pseudonimizza prima di ogni provider non locale. Le operazioni lunghe
sono Task in background con stato persistito.

**Tech Stack:**
- Backend: Python 3.12+, FastAPI, SQLModel, Alembic, httpx, cryptography, argon2-cffi, pypdf,
  python-docx, Jinja2, Playwright (Python), jsonschema, Pillow, numpy (per la MRZ),
  pytesseract (facoltativo a runtime).
- Frontend: React 19, Vite, TanStack Router/Query, Tailwind, shadcn/ui, bun.

**Spec:** `docs/superpowers/specs/2026-11-08-searchjob-design.md`. La mappa dei pezzi da riusare è
in `docs/riuso/2026-11-08-progetti-open-source.md`.

## Global Constraints

- Il package Python è `searchjob` in `backend/searchjob/`; i test sono in `backend/tests/`; il
  frontend è in `frontend/`.
- Database: SQLite in `data/searchjob.db` con WAL attivo. `data/` non va mai in git.
- Nessun testo verso un provider non locale senza `privacy.pseudonymize()`. Il runner lo impone e
  un test lo verifica.
- I documenti di categoria `identita` non passano mai dal runner AI e non vengono mai allegati senza
  conferma esplicita.
- Nessun campo del profilo, delle preferenze o dei contatti è obbligatorio. Ogni task che li legge
  ha un test con valore vuoto.
- L'AI non inventa fatti: CV, lettera e risposte passano da `cv.fidelity.check_fidelity()`. Una
  violazione blocca l'invio.
- I test non consumano token e non usano la rete: si usano `backend/tests/fakes/fake_provider.py`
  e le fixture locali.
- Testi dell'interfaccia in italiano, identificatori in inglese. I prompt stanno in
  `roles/<ruolo>/`, mai nel codice.
- Il codice portato da `third_party/` porta in testa `# Adattato da <progetto>/<percorso>`;
  `third_party/` non si importa mai.
- Nuove dipendenze ammesse solo se elencate nel Tech Stack.
- **Anonimizzazione (decisione di questa fase, aggiorna lo spec §5):** si usano riconoscitori
  deterministici italiani più i valori noti del profilo, sul modello di
  `career-ops/lib/privacy-guard.mjs`. Presidio/spaCy non si usano: troppo pesanti. Obiettivo:
  richiamo ≥ 98% sugli identificativi diretti delle fixture.
- Soglie fisse dallo spec:
  - avviso scadenza a 60 giorni;
  - buco di carriera oltre 3 mesi;
  - soglia del punteggio a 70;
  - un solo nuovo tentativo quando l'output non rispetta lo schema;
  - formato dei nomi in archivio
    `<Categoria>_<Tipo>_<Cognome>[_<dettaglio>][_scad<AAAA-MM>].<ext>`.

## Review Focus

1. **Profilo completamente vuoto** (nessun documento, nessuna preferenza, nessun contatto).
   Punteggio, CV e candidatura veloce non devono andare in errore: producono risultati ridotti o
   portano a "Serve intervento". Test nei Task 16, 18 e 22.
2. **Foto da smartphone o PDF scansionato senza Tesseract installato.** Il documento resta
   "da verificare" con un messaggio chiaro e non va in errore. Test nel Task 11.
3. **Formati italiani:**
   - date "03/2022", "mar 2022", "marzo 2022", "ad oggi";
   - stipendi "1.400 €" e "35.000,00";
   - cognomi con apostrofi e accenti ("D'Angelo", "Nicolò") nei nomi di archivio e nella
     pseudonimizzazione.

   Test nei Task 10, 13 e 14.
4. **Errori dell'AI:** JSON malformato o troncato, provider giù, budget esaurito. Il sistema usa il
   modello successivo, oppure il Task finisce in errore con "Riprova"; mai un'eccezione non
   gestita. Test nei Task 5 e 8.
5. **Doppioni:** stesso file caricato due volte, doppio clic su "Candidatura veloce". Ne risulta
   un solo documento e una sola candidatura. Test nei Task 11 e 22.

---

## Struttura dei file

```
backend/searchjob/
  main.py, api/{main.py,deps.py,routes/*.py}          # dallo scheletro + route nostre
  core/{config.py,db.py,security.py}                  # dallo scheletro, SQLite
  core/vault.py, core/files.py, core/tasks.py, core/audit.py
  models.py                                           # importa i modelli di tutti i moduli (Alembic)
  privacy/{recognizers.py,pseudonymize.py,sanitize.py}
  ai/{providers/base.py,providers/anthropic.py,providers/openai_compat.py,jsonutil.py,
      catalog.py,recommend.py,roles.py,runner.py,models.py}
  profiles/{models.py,sheet.py,preferences.py,answers.py,contacts.py}
  documents/{models.py,extract.py,ocr.py,naming.py,identity.py,mrz/ (porting di mrzmini),ingest.py}
  checks/{rules.py,models.py}
  cv/{render.py,docx.py,fidelity.py,templates/{moderno.html.j2,europass.html.j2,lettera.html.j2}}
  jobs/{models.py,manual.py,score.py,ats.py,rules.py,geo.py}
  applications/{models.py,quick_apply.py,mailer.py}
roles/<ruolo>/{role.yaml,system.md}                   # analista_documenti, revisore, redattore_cv,
                                                      # valutatore, copywriter
catalog/models.yaml
data-static/comuni.json                               # derivato da third_party/comuni-italiani
frontend/src/routes/_layout/{index.tsx (Profilo),preferenze.tsx,annunci.tsx,candidature.tsx,
                             impostazioni.tsx}
frontend/src/components/{Profile,Jobs,Applications,Settings,Onboarding}/*
```

---

## Milestone A — Base (Task 1–4)

### Task 1: Scheletro del progetto da full-stack-fastapi-template

**Files:**
- Create: `backend/` copiato da `third_party/full-stack-fastapi-template/backend/`, con il package
  `app` rinominato in `searchjob`.
- Create: `frontend/` copiato da `third_party/full-stack-fastapi-template/frontend/`.
- Create: `compose.yml`, `.env.example`.
- Delete: tutto ciò che riguarda `Item` (modello, route, test, migrazioni, componenti
  `frontend/src/components/Items`, `routes/_layout/items.tsx`).
- Modify: `backend/searchjob/core/config.py`:
  - `DATABASE_URL: str = "sqlite:///../data/searchjob.db"`;
  - eliminare il validator Postgres e la dipendenza `psycopg`;
  - eliminare `SENTRY_DSN` e la dipendenza `sentry-sdk`.
- Modify: `backend/searchjob/core/db.py`: con SQLite usa
  `connect_args={"check_same_thread": False}` e un listener `connect` che esegue
  `PRAGMA journal_mode=WAL`.
- Modify: migrazioni Alembic: cancellare quelle del template e generarne una iniziale nuova
  (`0001_users`).
- Test: `backend/tests/` (test di login e utenti del template, adattati).

- [ ] **Step 1:** Copiare le cartelle, rinominare `app` → `searchjob` (import, `alembic.ini`,
      `scripts/*.sh`, `Dockerfile`), rimuovere Item, Postgres e Sentry.
- [ ] **Step 2:** Scrivere il test `backend/tests/core/test_db.py::test_sqlite_wal_enabled`: apre
      una sessione ed esegue `PRAGMA journal_mode`. Atteso: `"wal"`.
- [ ] **Step 3:** Eseguire `cd backend && uv sync && uv run alembic revision --autogenerate -m users && uv run pytest -q`.
      Atteso: tutti i test passano (login, utenti, WAL).
- [ ] **Step 4:** Eseguire `cd frontend && bun install && bun run build`. Atteso: build senza
      errori.
- [ ] **Step 5:** Scrivere `compose.yml` con il servizio `backend` (immagine con `tesseract-ocr`,
      `tesseract-ocr-ita` e Chromium per Playwright, volume `./data:/app/data`) e il servizio
      `frontend`. Testi dell'interfaccia: `Logo` → "SearchJob"; voci del menu Profilo, Annunci,
      Candidature e icona Impostazioni.
- [ ] **Step 6:** Commit: `feat: scheletro FastAPI+React da full-stack-fastapi-template su SQLite`.

### Task 2: Cassaforte e file cifrati

**Files:**
- Create: `backend/searchjob/core/vault.py`, `backend/searchjob/core/files.py`,
  `backend/searchjob/api/routes/vault.py`.
- Test: `backend/tests/core/test_vault.py`, `backend/tests/core/test_files.py`.

**Interfaces:**
- Produces:
  - `derive_key(password: str, salt: bytes) -> bytes`: Argon2id con time_cost=3,
    memory_cost=65536, parallelism=2, 32 byte.
  - `encrypt(key: bytes, data: bytes) -> bytes`: AES-256-GCM, nonce di 12 byte in testa.
  - `decrypt(key: bytes, blob: bytes) -> bytes`.
  - `class Vault`: `setup(password)`, `unlock(password) -> bool`, `lock()`, `is_unlocked: bool`,
    `put_secret(name: str, value: str)`, `get_secret(name) -> str | None`, `key() -> bytes`
    (solleva `VaultLocked`).
  - `vault`: istanza singleton del modulo. Tabella `VaultMeta(salt, verifier)` e tabella
    `Secret(name PK, blob)`.
  - `save_file(rel_path: str, data: bytes, *, encrypted: bool) -> str` e
    `read_file(rel_path: str) -> bytes`, sotto `data/files/`.
  - API: `POST /vault/setup`, `POST /vault/unlock`, `POST /vault/lock`, `GET /vault/status`.

- [ ] **Step 1:** Scrivere i test:
  - `test_roundtrip_encrypt_decrypt`;
  - `test_wrong_password_unlock_false`;
  - `test_get_secret_when_locked_raises`;
  - `test_tampered_blob_raises` (`InvalidTag`);
  - `test_encrypted_file_not_plaintext_on_disk`: il file salvato non contiene la stringa
    originale.
- [ ] **Step 2:** Eseguire `uv run pytest tests/core/test_vault.py tests/core/test_files.py -q`.
      Atteso: FAIL (moduli mancanti).
- [ ] **Step 3:** Implementare le interfacce. Il verifier è `encrypt(key, b"searchjob")`.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(core): cassaforte Argon2id+AES-GCM e file cifrati`.

### Task 3: Task in background

**Files:**
- Create: `backend/searchjob/core/tasks.py`, `backend/searchjob/api/routes/tasks.py`.
- Test: `backend/tests/core/test_tasks.py`.

**Interfaces:**
- Produces:
  - Tabella `Task(id, kind, payload JSON, status: "queued"|"running"|"done"|"error",
    progress: int, error: str|None, attempts: int, result JSON|None, created_at, updated_at)`.
  - `register(kind: str, fn: Callable[[dict], dict])`.
  - `submit(kind: str, payload: dict) -> Task`.
  - `run_pending(max_tasks: int | None = None)`: esecuzione sincrona, usata nei test.
  - `start_worker()`: thread daemon avviato nel lifespan di FastAPI.
  - Ritento automatico solo per `httpx.TransportError`: massimo 3 tentativi, backoff 2/4/8 s.
  - API: `GET /tasks/{id}`, `POST /tasks/{id}/retry`.

- [ ] **Step 1:** Scrivere i test:
  - `test_submit_and_run_done`;
  - `test_exception_sets_error_with_message`;
  - `test_transport_error_retried_then_error_after_3`;
  - `test_retry_endpoint_requeues`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(core): task in background con stato e riprova`.

### Task 4: Profili multipli con proprietario

**Files:**
- Create: `backend/searchjob/profiles/models.py`, `backend/searchjob/api/routes/profiles.py`.
- Modify: `backend/searchjob/models.py` (importa i modelli dei moduli).
- Test: `backend/tests/api/routes/test_profiles.py`.

**Interfaces:**
- Produces:
  - Tabella `Profile(id UUID, owner_id FK User, name str, sheet JSON = {},
    preferences JSON = {}, contacts JSON = {}, apply_mode: "manuale"|"approvazione"|"automatica" = "manuale",
    created_at)`.
  - `get_owned_profile(session, user, profile_id) -> Profile`: 404 se non è dell'utente, a meno
    che l'utente sia superuser.
  - API CRUD `/profiles`.

- [ ] **Step 1:** Scrivere i test:
  - `test_create_profile_only_name`: tutti gli altri campi sono vuoti e la creazione va a buon
    fine;
  - `test_user_cannot_read_other_users_profile` (404);
  - `test_superuser_can_read_any_profile`;
  - `test_list_returns_only_own`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare modello, route e migrazione `0002_profiles`.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(profiles): profili multipli con proprietario`.

---

## Milestone B — Livello AI (Task 5–9)

### Task 5: Interfaccia provider, adattatori e utilità JSON

**Files:**
- Create: `backend/searchjob/ai/providers/base.py`, `.../anthropic.py`, `.../openai_compat.py`,
  `backend/searchjob/ai/jsonutil.py`.
- Create: `backend/tests/fakes/fake_provider.py`.
- Test: `backend/tests/ai/test_providers.py`, `backend/tests/ai/test_jsonutil.py`.

**Interfaces:**
- Produces:
  - `@dataclass Usage(input_tokens: int, output_tokens: int)`.
  - `@dataclass Completion(text: str, usage: Usage, model: str)`.
  - `class ProviderError(Exception)` con `kind: "auth"|"rate_limit"|"unavailable"|"bad_request"`.
  - `class Provider(Protocol)`:
    - `name: str`;
    - `is_local: bool`;
    - `complete(messages: list[dict], *, model: str, system: str | None = None, json_schema: dict | None = None, max_tokens: int = 4096) -> Completion`;
    - `list_models() -> list[str]`.
  - `AnthropicProvider(api_key)`: `POST https://api.anthropic.com/v1/messages` via httpx.
  - `OpenAICompatProvider(base_url, api_key | None, is_local: bool)`: copre OpenAI, OpenRouter,
    DeepSeek, Mistral, Gemini (endpoint compatibile), Ollama e LM Studio.
  - `extract_json(text: str) -> dict`: porta `_extract_json` e `_strip_thinking_tags` da
    `Resume-Matcher/apps/backend/app/llm.py`. Solleva `ValueError` se il JSON manca o è troncato.
  - `FakeProvider(responses: list[str | ProviderError], is_local=False)`: registra le chiamate
    in `.calls`.

- [ ] **Step 1:** Scrivere i test:
  - `test_extract_json_from_fenced_block`;
  - `test_extract_json_strips_think_tags`;
  - `test_extract_json_truncated_raises`;
  - `test_anthropic_maps_429_to_rate_limit` e `test_openai_compat_parses_usage` (con
    `httpx.MockTransport`).
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(ai): provider Anthropic e OpenAI-compatibili, utilità JSON`.

### Task 6: Catalogo modelli e raccomandazione

**Files:**
- Create: `catalog/models.yaml`, `backend/searchjob/ai/catalog.py`,
  `backend/searchjob/ai/recommend.py`.
- Test: `backend/tests/ai/test_recommend.py`.

**Interfaces:**
- Produces:
  - `ModelInfo(id, provider, vision: bool, tool_use: bool, web_search: bool, context: int, quality: dict[str, int] (0–10 per categoria: "estrazione", "ragionamento", "scrittura", "codice"), price_in: float, price_out: float (€/Mtok), local: bool)`.
  - `load_catalog() -> list[ModelInfo]`.
  - `RoleRequirements(category: str, vision: bool = False, tool_use: bool = False, web_search: bool = False, min_context: int = 0)`.
  - `recommend(req: RoleRequirements, available: list[ModelInfo], level: Literal["economico","bilanciato","qualita"]) -> Recommendation(best: ModelInfo|None, value: ModelInfo|None, free: ModelInfo|None, reason: str)`.
  - Algoritmo: si filtrano i modelli per requisiti. Poi
    `score = quality[cat] * wq - log10(1 + price_out) * wp`, con `(wq, wp)` pari a
    economico (1, 3), bilanciato (2, 1), qualita (3, 0). `value` massimizza
    `quality / (1 + price_out)`; `free` è il migliore con `local` vero o prezzo 0.

- [ ] **Step 1:** Scrivere i test:
  - `test_vision_required_filters_out_text_only`;
  - `test_level_qualita_prefers_highest_quality`;
  - `test_level_economico_prefers_cheap`;
  - `test_no_available_models_returns_none_with_reason`;
  - `test_free_is_local_model`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Scrivere `catalog/models.yaml`, con i modelli Claude (Opus, Sonnet, Haiku),
      OpenAI, Gemini e almeno due modelli Ollama, poi implementare le funzioni.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(ai): catalogo modelli e raccomandazione per livello`.

### Task 7: Pseudonimizzazione e pulizia testi esterni

**Files:**
- Create: `backend/searchjob/privacy/recognizers.py`, `.../pseudonymize.py`, `.../sanitize.py`.
- Create: `backend/tests/fixtures/privacy/*.txt`, con almeno 10 documenti finti: CV, percorso
  lavoratore, lettera.
- Test: `backend/tests/privacy/test_pseudonymize.py`, `backend/tests/privacy/test_sanitize.py`.

**Interfaces:**
- Produces:
  - `PiiMap`: dict persistente `placeholder -> valore`, salvato cifrato tramite la cassaforte e
    legato al profilo.
  - `find_pii(text: str, known: dict[str, str]) -> list[Span(start, end, kind)]`, con `kind` tra
    `NOME`, `CF`, `TEL`, `EMAIL`, `INDIRIZZO`, `IBAN`, `DOC`, `NASCITA`.
  - Riconoscitori:
    - codice fiscale con checksum;
    - IBAN con mod-97;
    - telefoni italiani (+39, fissi e cellulari);
    - email;
    - numeri di documento (CIE `CA00000AA`, patente `U1XXXXXXX`, passaporto `YA0000000`);
    - data di nascita vicino a "nato/a il".
  - I valori `known` (nome, cognome, indirizzo, email e telefono dei contatti) si riconoscono senza
    distinguere maiuscole e accenti.
  - `pseudonymize(text: str, pii: PiiMap, known: dict[str, str]) -> str`: placeholder stabili
    `<NOME_1>`, `<CF_1>`…
  - `restore(text: str, pii: PiiMap) -> str`.
  - `sanitize_external(text: str) -> tuple[str, list[str]]`: porta
    `ai-job-search/tools/posting_guard.py` e `page_decode.py` (testo nascosto, caratteri
    invisibili, segnali di injection).

- [ ] **Step 1:** Scrivere i test:
  - `test_cf_with_valid_checksum_detected_invalid_ignored`;
  - `test_known_name_with_apostrophe_and_accent` ("D'Angelo", "Nicolò" in maiuscolo e in
    minuscolo);
  - `test_company_and_city_not_replaced` ("Logistica Nord S.r.l.", "Bergamo" restano);
  - `test_roundtrip_restore_identity`;
  - `test_recall_on_fixtures_at_least_98_percent`;
  - `test_sanitize_removes_zero_width_and_flags_injection`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Aggiornare lo spec §5: riconoscitori deterministici e valori noti al posto di
      Presidio.
- [ ] **Step 6:** Commit: `feat(privacy): pseudonimizzazione IT deterministica e pulizia testi esterni`.

### Task 8: Ruoli e runner

**Files:**
- Create: `backend/searchjob/ai/roles.py`, `backend/searchjob/ai/runner.py`,
  `backend/searchjob/ai/models.py`.
- Create: `roles/_template/{role.yaml,system.md}`, che documenta il formato.
- Test: `backend/tests/ai/test_runner.py`.

**Interfaces:**
- Consumes:
  - `Provider`, `extract_json` (Task 5);
  - `recommend` (Task 6);
  - `pseudonymize`, `restore` (Task 7);
  - `vault` (Task 2).
- Produces:
  - Tabelle:
    - `ProviderConnection(id, kind: "api"|"locale"|"abbonamento", provider: str, label, base_url|None, secret_name|None, monthly_budget_eur|None)`;
    - `RoleSetting(role, mode: "auto"|"fisso", connection_id|None, model|None)`;
    - `AiSettings(level)`;
    - `AiCall(role, model, input_tokens, output_tokens, cost_eur, ok, created_at)`.
  - `RoleSpec(name, requirements: RoleRequirements, output_schema: dict, system_prompt: str, skills: dict[str,str])`.
  - `load_role(name) -> RoleSpec`, che legge da `roles/<name>/`.
  - `run_role(role: str, payload: dict, *, profile_id: UUID, session) -> dict`. Ordine delle
    operazioni:
    1. Costruisce la catena di modelli: fisso, oppure consigliato più alternative.
    2. Per ogni modello: se il provider non è locale, `pseudonymize` dei campi testuali del
       payload.
    3. Chiama il modello con `json_schema`.
    4. `extract_json`, poi validazione con `jsonschema`. Se fallisce, un solo nuovo tentativo con
       l'errore in coda ai messaggi.
    5. `restore`.
    6. Registra `AiCall`.
    7. Se c'è un `ProviderError` o il budget è esaurito, passa al modello successivo.
  - `AllModelsFailed(Exception)`, con l'elenco dei motivi.

- [ ] **Step 1:** Scrivere i test, con `FakeProvider`:
  - `test_cloud_provider_never_receives_known_pii`: nessun valore di `known` appare in
    `FakeProvider.calls`;
  - `test_local_provider_receives_raw_text`;
  - `test_invalid_json_retried_once_then_next_model`;
  - `test_rate_limit_falls_back_to_next_model`;
  - `test_budget_exceeded_skips_connection`;
  - `test_all_failed_raises_with_reasons`;
  - `test_aicall_recorded_with_cost`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce (`jsonschema` per la validazione).
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(ai): ruoli da file e runner con pseudonimizzazione e fallback`.

### Task 9: Impostazioni AI (API + interfaccia)

**Files:**
- Create: `backend/searchjob/api/routes/ai_settings.py`,
  `frontend/src/routes/_layout/impostazioni.tsx`,
  `frontend/src/components/Settings/{ProvidersSection,RolesSection,QualityLevel}.tsx`.
- Test: `backend/tests/api/routes/test_ai_settings.py`, `frontend/tests/settings.spec.ts`.

**Interfaces:**
- Consumes:
  - `ProviderConnection`, `RoleSetting`, `AiSettings`, `load_role` (Task 8);
  - `recommend` (Task 6);
  - `vault.put_secret` (Task 2).
- Produces:
  - `POST /ai/connections`: la chiave finisce nella cassaforte e non viene mai restituita.
  - `POST /ai/connections/{id}/verify`: chiama `list_models()` e risponde `{ok, models, error}`.
  - `GET /ai/roles`: per ogni ruolo, la scelta corrente e le 3 raccomandazioni con il motivo.
  - `PUT /ai/roles/{role}`, `PUT /ai/level`.
  - Interfaccia: i tre livelli Economico/Bilanciato/Massima qualità; in "Avanzate" il modello per
    ruolo, con il badge ★ e la motivazione.

- [ ] **Step 1:** Scrivere i test:
  - `test_api_key_not_returned_in_list`;
  - `test_verify_reports_error_message`;
  - `test_roles_endpoint_with_no_connections_returns_reason` (nessun crash);
  - E2E `settings.spec.ts`: aggiunge una connessione e mostra "Verificato" (backend con provider
    finto via `SEARCHJOB_FAKE_AI=1`).
- [ ] **Step 2:** Eseguire `uv run pytest tests/api/routes/test_ai_settings.py -q`. Atteso: FAIL.
- [ ] **Step 3:** Implementare le route, rigenerare il client con `bun run generate-client` e
      scrivere i componenti.
- [ ] **Step 4:** Eseguire `uv run pytest -q && cd ../frontend && bun run build && bunx playwright test settings.spec.ts`.
      Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(settings): provider AI, livello di qualità e ruoli`.

---

## Milestone C — Profilo e documenti (Task 10–17)

### Task 10: Scheda personale (JSON Resume esteso) e unione proposte

**Files:**
- Create: `backend/searchjob/profiles/sheet.py`, `backend/searchjob/profiles/dates.py`.
- Test: `backend/tests/profiles/test_sheet.py`, `backend/tests/profiles/test_dates.py`.

**Interfaces:**
- Produces:
  - Modelli Pydantic `Sheet`: `basics`, `work[]`, `education[]`, `skills[]`, `languages[]`,
    `certificates[]` dello schema JSON Resume, più `patenti[]` (`categorie`, `cqc: bool`,
    `scadenza`), `attestati[]` (`nome`, `ente`, `data`, `scadenza`), `categorieProtette: bool|None`
    e `disponibilita: str|None`. Tutti i campi sono facoltativi. Ogni voce ha
    `source: {document_id|None, manual: bool}`.
  - `parse_it_date(s: str) -> PartialDate | None`. Accetta "03/2022", "mar 2022", "marzo 2022",
    "2022", "ad oggi", "in corso" e "presente" (questi ultimi tre danno `ongoing=True`). I mesi
    italiani vengono da `third_party/rendercv/.../italian.yaml`.
  - `Patch(op: "add"|"update", path: str, value: dict, source)`.
  - `apply_patch(sheet: Sheet, patch: Patch) -> Sheet`.
  - `conflicts(sheet: Sheet, patch: Patch) -> list[Conflict(path, current, proposed)]`: per
    esempio, la stessa azienda con date diverse.

- [ ] **Step 1:** Scrivere i test:
  - `test_empty_sheet_valid`;
  - `test_parse_it_date_variants` (tutti i formati sopra, compreso "Marzo 2022" con la
    maiuscola);
  - `test_apply_add_work_keeps_source`;
  - `test_conflict_same_company_different_end_date`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(profiles): scheda JSON Resume estesa, date italiane, patch e conflitti`.

### Task 11: Caricamento ed estrazione testo

**Files:**
- Create: `backend/searchjob/documents/models.py`, `.../extract.py`, `.../ocr.py`, `.../ingest.py`,
  `backend/searchjob/api/routes/documents.py`.
- Create: le fixture `backend/tests/fixtures/docs/{cv.pdf,cv.docx,scansione.png}`, finte.
- Test: `backend/tests/documents/test_ingest.py`.

**Interfaces:**
- Consumes: `save_file` (Task 2), `submit` (Task 3), `get_owned_profile` (Task 4).
- Produces:
  - Tabella `Document(id, profile_id, sha256, original_name, archive_name|None, category: "identita"|"lavoro"|"formazione"|"cv_generati"|"altro"|None, doc_type|None, side: "fronte"|"retro"|"unico"|None, group_id|None, expiry|None, encrypted: bool, status: "caricato"|"testo_estratto"|"da_verificare"|"analizzato"|"errore", status_message|None, text|None, extracted JSON|None, created_at)`.
  - `ingest_upload(session, profile, filename, data) -> Document`. Calcola l'hash. Se lo stesso
    hash esiste già nel profilo, restituisce il documento esistente. Altrimenti salva cifrato e
    accoda il Task `document.extract`.
  - `extract_text(data: bytes, filename: str) -> str`:
    - PDF con pypdf; se il PDF non ha testo, OCR delle pagine;
    - DOCX via zipfile e XML, portato da `AIHawk/src/aihawk/profile.py`;
    - immagini con OCR.
  - `ocr_image(data: bytes) -> str`. Solleva `OcrUnavailable` se Tesseract manca. In quel caso il
    documento va in stato `da_verificare` con il messaggio "Testo non leggibile automaticamente:
    installa Tesseract o inserisci i dati a mano".
  - API: `POST /profiles/{id}/documents` (multipart, più file), `GET /profiles/{id}/documents`.

- [ ] **Step 1:** Scrivere i test:
  - `test_same_file_twice_returns_same_document`;
  - `test_pdf_text_extracted`;
  - `test_docx_text_extracted`;
  - `test_image_without_tesseract_marks_da_verificare` (monkeypatch di `shutil.which` → None);
  - `test_file_stored_encrypted`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(documents): upload, deduplica, estrazione testo e OCR opzionale`.

### Task 12: Analista documenti → proposte

**Files:**
- Create: `roles/analista_documenti/{role.yaml,system.md}`. Prompt adattato da
  `Resume-Matcher/.../prompts/templates.py` (`PARSE_RESUME_PROMPT`) e dalla regola "mai inventare
  un contatto" di `AIHawk/src/aihawk/profile.py`.
- Create: `backend/searchjob/profiles/proposals.py` e la route `/profiles/{id}/proposals`.
- Test: `backend/tests/profiles/test_proposals.py`.

**Interfaces:**
- Consumes: `run_role` (Task 8), `Document` (Task 11), `Patch`, `apply_patch`, `conflicts`
  (Task 10).
- Produces:
  - Lo schema di output del ruolo è `{doc_type, category, expiry|None, patches: [Patch]}`.
  - Tabella `Proposal(id, profile_id, document_id, patch JSON, conflict JSON|None, status: "in_attesa"|"accettata"|"rifiutata")`.
  - Task `document.analyze`: dopo l'estrazione. **Salta i documenti con categoria `identita`**:
    per loro la categoria si decide prima con regole locali (parole chiave "CARTA D'IDENTITÀ",
    "PATENTE DI GUIDA", "PASSAPORTO", "PERMESSO DI SOGGIORNO", "TESSERA SANITARIA" e presenza di
    una zona MRZ).
  - `restore_dates_from_text(text, sheet_patch)`: portata da `Resume-Matcher` con i mesi italiani.
  - `POST /proposals/{id}/accept`: applica la patch; `POST /proposals/{id}/reject`.

- [ ] **Step 1:** Scrivere i test:
  - `test_identity_document_never_sent_to_runner` (`FakeProvider.calls` vuoto);
  - `test_cv_analysis_creates_pending_proposals`;
  - `test_accept_applies_patch_reject_does_not`;
  - `test_conflicting_patch_stored_with_conflict`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(profiles): analisi documenti in proposte accettabili`.

### Task 13: Archivio, nomi automatici e documenti d'identità

**Files:**
- Create: `backend/searchjob/documents/naming.py`, `.../identity.py`, `.../mrz/` (porting di
  `third_party/mrzmini/mrzmini`).
- Modify: `backend/searchjob/api/routes/documents.py` (archivio, fronte/retro, PDF unico).
- Test: `backend/tests/documents/test_naming.py`, `backend/tests/documents/test_identity.py`.

**Interfaces:**
- Consumes: `Document` (Task 11), `read_file` e `save_file` (Task 2).
- Produces:
  - `archive_name(category: str, doc_type: str, surname: str | None, detail: str | None, expiry: date | None, ext: str) -> str`.
    Formato: `<Categoria>_<Tipo>_<Cognome>[_<dettaglio>][_scad<AAAA-MM>].<ext>`. Lettere senza
    accenti, apostrofi tolti ("D'Angelo" → "DAngelo"), spazi → "-", cognome assente → omesso.
  - `archive_warnings(doc_group) -> list[str]`, tra "Manca retro", "Scade presto" (≤ 60 giorni) e
    "Scaduto".
  - `read_mrz(image: bytes) -> MrzData | None`, tutto in locale.
  - `merge_front_back_pdf(front: bytes, back: bytes) -> bytes`, con pypdf e Pillow.
  - API: `GET /profiles/{id}/archive` (raggruppato per categoria, con avvisi e ricerca `q`),
    `GET /documents/{id}/download`, `POST /documents/{id}/pair` (associa fronte e retro).

- [ ] **Step 1:** Scrivere i test:
  - `test_archive_name_example`: `("identita","Patente-B-C-CQC","Bianchi","fronte-retro",date(2026,12,1),"pdf")` →
    `"Identita_Patente-B-C-CQC_Bianchi_fronte-retro_scad2026-12.pdf"`;
  - `test_archive_name_apostrophe_accent` ("D'Angelo" → "DAngelo", "Nicolò" → "Nicolo");
  - `test_archive_name_no_surname`;
  - `test_warning_missing_back`;
  - `test_warning_expiring_within_60_days`;
  - `test_merge_front_back_two_pages`;
  - `test_mrz_parses_fixture_td1`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(documents): archivio con nomi automatici, fronte/retro, MRZ locale`.

### Task 14: Controlli (Revisore)

**Files:**
- Create: `backend/searchjob/checks/models.py`, `.../rules.py`, `roles/revisore/{role.yaml,system.md}`
  (adattato da `ai-job-search/claude-prompts/agents/application-reviewer.md`), la route
  `/profiles/{id}/findings`.
- Test: `backend/tests/checks/test_rules.py`.

**Interfaces:**
- Consumes: `Sheet`, `parse_it_date` (Task 10), `Document` (Task 11), `run_role` (Task 8).
- Produces:
  - Tabella `Finding(id, profile_id, kind: "incongruenza"|"buco"|"mancante_nel_cv"|"scadenza"|"forma", message, action JSON|None, status: "aperta"|"risolta"|"ignorata", fingerprint)`.
    Il campo `fingerprint` evita duplicati tra un'esecuzione e l'altra.
  - Controlli deterministici:
    - `date_mismatches(sheet, docs_extracted) -> list[Finding]`;
    - `career_gaps(sheet, min_months=3) -> list[Finding]`;
    - `expiries(sheet, today, warn_days=60) -> list[Finding]`.
  - Il ruolo `revisore` gestisce solo "mancante_nel_cv" e "forma".
  - `run_checks(profile) -> list[Finding]`, eseguito come Task dopo ogni proposta accettata.

- [ ] **Step 1:** Scrivere i test:
  - `test_gap_over_3_months_detected_exactly_3_not`;
  - `test_mismatch_cv_vs_percorso_end_date`;
  - `test_expiry_in_59_days_flagged_61_not`;
  - `test_empty_sheet_no_findings_no_error`;
  - `test_rerun_does_not_duplicate`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(checks): controlli deterministici e Revisore AI`.

### Task 15: Preferenze, contatti, banca risposte e distanze

**Files:**
- Create: `backend/searchjob/profiles/preferences.py`, `.../contacts.py`, `.../answers.py`,
  `backend/searchjob/jobs/geo.py`.
- Create: `data-static/comuni.json`, generato da `scripts/build_comuni.py` che unisce
  `third_party/comuni-italiani/comuni.json` e `italy_geo.json` per codice ISTAT, con ripiego sul
  nome.
- Test: `backend/tests/profiles/test_preferences.py`, `backend/tests/jobs/test_geo.py`.

**Interfaces:**
- Produces:
  - `Preferences`, modello Pydantic con tutti i campi facoltativi, come nello spec §6.5:
    `roles_wanted`, `roles_excluded`, `education` (sola lettura dalla scheda), `salary_min`,
    `salary_max`, `salary_unit: "netto_mese"|"ral"`, `include_no_salary: bool = True`, `zone`,
    `radius_km: int|None` (None = ovunque), `work_modes`, `travel_ok`, `contracts`, `schedules`,
    `sectors_wanted`, `sectors_excluded`, `companies_excluded`, `company_size`,
    `published_within_days`, `protected_categories`, `exclude_missing_requirements: bool = False`.
  - `Contacts(email: EmailStr|None, phone: str|None)`. Il telefono si normalizza in E.164 se è
    riconoscibile, altrimenti resta com'è (nessun errore).
  - `effective_contacts(profile) -> Contacts`: prima i contatti per le candidature, poi quelli
    della scheda, altrimenti None.
  - `AnswerBank`: tabella `Answer(id, profile_id, question_norm, answer, origin: "scheda"|"utente", pending: bool)`.
    - `find_answer(profile_id, question) -> Answer | None` (normalizza: minuscolo, senza
      accenti, senza punteggiatura);
    - `add_pending_question(...)`;
    - `seed_from_sheet(profile)`.
  - `distance_km(comune_a: str, comune_b: str) -> float | None` (Haversine). Restituisce None se
    un comune è sconosciuto.
  - API: `GET/PUT /profiles/{id}/preferences`, `GET/PUT /profiles/{id}/contacts`,
    `GET/POST /profiles/{id}/answers`.

- [ ] **Step 1:** Scrivere i test:
  - `test_empty_preferences_valid_and_roundtrip`;
  - `test_phone_normalized_or_kept`;
  - `test_effective_contacts_fallback_to_sheet_then_none`;
  - `test_find_answer_normalizes_question`;
  - `test_distance_bergamo_dalmine_about_9km` (tra 6 e 12);
  - `test_distance_unknown_returns_none`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Eseguire `scripts/build_comuni.py` e implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(profiles): preferenze facoltative, contatti, banca risposte, distanze offline`.

### Task 16: Interfaccia Profilo e Preferenze

**Files:**
- Create: `frontend/src/routes/_layout/index.tsx` (Profilo), `.../preferenze.tsx`,
  `frontend/src/components/Profile/{DropZone,ProfileSheet,Findings,Archive,Contacts,AnswerBank,Proposals}.tsx`,
  `frontend/src/components/Common/ProfileSwitcher.tsx`.
- Test: `frontend/tests/profile.spec.ts`.

**Interfaces:**
- Consumes: le API dei Task 4 e 11–15 tramite il client generato.
- Produces: le pagine come nell'anteprima (sezioni Profilo e Preferenze).
  - Il selettore del profilo sta nella barra in alto e salva il profilo attivo in `localStorage`.
  - Riuso: `ScoreRing`/`StatusBadge` da `third_party/job-ops`; i form della scheda da
    `third_party/Resume-Matcher/apps/frontend/components/builder/forms/*`, adattati togliendo
    Next.js.

- [ ] **Step 1:** Scrivere i test E2E:
  - `profile.spec.ts::nuovo profilo vuoto mostra pagina senza errori e avviso contatti mancanti`;
  - `::carica cv e accetta proposta`;
  - `::preferenze azzera tutto e salva`.
- [ ] **Step 2:** Eseguire `bunx playwright test profile.spec.ts`. Atteso: FAIL.
- [ ] **Step 3:** Implementare le pagine (rigenerare prima il client).
- [ ] **Step 4:** Eseguire `bun run build && bunx playwright test profile.spec.ts`. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(ui): pagine Profilo e Preferenze`.

### Task 17: Wizard di primo avvio

**Files:**
- Create: `frontend/src/routes/benvenuto.tsx`, `frontend/src/components/Onboarding/*`, adattati
  da `third_party/job-ops/orchestrator/src/client/pages/onboarding/`.
- Test: `frontend/tests/onboarding.spec.ts`.

**Interfaces:**
- Consumes: `/vault/setup`, `/ai/connections`, `/profiles`, `/profiles/{id}/documents`.
- Produces: i passi master password → provider → profilo → CV. Il passo provider e il passo CV
  hanno il pulsante "Salta". Il wizard compare se `GET /vault/status` restituisce
  `initialized=false`. Se la cassaforte è inizializzata ma bloccata, si mostra invece la schermata
  "Sblocca" con la master password.

- [ ] **Step 1:** Scrivere i test E2E:
  - `onboarding.spec.ts::completa wizard saltando provider e cv arriva al profilo`;
  - `::cassaforte bloccata mostra sblocca`.
- [ ] **Step 2:** Eseguire il test. Atteso: FAIL.
- [ ] **Step 3:** Implementare il wizard.
- [ ] **Step 4:** Rieseguire il test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(ui): wizard di primo avvio`.

---

## Milestone D — CV, valutazione e candidatura veloce (Task 18–24)

### Task 18: Generazione CV (HTML → PDF, DOCX)

**Files:**
- Create: `backend/searchjob/cv/templates/{moderno.html.j2,europass.html.j2,lettera.html.j2}`.
  Base: `third_party/career-ops/templates/cv-template.modern.html` e `cover-letter-template.html`
  con i font di `third_party/career-ops/fonts/`. L'Europass ha un layout a due colonne: etichette
  a sinistra, contenuti a destra.
- Create: `backend/searchjob/cv/render.py`, `.../docx.py`, la route `/profiles/{id}/cv`.
- Test: `backend/tests/cv/test_render.py`.

**Interfaces:**
- Consumes: `Sheet` (Task 10), `effective_contacts` (Task 15), `save_file` (Task 2).
- Produces:
  - `render_html(sheet: Sheet, contacts: Contacts, style: Literal["moderno","europass"], lang: Literal["it","en"] = "it") -> str`.
  - `html_to_pdf(html: str) -> bytes`: Playwright Chromium, A4, `print_background=True`.
  - `render_docx(sheet, contacts, style) -> bytes`: python-docx, con le stesse sezioni dell'HTML.
  - `pdf_has_text(pdf: bytes) -> bool`: portato da `ai-job-search/tools/verify_pdf.py`.
  - Tabella `GeneratedCV(id, profile_id, style, version, job_id|None, pdf_document_id, docx_document_id)`.
    I file vanno anche nell'archivio, categoria `cv_generati`, con nome automatico.
  - Le sezioni vuote non vengono mostrate.

- [ ] **Step 1:** Scrivere i test:
  - `test_empty_sheet_renders_without_error`;
  - `test_missing_contacts_omits_header_lines`;
  - `test_pdf_has_extractable_text` (usa Chromium locale tramite Playwright);
  - `test_docx_contains_work_titles`;
  - `test_version_increments`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Eseguire `uv run playwright install chromium && uv run pytest tests/cv -q`.
      Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(cv): CV moderno ed Europass in PDF e DOCX`.

### Task 19: Redattore CV e verifica di fedeltà

**Files:**
- Create: `roles/redattore_cv/{role.yaml,system.md}`, con le regole
  `CRITICAL_TRUTHFULNESS_RULES_TEMPLATE` e `IMPROVE_RESUME_PROMPT_*` di
  `third_party/Resume-Matcher/.../prompts/templates.py` e le regole di `career-ops/modes/pdf.md`,
  tutto in italiano.
- Create: `backend/searchjob/cv/fidelity.py`, `backend/searchjob/cv/tailor.py`.
- Test: `backend/tests/cv/test_fidelity.py`, `backend/tests/cv/test_tailor.py`.

**Interfaces:**
- Consumes: `run_role` (Task 8), `Sheet` (Task 10), `render_*` (Task 18).
- Produces:
  - `check_fidelity(master: Sheet, candidate: Sheet | str) -> list[Violation(kind, detail)]`:
    porta `validate_master_alignment` di `Resume-Matcher/.../services/refiner.py` e i campi
    protetti di `resume_preservation.py`. Aziende, ruoli, date, titoli di studio, certificazioni,
    patenti e competenze del candidato devono esistere nel master. Per il testo libero: ogni
    azienda, certificazione o numero di anni citato deve esistere nel master.
  - `tailor_sheet(master: Sheet, job_description: str) -> Sheet`. Riordina ed evidenzia tramite il
    ruolo, poi ripristina i campi protetti e chiama `check_fidelity`. Se trova violazioni solleva
    `FidelityError(violations)`.

- [ ] **Step 1:** Scrivere i test:
  - `test_invented_company_flagged`;
  - `test_changed_dates_restored`;
  - `test_invented_certificate_in_text_flagged`;
  - `test_reordered_skills_ok`;
  - `test_tailor_raises_on_violation` (`FakeProvider` restituisce un'azienda inventata).
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(cv): CV su misura con verifica di fedeltà`.

### Task 20: Annuncio incollato e punteggio

**Files:**
- Create: `backend/searchjob/jobs/models.py`, `.../manual.py`, `.../ats.py`, `.../rules.py`,
  `.../score.py`.
- Create: `roles/valutatore/{role.yaml,system.md}`. Base: `career-ops/modes/it/_shared.md` e
  `annuncio.md`, la rubrica di `job-ops/shared/src/prompt-template-definitions.ts`, gli
  sbarramenti di `ai-job-search/.../04-job-evaluation.md`.
- Create: la route `/profiles/{id}/jobs`.
- Test: `backend/tests/jobs/test_manual.py`, `test_ats.py`, `test_rules.py`, `test_score.py`.

**Interfaces:**
- Consumes:
  - `run_role` (Task 8);
  - `sanitize_external` (Task 7);
  - `Preferences`, `distance_km` (Task 15);
  - `Sheet` (Task 10);
  - `submit` (Task 3).
- Produces:
  - `JobPosting`, modello normalizzato ispirato a `JobSpy/jobspy/model.py`: `title`, `company`,
    `location`, `comune`, `contract`, `schedule`, `salary_min`, `salary_max`, `salary_unit`,
    `description`, `requirements[]`, `url`, `apply_channel: "email"|"form"|"portale"|None`,
    `apply_email`, `posted_at`, `expires_at`.
  - `parse_salary_it(s: str) -> tuple[float|None, float|None, str|None]`: gestisce "1.400 €",
    "35.000,00" e "1.300-1.500 € netti".
  - `import_manual(profile, url: str | None, text: str | None) -> Job`: scarica la pagina con
    httpx e il controllo robots (`ai-job-search/tools/robots_check.py`), applica
    `sanitize_external` ed estrae i campi tramite il ruolo `valutatore`, sezione estrazione,
    adattata da `job-ops/.../manualJob.ts`.
  - `ats_score(sheet: Sheet, job: JobPosting) -> AtsResult(score: int, matched: list[str], missing: list[str])`:
    porta `Resume-Matcher/.../services/ats.py` e `text_match.py`, con espressioni regolari
    italiane.
  - `hard_exclusions(job, prefs, sheet) -> list[str]` e
    `soft_adjustment(job, prefs, origin_comune) -> int` (tra −20 e +10). Un dato mancante
    nell'annuncio vale 0.
  - `score_job(profile, job) -> JobMatch(score 0–100, pros[], gaps[], scam_flags[], excluded_reasons[])`.
    Formula: `round(0.7 * ai_fit + 0.3 * ats.score) + soft_adjustment`, limitata tra 0 e 100.
  - Tabelle `Job` e `JobMatch`.

- [ ] **Step 1:** Scrivere i test:
  - `test_parse_salary_it_variants`;
  - `test_ats_score_matches_italian_keywords`;
  - `test_hard_exclusion_role_excluded`;
  - `test_missing_salary_is_neutral`;
  - `test_empty_preferences_no_exclusions_no_adjustment`;
  - `test_score_bounded_0_100`;
  - `test_injection_in_posting_flagged_and_stripped`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(jobs): annuncio incollato, punteggio AI+ATS, regole preferenze`.

### Task 21: Lettera di presentazione e risposte

**Files:**
- Create: `roles/copywriter/{role.yaml,system.md}`. Base: `COVER_LETTER_PROMPT` di
  Resume-Matcher, `career-ops/modes/cover.md` e `_writing.md`,
  `ai-job-search/.../03-*.md` e `06-*.md`.
- Create: `backend/searchjob/applications/letter.py`.
- Test: `backend/tests/applications/test_letter.py`.

**Interfaces:**
- Consumes: `run_role` (Task 8), `check_fidelity` (Task 19), `find_answer` (Task 15),
  `render_html` (Task 18, template `lettera`).
- Produces:
  - `write_letter(profile, job) -> str`: verificata con `check_fidelity`. In caso di violazioni
    solleva `FidelityError`.
  - `answer_questions(profile, questions: list[str]) -> tuple[dict[str,str], list[str]]`:
    restituisce le risposte trovate nella banca e le domande mancanti, che diventano domande in
    attesa. **Non genera mai una risposta che non sia nella banca.**

- [ ] **Step 1:** Scrivere i test:
  - `test_letter_with_invented_fact_raises`;
  - `test_answers_only_from_bank_missing_become_pending`;
  - `test_letter_with_empty_contacts_no_placeholder_left`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(applications): lettera di presentazione e risposte dalla banca`.

### Task 22: Candidatura veloce via email

**Files:**
- Create: `backend/searchjob/applications/models.py`, `.../mailer.py`, `.../quick_apply.py`,
  `backend/searchjob/core/audit.py`, la route `/applications`.
- Test: `backend/tests/applications/test_quick_apply.py`.

**Interfaces:**
- Consumes:
  - `tailor_sheet(master, job.description)` (Task 19);
  - `render_html`, `html_to_pdf` (Task 18);
  - `write_letter` (Task 21);
  - `effective_contacts` (Task 15);
  - `JobMatch` (Task 20);
  - `vault` (Task 2);
  - `submit` (Task 3).
- Produces:
  - `MailAccount`: impostazioni SMTP. La password è nella cassaforte con nome
    `smtp:<address>`. API `PUT /settings/mail`, `POST /settings/mail/test`.
  - Tabelle:
    - `Application(id, profile_id, job_id UNIQUE per profilo, channel, status: "preparazione"|"inviata"|"serve_intervento"|"risposta"|"colloquio"|"offerta"|"rifiutata"|"ritirata", reason|None, sent_at|None, attachments JSON)`;
    - `ApplicationEvent`;
    - `Audit(who, what, to, attachments, at)`.
  - `quick_apply(profile, job_id) -> Application`. È idempotente: se esiste già una candidatura
    per lo stesso job, restituisce quella. Passaggi in ordine:
    1. `scam_flags` del `JobMatch`.
    2. Link raggiungibile (HEAD/GET).
    3. CV adattato in PDF.
    4. Lettera.
    5. Controllo dei requisiti di invio: canale email presente, account SMTP configurato,
       contatti presenti.
    6. Invio con `smtplib`.
    7. Audit.

    Ogni requisito mancante porta allo stato `serve_intervento` con il motivo in italiano:
    - "Annuncio senza email di candidatura";
    - "Configura l'account email in Impostazioni";
    - "Possibile truffa: conferma per procedere";
    - "Il CV adattato non ha superato la verifica di fedeltà";
    - "L'annuncio chiede un documento d'identità: conferma l'invio".

    **I documenti di categoria `identita` non vengono mai allegati in automatico.**
  - `POST /applications/{id}/confirm`: invio dopo l'intervento dell'utente; può allegare i
    documenti d'identità scelti.

- [ ] **Step 1:** Scrivere i test, con un server SMTP finto (`aiosmtpd` solo nei test oppure un
      mailer finto iniettato):
  - `test_double_quick_apply_single_application`;
  - `test_no_smtp_account_serve_intervento`;
  - `test_empty_profile_serve_intervento_no_exception`;
  - `test_identity_doc_requested_never_auto_attached`;
  - `test_fidelity_error_blocks_send`;
  - `test_successful_send_records_audit_and_attachments`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(applications): candidatura veloce via email con interventi sicuri`.

### Task 23: Interfaccia Annunci e Candidature

**Files:**
- Create: `frontend/src/routes/_layout/annunci.tsx`, `.../candidature.tsx`,
  `frontend/src/components/Jobs/{AddJobDialog,JobCard,ScoreRing}.tsx`,
  `frontend/src/components/Applications/{ApplicationsTable,InterventionBanner}.tsx`,
  `frontend/src/components/Settings/MailSection.tsx`.
- Test: `frontend/tests/jobs.spec.ts`.

**Interfaces:**
- Consumes: le API dei Task 20–22.
- Produces:
  - Annunci: "Aggiungi annuncio" (link o testo), schede con punteggio, motivi ✓, lacune △ e
    pulsante "⚡ Candidatura veloce". Il pulsante è disattivato sugli annunci con segnali di truffa
    e diventa "✓ Candidatura inviata" dopo l'invio.
  - Candidature: tabella con stato e banner "Serve intervento" con l'azione da fare.
  - La sezione Fonti, la ricerca automatica e la scoperta fonti sono della Fase 2. Al loro posto
    compare una nota "Disponibile nella Fase 2".

- [ ] **Step 1:** Scrivere i test E2E:
  - `jobs.spec.ts::incolla annuncio mostra punteggio`;
  - `::candidatura veloce senza email configurata mostra serve intervento`;
  - `::doppio click crea una sola candidatura`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le pagine.
- [ ] **Step 4:** Eseguire `bun run build && bunx playwright test jobs.spec.ts`. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(ui): Annunci e Candidature`.

### Task 24: Pacchetto, backup e verifica finale

**Files:**
- Create: `backend/searchjob/api/routes/backup.py`, `docs/avvio.md` (guida di avvio in italiano),
  `scripts/check.sh` (controllo locale: pytest, build del frontend, Playwright). Le GitHub Actions
  sono disattivate e non si usano.
- Modify: `compose.yml`, `README.md`.
- Test: `backend/tests/api/routes/test_backup.py`.

**Interfaces:**
- Produces:
  - `GET /backup`: zip cifrato con la chiave della cassaforte, contenente `searchjob.db` e
    `files/`.
  - `POST /backup/restore`.

- [ ] **Step 1:** Scrivere i test:
  - `test_backup_restore_roundtrip`;
  - `test_backup_requires_unlocked_vault`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare backup e ripristino, `scripts/check.sh` e la guida di avvio.
- [ ] **Step 4:** Eseguire la verifica completa: `docker compose up -d --build`, aprire
      `http://localhost:5173`, poi seguire il percorso wizard → profilo → carica CV finto →
      accetta proposte → genera CV → incolla annuncio → candidatura veloce verso un server SMTP di
      prova. Eseguire anche `uv run pytest -q` e `bunx playwright test`. Atteso: tutto verde e
      percorso completato.
- [ ] **Step 5:** Commit: `chore: backup cifrato, controllo locale e guida di avvio`. Aprire la PR verso `main`
      e unirla quando è verde.
