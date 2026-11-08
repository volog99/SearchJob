# SearchJob — Ricerca riuso e acceleratori per le Fasi 2–4

Data: 2026-11-08. Metodo: ricerca web (fonti primarie dove possibile), PyPI JSON API per versioni e
dipendenze, clone superficiale dei repository più promettenti in
`/tmp/claude-0/-home-user-SearchJob/d9fb6922-a14f-5ab8-846f-52965324ddba/scratchpad/oss2/` per
verificare file e licenze. L'API REST di GitHub non era raggiungibile da questa sessione, quindi
stelle e conteggi non sono verificati; l'attività è verificata con la data dell'ultimo commit
(`git clone --depth 1`).

Punto di partenza verificato nel repo SearchJob:
- `backend/pyproject.toml`: **FastAPI ≥ 0.141** (SSE nativo disponibile) e **Playwright ≥ 1.64.1**
  (snapshot "AI" con riferimenti disponibile).
- `backend/searchjob/ai/providers/` ha solo `complete()` (httpx, niente tool use né streaming).
  Fasi 3 e 4 richiedono di aggiungere **tool use + streaming** al livello provider: è il vero
  lavoro comune, da fare una volta.
- `third_party/career-ops/providers/*.mjs` copre già gli ATS pubblici (Greenhouse, Lever, Ashby,
  Workable, SmartRecruiters, Personio, Recruitee, Teamtailor, Workday, SuccessFactors, Factorial,
  Join, **InRecruiting**). Non serve cercare altri scanner ATS: si trovano solo duplicati.

---

## Fase 2 — Ricerca automatica

### 2.1 Avvisi email via IMAP (fonte primaria)

Nessuna libreria "standard" per gli avvisi: esistono progetti piccoli e recenti con parser
collaudati su email reali. Due sono ottimi e **solo stdlib**.

| Progetto | URL | Licenza | Ultimo commit | Cosa riusare |
|---|---|---|---|---|
| **job-radar-agent** (akhil-sajan-mathew) ★★★ | https://github.com/akhil-sajan-mathew/job-radar-agent | **nessuna dichiarata** (uso personale ok) | 2026-10-25 | `job_radar/sources/email_alerts.py` (258 righe, **solo stdlib**: `imaplib`, `email`, `html.parser`). Parser `_Items` che appiattisce l'HTML gestendo gli `<a>` annidati di LinkedIn; mappa `SENDERS` dominio→regex link; `_canonical()` per gli URL; `parse_message()` che **non solleva mai** e, se il layout è sconosciuto, ripiega su oggetto+primo link (niente annuncio perso); IMAP in sola lettura (`select(readonly=True)`, `BODY.PEEK[]`), ricerca `X-GM-RAW` per Gmail, idempotenza per `Message-ID`. Test: `tests/test_email.py` + fixture `tests/fixtures/{linkedin,indeed,glassdoor}.eml` |
| **JobRadar** (jpark875) ★★ | https://github.com/jpark875/JobRadar | nessuna dichiarata | 2026-10-18 | `jobradar/sources/email_alerts.py` (276 righe; usa BeautifulSoup → da riscrivere con `html.parser`): dizionario `BOARDS` con mittenti, regex dei link **e regex dell'ID annuncio** (LinkedIn `jobs/view/(\d+)`, Indeed `jk=`, Glassdoor `jobListingId`) → chiave di deduplica stabile; filtro `NON_TITLE` per le righe di contorno. Fixture `tests/fixtures/linkedin_alert.eml`, `indeed_alert.html`. Inoltre `jobradar/sources/aggregators.py` righe 78–222: **client Python già pronti per Adzuna e Jooble** (meglio che portare il TS di job-ops) |
| JJoopjip/job-search | https://github.com/JJoopjip/job-search | nessuna | 2026-11-07 | `alerts.py`: modello di sicurezza ben scritto (una sola etichetta, sola lettura, non salva i corpi). Solo come checklist; usa Gmail API |

**Libreria IMAP consigliata: `imap-tools`** (https://github.com/ikvk/imap_tools) — Apache-2.0,
**zero dipendenze**, v1.16.0 del 2026-10-14. API alta (`MailBox(...).login(u, p, 'Annunci')`,
`fetch(AND(...), mark_seen=False)`), cartelle/etichette, **IDLE** (`mailbox.idle.wait(timeout=60)`).
In alternativa basta `imaplib` come fa job-radar-agent; `imap-tools` fa risparmiare il codice di
decodifica MIME/charset e di IDLE, che servono anche alla Fase 3 (risposte delle aziende).

**Mittenti italiani da aggiungere** (nessun parser open source esistente): `infojobs.it`,
SIISL (`lavoro.gov.it`/INPS: verificare se manda avvisi), `jobrapido`, `subito.it`, agenzie
(Randstad, Adecco, Gi Group, Manpower). Strategia: regex link per mittente noto; per mittenti
sconosciuti, fallback generico (cluster di link + oggetto) e, solo se serve, estrazione AI con
modello economico. LinkedIn e Indeed italiani usano gli stessi pattern di URL dei parser sopra.

- Riuso: **P/A** di `email_alerts.py` di job-radar-agent + tabella `BOARDS`/regex ID di JobRadar.
- Peso: 0 (stdlib) o 1 dipendenza leggera (`imap-tools`).
- Tempo risparmiato stimato: **1,5–2 giorni**.
- Rischi: i layout email cambiano; le fixture dei repo vengono da caselle reali (anche se
  "anonimizzate") → **non copiarle**: generare `.eml` finti con lo stesso markup (regola "solo
  dati finti"). Repo senza licenza: ok per uso personale, annotarlo in `SOURCE.md`.

### 2.2 API e fonti italiane

| Fonte | Stato verificato | Indicazione |
|---|---|---|
| **Adzuna** | Endpoint `https://api.adzuna.com/v1/api/jobs/{country}/search/{page}` con `app_id`/`app_key`; `it` presente nei listini di terzi e in job-ops | adattatore `api_adzuna`: client Python da JobRadar `aggregators.py` (AdzunaSource) |
| **Jooble** | Chiave gratuita su richiesta (jooble.org/api/about), `POST https://jooble.org/api/{key}` con JSON `keywords, location, radius, page` | `api_jooble`: copiare `JoobleSource` di JobRadar (riga 184) |
| **InfoJobs** | API ufficiale (developer.infojobs.net) solo per la **Spagna** | Italia: solo avvisi email |
| **Indeed** | Publisher API chiusa; nessun RSS pubblico per chi cerca lavoro; i feed XML in ingresso sono stati dismessi nel 2025 | solo avvisi email (confermato) |
| **SIISL** | API REST solo per le Agenzie per il Lavoro (messaggio INPS 4271/2023), nessun open data. **Dal 1° dicembre 2026 la pubblicazione su SIISL diventa obbligatoria per le assunzioni con incentivi** (DM 134/2026): la fonte crescerà | avvisi email se disponibili, altrimenti link manuale; rivalutare nel 2027 |
| **CPI regionali** (Lavoro per Te Emilia-Romagna e Valle d'Aosta, portali provinciali di Bergamo/Brescia, Regione Lazio) | Pagine HTML, nessun dataset JSON ufficiale. Esiste un repo non ufficiale per il Lazio (ferrigabriele/job-offers-api) | adattatore `html_page` generico (vedi sotto) |
| **InRecruiting (Zucchetti)** | Già coperto da `career-ops/providers/inrecruiting.mjs` (`<tenant>.intervieweb.it`). Feed XML esistono ma solo su richiesta dell'azienda | portare il .mjs; scoprire i tenant con ricerca `site:intervieweb.it` |
| **Altamira, TeamSystem HR** | Nessuna API pubblica trovata | `html_page` + JSON-LD |

**Adattatore `html_page` generico con JSON-LD `JobPosting` (consigliato, 0 dipendenze).**
Le pagine annuncio di agenzie, aziende e molti CPI includono `<script type="application/ld+json">`
con `@type: JobPosting` (serve a Google for Jobs). Basta `html.parser` + `json.loads` (~60 righe):
gestire `@graph`, liste, `@type` come lista, `hiringOrganization`, `jobLocation`, `baseSalary`,
`validThrough` (scadenza), `employmentType`. Le pagine elenco si scoprono da `sitemap.xml`. Così
molte fonti si leggono **senza AI e senza token**; l'AI resta il ripiego per le pagine senza
JSON-LD. Alternativa con dipendenze: `extruct` (BSD, 9 dipendenze, ultimo rilascio 2024-11):
non vale la pena. Tempo risparmiato: **1–2 giorni** e molti token a regime.

### 2.3 Scoperta fonti (ricerca web)

| Opzione | Costo | Note |
|---|---|---|
| Ricerca integrata del provider (Anthropic `web_search`) | **$10 / 1.000 ricerche** + token dei risultati | già previsto dallo spec; zero codice di scraping |
| **Brave Search API** | dal feb. 2026 niente piano gratuito: **$5 di credito al mese** (~1.000 ricerche) | stabile, ufficiale |
| **Tavily** | **1.000 crediti/mese gratis**, senza carta | ufficiale, pensato per agenti |
| **`ddgs`** (deedy5) https://github.com/deedy5/ddgs | gratis, nessuna chiave | MIT, v9.16.1 (2026-10-23), metasearch (Bing, Brave, DDG, Google, Mojeek…). Si basa su scraping → fragile, ma ottimo come ripiego gratuito "senza chiave" |
| SearXNG self-hosted | gratis | AGPL, richiede Docker: troppo per un'app locale |

Consiglio: interfaccia `SearchBackend` con 3 implementazioni (provider integrato, Brave/Tavily con
chiave, `ddgs` come ripiego opzionale). Query `site:intervieweb.it <ruolo> <città>`,
`site:myworkdayjobs.com Italy`, `"lavora con noi" <settore> <provincia>` generate da ESCO.
Tempo risparmiato: ~0,5 giorni.

### 2.4 Deduplica

Per poche migliaia di annunci non servono LSH né `datasketch` (2.0.0, 34 dipendenze nelle extra).
- Il piano esistente (job-ops `job-matching.ts` + SimHash di `career-ops/fingerprint-core.mjs` +
  `ai-job-search/tools/job_key.py`) basta.
- Aggiunta utile: **ID nativi** estratti dai link (regex di JobRadar: LinkedIn, Indeed, Glassdoor)
  come primo livello di deduplica esatta, prima del fuzzy.
- Somiglianza: `difflib.SequenceMatcher` (stdlib); `rapidfuzz` (MIT, 3.14.6, 1 dipendenza, C++
  veloce) solo se i tempi lo richiedono. Teoria: MinHash è preferibile a SimHash per testi come
  insiemi di shingle (Shrivastava & Li), ma ai nostri volumi la differenza è irrilevante.

### 2.5 Anti-truffa

- Nessun dataset italiano. **EMSCAD** (17.880 annunci, 866 falsi, 2012–2014, Workable; copia
  Kaggle "Real or Fake Job Posting") è utile solo come **set di valutazione** delle regole in
  inglese, non come fonte di regole.
- Segnali italiani recenti (Polizia Postale e cronaca 2025–2026) da aggiungere alle regole dello
  spec 7.4: "task scam" (mi piace/recensioni/video pagati), inserimento in gruppi
  WhatsApp/Telegram, **depositi o "attivazione" a pagamento**, corsi/materiali a pagamento,
  money muling (ricevi e giri bonifici), offerta non richiesta senza colloquio né contratto.
- Fonti di regole già importate: `career-ops/modes/oferta-signals/*`, `AIHawk/judge.py`.
- Tempo risparmiato: modesto (~0,5 giorni di ricerca evitata).

### 2.6 Lacune → corsi

Nessun catalogo con API: i cataloghi GOL sono motori di ricerca regionali (Molise, Toscana,
Umbria, Sicilia, Basilicata…), Federica (≈200 MOOC, Federico II) ed EduOpen non espongono API, il
QDR di Europass non è pubblico. Soluzione rapida: **catalogo statico YAML** in `roles/` o
`backend/.../data_static/` con link di ricerca parametrici (portale GOL della regione dell'utente,
Federica, EduOpen, Syllabus, SIISL) indicizzato per gruppo di competenza ESCO. Nessun token, nessuna
dipendenza. Tempo: 0,5 giorni contro diversi giorni per inseguire API inesistenti.

---

## Fase 3 — Candidature avanzate

### 3.1 Compilazione form con LLM + Playwright

**Scoperta chiave: Playwright Python ≥ 1.59 (il progetto ha 1.64.1) ha
`locator.aria_snapshot(mode="ai")`**, cioè lo snapshot ottimizzato per LLM con riferimenti
`[ref=e2]`, iframe inclusi, più `page.get_by_ref("e2")` per agire e `.normalize()` che trasforma il
riferimento in un localizzatore stabile (`get_by_role("button", name="Invia")`). È lo stesso
meccanismo di Playwright MCP, ma **in Python, senza Node e senza nuove dipendenze**. I localizzatori
normalizzati si possono salvare per ATS: la seconda volta si compila senza LLM.

Confronto dei framework:

| Strumento | Licenza | Attività | Peso | Provider | Valutazione |
|---|---|---|---|---|---|
| **Playwright `aria_snapshot(mode="ai")` + ciclo proprio** | Apache-2.0 | 1.64.1 (2026-10-22) | **0 nuove dipendenze** | tutti (usa il nostro livello AI) | ★★★ consigliato |
| browser-use | MIT | v0.13.14 (2026-10-29) | **pesante**: ~40 dipendenze **con versione bloccata** (`==`), telemetria PostHog attiva di default (`ANONYMIZED_TELEMETRY`), non usa più Playwright ma CDP (`cdp-use`) | OpenAI, Anthropic, Ollama, Gemini… | ★ da non incorporare; al massimo leggere `browser_use/dom/serializer/` (6.188 righe) come riferimento |
| Skyvern | **AGPL-3.0** | molto attivo (2026-11-08) | 142 dipendenze, server + DB | molti | ✗ troppo pesante |
| Stagehand (Python v4.4.0) | MIT | attivo | dipende da `browserbase`, server incorporato, TypeScript-first | molti | ✗ |
| LaVague | Apache-2.0 | **fermo dal 2025-01** | — | — | ✗ abbandonato |
| AgentQL | SDK aperto, servizio a pagamento | attivo | API cloud | — | ✗ manda le pagine al cloud |

Componenti da riusare oltre ad AIHawk (già importato):

- **autoply** (khrees) — https://github.com/khrees/autoply — **MIT**, TypeScript, commit
  2026-11-01. File clonati e verificati:
  - `src/core/form-filler/field-classifier.ts` (435 righe): `FIELD_PATTERNS` per mappare in modo
    **deterministico** i campi del profilo prima di chiamare l'AI; `HUMAN_ONLY_PATTERNS` e
    `requiresHumanAnswer()` → mappano esattamente lo stato **"Serve intervento"**;
    `SENSITIVE_QUESTION_PATTERNS` (da tradurre e ampliare: categorie protette L. 68/99, stato
    civile, figli, sesso); `isIdentityField`/`matchesIdentityFieldValue` per verificare che i
    dati anagrafici scritti corrispondano al profilo.
  - `src/core/form-filler/field-input.ts` (354 righe): `fillSelect`/`fillRadio`/`fillCheckbox`/
    `fillFileInput`/`fillTextInput` robusti (combobox ARIA, react-select, input controllati).
  - `src/core/form-filler/prompt-handler.ts`: cache delle risposte per domanda → Banca risposte.
  - `src/scrapers/__fixtures__/greenhouse.html`, `lever.html`: pagine reali per test offline.
  - Azione: **P** in `backend/searchjob/applications/forms/`. Tempo risparmiato: **2–3 giorni**.
- **applymatic** (shwechau) — https://github.com/shwechau/applymatic — MIT, Python + Playwright +
  Anthropic, commit 2026-04-19. `ats_adapters/workday.py` (426 righe) e `debug_workday.py`:
  riferimento per il caso difficile Workday multi-step. Valore ★.

Architettura consigliata: ciclo "osserva (aria snapshot AI) → decidi (LLM, una azione per turno)
→ agisci (`get_by_ref`) → verifica", prima i campi deterministici di autoply, poi l'LLM solo per
le domande aperte; stop su CAPTCHA, login, `HUMAN_ONLY_PATTERNS`, documenti d'identità.
Tempo risparmiato complessivo rispetto a scrivere da zero o integrare browser-use: **3–4 giorni**.
Rischi: `get_by_ref` vale solo per l'ultimo snapshot (rifare lo snapshot dopo ogni azione);
Workday resta fragile (meglio "Serve intervento" che euristiche).

### 3.2 Lettura delle risposte delle aziende (IMAP)

- Già importato: router LLM di job-ops con soglie (`email-router.ts`, `gmail-sync.ts`).
- Da aggiungere: `imap-tools` (vedi 2.1) per IDLE e decodifica; prefiltro deterministico a parole
  chiave italiane prima dell'LLM (es. "colloquio", "non è stata selezionata", "altri candidati",
  "proseguire", "documenti", "disponibilità").
- Nessun dataset etichettato pubblico trovato (solo un modello DeBERTa su Hugging Face,
  `VivekMalipatel23/applicationTracker_DeBERTa_v3_base_finetuned`, in inglese): conviene creare un
  piccolo **set finto in italiano** (30–50 email) in `backend/tests/` come test di regressione del
  ruolo.

### 3.3 Follow-up, .ics, riepilogo

- **Follow-up**: usare il job runner già presente nella Fase 1, **non** APScheduler (3.11.3, MIT,
  sarebbe un secondo scheduler).
- **.ics**: scrivere a mano ~40 righe RFC 5545 (VEVENT, DTSTART con TZID Europe/Rome, UID,
  escaping, righe ≤ 75 ottetti), oppure `icalendar` 7.3.0 (BSD, 2026-08, 3 dipendenze:
  `python-dateutil`, `tzdata`). Consiglio: a mano + un test di parsing con `icalendar` solo come
  dipendenza di test.
- **Preparazione colloquio in italiano**: nessun dataset aperto di domande in italiano trovato;
  `career-ops/modes/it/interview/*` (già importato) resta la base migliore. Le domande tecniche si
  generano dalle competenze ESCO dell'annuncio.

---

## Fase 4 — Assistente

### 4.1 Chat in app con strumenti

- **Backend**: SSE nativo di FastAPI (`from fastapi.sse import EventSourceResponse,
  ServerSentEvent`, dalla 0.135; il progetto ha 0.141) → nessuna dipendenza (`sse-starlette` non
  serve più).
- **Protocollo**: emettere lo **UI Message Stream Protocol** dell'AI SDK (SSE + header
  `x-vercel-ai-ui-message-stream: v1`) così il frontend usa `useChat` di `@ai-sdk/react` senza
  scrivere lo stato della chat. Riferimento d'implementazione Python: l'adattatore Vercel AI di
  pydantic-ai (`UIAdapter.encode_stream`, MIT) da leggere e portare in ~100 righe.
- **Frontend**: **AI Elements** (https://github.com/vercel/ai-elements, Apache-2.0, commit
  2026-10-14) — registro shadcn: i componenti (Conversation, Message, PromptInput, Tool,
  Reasoning…) **si copiano nel codice** con la CLI shadcn, coerenti con lo stack attuale.
  Alternativa: **assistant-ui** (MIT, molto attivo) con `LocalRuntime`/`useDataStreamRuntime` e
  supporto nativo all'approvazione delle azioni (`requires-action`) — utile per "l'assistente
  propone azioni che l'utente conferma"; però è una libreria, non codice copiato.
- **Tool use**: va aggiunto a `ai/providers/` (Anthropic `tool_use`, OpenAI `tools`). Per i
  modelli locali deboli nel function calling, il protocollo **testuale** di mini-swe-agent (un solo
  blocco azione per risposta) funziona con la sola `complete()` esistente.
- Tempo risparmiato: **2–3 giorni** (UI chat e streaming pronti).

### 4.2 Modalità sviluppatore (agente che modifica l'app in un worktree)

| Opzione | Licenza | Versione/attività | Dipendenze | Provider | Esito |
|---|---|---|---|---|---|
| **Claude Agent SDK Python** https://github.com/anthropics/claude-agent-sdk-python | MIT (uso soggetto ai termini commerciali Anthropic) | 0.2.179 (2026-11-06) | **5** (`anyio`, `jsonschema`, `mcp`, `sniffio`); **CLI Claude Code incluso** nel pacchetto | Anthropic; **Ollama ≥ 0.14** tramite `ANTHROPIC_BASE_URL=http://localhost:11434` (API Messages compatibile) | ★★★ **primaria** |
| **mini-swe-agent** https://github.com/SWE-agent/mini-swe-agent | MIT | 2.4.6 (2026-07), commit 2026-09 | il pacchetto pip è pesante (litellm, datasets, textual) → **copiare 3 file** | qualsiasi, tramite il nostro `complete()` | ★★★ **ripiego multi-provider** |
| OpenHands Software Agent SDK | MIT | 1.60.2 (2026-11-06) | 22, Python ≥ 3.12, `LocalWorkspace` senza Docker | molti | ★ valido ma sovradimensionato |
| aider | Apache-2.0 | 0.86.2 (2026-02), ultimo commit 2026-05 | ~300 | molti | ✗ **richiede Python < 3.13: incompatibile con 3.14** |
| SWE-agent completo | MIT | attivo | Docker | molti | ✗ pesante |

Claude Agent SDK copre punto per punto lo spec 9:
- `ClaudeAgentOptions(cwd=<worktree>, permission_mode="acceptEdits", max_turns=..,
  max_budget_usd=.., setting_sources=[], disallowed_tools=[...], sandbox=SandboxSettings(...))`;
- **hook `PreToolUse`** e `can_use_tool` per negare `git push`, letture di `data/`, della
  cassaforte e dei documenti (regola 7);
- **strumenti in-process** (`@tool` + `create_sdk_mcp_server`) per dare all'agente "esegui la suite
  di test" e "mostra il diff" come strumenti controllati;
- streaming dei messaggi (`include_partial_messages=True`) verso la chat via SSE.

mini-swe-agent, file da copiare (clonati e verificati):
`src/minisweagent/agents/default.py` (190 righe, ciclo agente),
`src/minisweagent/environments/local.py` (92 righe),
`src/minisweagent/environments/extra/bubblewrap.py` (151 righe: **sandbox `bwrap`** con
`--ro-bind`, utile per impedire la lettura di `data/` anche con modelli locali),
`src/minisweagent/config/default.yaml` (prompt di sistema/istanza, da tradurre e adattare).

Tempo risparmiato: **3–5 giorni** rispetto a un agente di sviluppo scritto da zero.
Rischi: il binario CLI incluso nel pacchetto è grande (centinaia di MB); usare abbonamenti invece
della chiave API va verificato rispetto ai termini (lo spec lo prevede già come opzionale);
con modelli locali la qualità delle patch cala → test obbligatori e "Applica" manuale restano la
vera garanzia.

---

## Acceleratori trasversali (test e sviluppo)

| Strumento | Licenza | Stato | Uso |
|---|---|---|---|
| **respx** https://github.com/lundberg/respx | BSD-3 | commit 2026-04 | mock di `httpx` per gli adattatori API/ATS (dipendenza di test) |
| **pytest-recording** (+ vcrpy, httpx supportato via httpcore) | MIT | commit 2026-11 | registra **una volta** le risposte reali di Adzuna/Jooble/ATS, cassette ripulite in git, CI con `--record-mode=none`, rete bloccata |
| **mail-devel** https://pypi.org/project/mail-devel/ | — | 0.18.1 (2026-10-26) | server SMTP+IMAP **in memoria** (aiosmtpd + pymap) per prove E2E di avvisi, risposte e invio. Attenzione: pymap fermo al 2024-04 → verificare con Python 3.14; ripiego robusto: GreenMail (Java/Docker, Apache-2.0). Mailpit non ha IMAP |
| **aiosmtpd** | Apache-2.0 | 1.4.6 | SMTP finto in-process nei test d'invio |
| `FakeMailbox` in `backend/tests/fakes/` | — | da scrivere | test unitari degli IMAP senza rete; i parser si testano su `.eml` finti |
| **Playwright `route_from_har`** + `AIHawk/tests/sites/workday_local.py` + fixture HTML di autoply | Apache/MIT | — | E2E dei form offline e deterministici |
| **promptfoo** (via `bunx promptfoo`) | MIT (acquisita da OpenAI a marzo 2026, resta MIT) | commit 2026-11-07 | valutazione di regressione dei ruoli (Valutatore, router email, anti-truffa) su set finti, con provider Anthropic/OpenAI/Ollama; **fuori** dalla suite pytest (consuma token) |
| `inline-snapshot` / test "golden" | MIT | — | snapshot dei parser (email, JSON-LD) |

Scartati per peso: `inspect-ai` (116 dipendenze), `deepeval`, `litellm` (109), `datasketch`.

## Metodi e strumenti di sviluppo

1. **Contratto unico per gli adattatori** (`SourceAdapter.fetch(config, ctx) -> list[JobPosting]`,
   come `BaseSource` di JobRadar) + **test di contratto parametrizzati** su tutti gli adattatori:
   ogni nuova fonte costa solo il parser e le sue fixture.
2. **Registra una volta, riproduci sempre** (pytest-recording) per API e ATS; **fixture `.eml`
   sintetiche** per gli avvisi. Nessun token e nessuna rete nei test.
3. **Prima deterministico, poi AI**: JSON-LD, regex dei mittenti, `FIELD_PATTERNS` di autoply,
   prefiltro a parole chiave. L'LLM solo per i casi rimasti: meno token, test più facili.
4. **Lavoro parallelo con Claude Code in worktree separati**: gli adattatori (Adzuna, Jooble,
   InRecruiting, email per mittente, JSON-LD) sono indipendenti → un worktree/sottoagente per
   adattatore, ciascuno con la propria PR.
5. **Aggiornare la skill `searchjob-dev`** con la checklist "nuovo adattatore fonte" (contratto,
   fixture finte, cassetta, robots.txt, stato errore) e "nuovo mittente email".
6. **Un solo investimento nel livello AI**: tool use + streaming nei provider (Anthropic e
   OpenAI-compatibile) serve a Fase 3 (form) e Fase 4 (chat): pianificarlo all'inizio della Fase 3.

---

## Top 10 complessiva (ordinata per risparmio/rischio)

| # | Cosa | Fase | Peso | Tempo risparmiato |
|---|---|---|---|---|
| 1 | **Playwright `aria_snapshot(mode="ai")` + `get_by_ref` + `normalize()`** al posto di browser-use/Skyvern/Stagehand | 3 | 0 dip. | 3–4 g |
| 2 | **Claude Agent SDK Python** per la modalità sviluppatore (cwd = worktree, hook, sandbox, budget) | 4 | 5 dip. + CLI | 3–5 g |
| 3 | **job-radar-agent `email_alerts.py`** (stdlib, fallback, sola lettura) + regex ID di JobRadar per gli avvisi email | 2 | 0 dip. | 1,5–2 g |
| 4 | **autoply form-filler** (`field-classifier.ts`, `field-input.ts`, fixture Greenhouse/Lever) | 3 | 0 dip. (port) | 2–3 g |
| 5 | **Adattatore generico JSON-LD `JobPosting`** + sitemap per pagine aziendali, agenzie e CPI | 2 | 0 dip. | 1–2 g + token |
| 6 | **AI Elements + `useChat`** su **SSE nativo FastAPI** (UI Message Stream Protocol) | 4 | 0 lato backend | 2–3 g |
| 7 | **mini-swe-agent** (3 file + sandbox bubblewrap) come agente di sviluppo multi-provider/Ollama | 4 | 0 dip. (copia) | 1–2 g |
| 8 | **imap-tools** per avvisi, risposte e IDLE | 2–3 | 1 dip., zero transitive | 1 g |
| 9 | **pytest-recording + respx + mail-devel/aiosmtpd** per test realistici senza rete né token | tutte | solo test | 2–3 g sul totale |
| 10 | **JobRadar `aggregators.py`**: client Python Adzuna e Jooble pronti | 2 | 0 dip. | 0,5 g |

Fuori dalla top 10 ma utili: `ddgs`/Tavily/Brave per la scoperta fonti; promptfoo per le
valutazioni; catalogo corsi statico; nuove regole anti-truffa (task scam, depositi, gruppi
Telegram).

**Da evitare** (verificato): aider (incompatibile con Python 3.14), browser-use come dipendenza
(versioni bloccate e telemetria), Skyvern (AGPL e pesante), LaVague (abbandonato), `extruct`,
`datasketch`, APScheduler, `sse-starlette` (superato dall'SSE nativo di FastAPI).

**Stima complessiva**: −3…−5 giorni sulle Fasi 2–4 (che nello spec valgono ~2,5–3 settimane), a
parità di funzioni, con meno dipendenze di quelle previste.

---

## Fonti

Avvisi email / IMAP
- https://github.com/akhil-sajan-mathew/job-radar-agent
- https://github.com/jpark875/JobRadar
- https://github.com/JJoopjip/job-search
- https://github.com/ikvk/imap_tools — https://pypi.org/project/imap-tools/
- https://sources.debian.org/src/imap-tools/1.10.0%2Bdfsg-1/examples/idle.py
- https://wooduk.github.io/portfolio/lifilter

API e fonti italiane
- https://developer.adzuna.com/overview
- https://jooblehelpcenter.freshdesk.com/en/support/solutions/articles/60001448238-rest-api-documentation
- https://awesome.ecosyste.ms/projects/github.com%2Falvarobernalg%2Finfojobs (developer.infojobs.net, solo Spagna)
- https://docs.feedly.com/article/746-how-can-i-follow-job-feeds-in-feedly
- https://jobspipe.dev/blog/indeed-publisher-api.md
- https://hrdive.com/news/visibility-ends-for-certain-free-single-source-xml-feeds-on-indeed/816209/
- https://www.fiscoetasse.com/files/17405/messaggio-4271-del-29-11-2023.pdf (SIISL, API per ApL)
- https://edotto.com/articolo/assunzioni-e-siisl-ministero-del-lavoro-pubblicazione-obbligatoria-dal-1-dicembre-2026
- https://www.linkiesta.it/2025/01/piattaforma-siisl-per-trovare-lavoro/
- https://lavoroperte.regione.emilia-romagna.it/offerte-lavoro/
- https://lavoroperte.regione.vda.it/offerte-lavoro/
- https://github.com/ferrigabriele/job-offers-api
- https://inrecruiting.freshdesk.com/support/solutions/articles/14000159312--2025-07-release-note
- https://docs.kombo.dev/ats/connectors/inrecruiting
- https://datawookie.dev/blog/2025/02/scraping-linked-ld-json-data/
- https://unhead.unjs.io/docs/schema-org/api/schema/job-posting

Ricerca web
- https://api-dashboard.search.brave.com/documentation/pricing
- https://feedbagel.com/post/brave-drops-free-search-api-tier-puts-all-developers-on-metered-billing
- https://costbench.com/software/web-scraping/tavily/free-plan/
- https://docs.anthropic.com/it/docs/about-claude/pricing
- https://github.com/deedy5/ddgs — https://pypi.org/project/ddgs/

Deduplica, anti-truffa, corsi
- https://arxiv.org/pdf/1407.4416 (MinHash vs SimHash)
- https://baselight.app/u/kaggle/dataset/shivamb_real_or_fake_fake_jobposting_prediction (EMSCAD)
- https://hadibudhy.github.io/machine/learning/fake-job-detection/
- https://www.money.it/offerta-lavoro-tramite-whatsapp-dietro-si-nasconde-truffa-sofisticata
- https://www.telefonino.net/notizie/allarme-task-scam-arrivano-false-offerte-lavoro-whatsapp/
- https://www.ilrestodelcarlino.it/veneto/cronaca/venezia-la-truffa-dei-like-13e7e17a
- https://www.sviluppolavoroitalia.it/documents/d/sli/pro_scheda-informativa_umbria_catalogo-formativo-gol_rev1
- https://www.dieti.unina.it/index.php/en/third-mission/life-long-learning (Federica)
- https://ec.europa.eu/futurium/en/system/files/ged/webinar_slides_context_qdr_002.pdf (QDR)

Browser agent e form
- https://playwright.dev/python/docs/api/class-locator (aria_snapshot mode="ai", get_by_ref, normalize)
- https://playwright.dev/python/docs/aria-snapshots
- https://github.com/browser-use/browser-use (pyproject.toml verificato)
- https://www.skyvern.com/docs/developers/self-hosted/overview
- https://docs.stagehand.dev/v3/sdk/python
- https://www.joinmassive.com/blog/browser-use-vs-stagehand-vs-skyvern-choosing-an-agent-browser-framework
- https://github.com/khrees/autoply
- https://github.com/shwechau/applymatic
- https://github.com/lavague-ai/LaVague

Risposte aziende, .ics
- https://huggingface.co/VivekMalipatel23/applicationTracker_DeBERTa_v3_base_finetuned
- https://pypi.org/project/icalendar/

Assistente e modalità sviluppatore
- https://github.com/anthropics/claude-agent-sdk-python — https://pypi.org/project/claude-agent-sdk/
- https://code.claude.com/docs/en/agent-sdk/python
- https://docs.ollama.com/api/anthropic-compatibility
- https://github.com/SWE-agent/mini-swe-agent — https://docs.litellm.ai/docs/projects/mini-swe-agent/
- https://docs.openhands.dev/sdk/arch/overview
- https://pypi.org/project/aider-chat/ (requires_python <3.13)
- https://fastapi.tiangolo.com/tutorial/server-sent-events/
- https://ai-sdk.dev/docs/ai-sdk-ui/stream-protocol
- https://github.com/vercel/ai-elements
- https://www.assistant-ui.com/docs/runtimes/custom/local-runtime
- https://ai.pydantic.dev/ui/overview

Test e valutazione
- https://github.com/lundberg/respx
- https://github.com/kiwicom/pytest-recording — https://vcrpy.readthedocs.io/
- https://pypi.org/project/mail-devel/ — https://pypi.org/project/pymap/
- https://github.com/promptfoo/promptfoo
- https://openai.com/index/openai-to-acquire-promptfoo/
- https://reui.io/components/kanban (kanban: non serve, job-ops `InProgressBoardPage.tsx` già importato)
