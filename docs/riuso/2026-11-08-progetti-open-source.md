# Riuso da progetti open source

**Obiettivo:** ridurre tempi e costi di sviluppo riusando prompt, logiche, template e componenti già
collaudati da altri progetti. I file utili sono stati copiati in `third_party/<progetto>/` con la loro
struttura originale. Ogni cartella contiene `SOURCE.md` (repository e commit d'origine) e la licenza.
SearchJob è per uso personale, non distribuito.

**Regola d'uso:**
- Il codice in `third_party/` **non viene mai importato a runtime**.
- Quando lo spec lo prevede, ogni parte viene portata nel modulo SearchJob corrispondente: tradotta in
  italiano, adattata e coperta da test.
- Nel file di destinazione resta il commento `# Adattato da <progetto>/<file>`.
- Così non si aggiungono dipendenze esterne e il codice resta coerente con lo spec.

## Progetti analizzati

| Progetto | Cos'è | Stack | Valore per noi |
|---|---|---|---|
| **career-ops** (santifer) | Agente di ricerca lavoro dentro le CLI AI: valutazione A–H, CV su misura, tracker | Node `.mjs`, prompt Markdown, Playwright | ★★★ prompt **già in italiano** (contratti CCNL, RAL, TFR…), scanner ATS (anche **Zucchetti InRecruiting**), template CV HTML, anti-truffa |
| **job-ops** (DaKheera47) | Pipeline self-hosted: scraping, punteggio 0–100, CV su misura, tracker, lettura Gmail | TypeScript, React+Vite, SQLite | ★★★ prompt di punteggio, **classificazione email delle aziende**, deduplica, componenti React |
| **Resume-Matcher** (srbhr) | Adattamento del CV all'annuncio, punteggio ATS, lettera | FastAPI, Next.js | ★★★ regole anti-invenzione, prompt di parsing/adattamento/lettera, punteggio ATS deterministico, controllo di fedeltà |
| **ai-job-search** | Framework Claude Code per la ricerca lavoro (mercato danese) | Markdown, Python stdlib | ★★ rubrica 0–100, preparazione colloqui, strumenti Python pronti (anti-injection, robots, deduplica) |
| **AIHawk** (v2) | Compilazione automatica di form ATS con LLM | Python, Playwright via MCP | ★★ prompt dell'agente form, guida per ogni ATS (selettori), chiave dedup, banca risposte |
| **JobSpy** | Scraper multi-portale (Indeed con Italia, LinkedIn, Google, Glassdoor) | Python | ★ modello annuncio normalizzato; scraper usabili solo come fonti **disattivate di default** (contro i termini dei portali) |
| **rendercv** | CV da YAML a PDF con Typst | Python + Typst | ★ solo traduzione italiana di mesi e date |

### Seconda ricerca: basi tecniche

| Progetto | Cos'è | Uso |
|---|---|---|
| **full-stack-fastapi-template** (FastAPI, MIT) | Scheletro ufficiale: FastAPI + SQLModel + Alembic, React 19 + Vite + TanStack + Tailwind/shadcn, login JWT, utenti, client API generato, Docker Compose, test pytest e Playwright | ★★★ **base della Fase 1**: login, utenti, database, migrazioni, interfaccia di partenza, Docker e test sono già fatti. Da adattare: PostgreSQL → SQLite, "Items" → i nostri moduli |
| **comuni-json** + **Comuni-Italiani-2018** | Elenco comuni ISTAT aggiornato (codice catastale, CAP, provincia) + coordinate | ★★ distanze in km **offline**, nessuna API di geocoding. Il codice catastale serve a decodificare il codice fiscale |
| **mrzmini** (MIT) | Lettura della zona MRZ di CIE, passaporto e permesso di soggiorno, solo numpy + pillow | ★★ estrazione locale dei dati dei documenti d'identità |
| **ESCO** (Commissione UE) | Classificazione di professioni e competenze in italiano (CSV/API) | ★★ sinonimi di ruolo e competenze per suggerimenti e matching senza AI. Il file si scarica al primo avvio e non è copiato in git. Licenza: riuso gratuito per qualunque scopo secondo la decisione 2011/833/UE (FAQ ESCO, verificata il 03/12/2026), citando la fonte («Questo servizio usa la classificazione ESCO della Commissione europea», nel riquadro dei ruoli vicini, T14) e segnalando le versioni modificate |

Destinazione: `full-stack-fastapi-template` → Fase 1 (scheletro del progetto); `comuni-italiani` →
Fase 1 (preferenze "Dove") e Fase 2 (filtro distanza); `mrzmini` → Fase 1 (documenti d'identità);
ESCO → Fase 2 (scoperta fonti e suggerimenti).

Progetti scartati come architettura: nessuno è un'app web locale multi-profilo come SearchJob. Si
riusano i pezzi, non la struttura.

## Decisioni che ne derivano (aggiornano lo spec)

1. **PDF del CV:** template HTML/CSS (da career-ops), stampati in PDF con **Playwright**, che è già
   una dipendenza per i form. Si toglie WeasyPrint: una dipendenza in meno. Il DOCX resta con
   `python-docx`/`docxtpl`, perché nessun progetto lo genera.
2. **Punteggio:** rubrica ibrida.
   - **Parte AI:** dimensioni competenze, esperienza, luogo, settore e crescita (job-ops), più i
     controlli di sbarramento lingua/idoneità (ai-job-search).
   - **Parte deterministica:** punteggio ATS sulle parole chiave (Resume-Matcher `ats.py`).
3. **Fedeltà:** le 9 regole anti-invenzione di Resume-Matcher, più il ripristino dei campi protetti
   (azienda, ruolo, date) dopo il passaggio dell'AI.
4. **Lettura delle risposte delle aziende:** router LLM di job-ops con soglie di confidenza.
   - ≥ 95: aggiornamento automatico.
   - 50–94: coda di revisione.
   - < 50: ignorata.

   L'elenco di parole chiave per il prefiltro IMAP viene integrato con i termini italiani.
5. **Fonti ATS:** endpoint pubblici di career-ops riscritti in Python con `httpx`. Hanno la
   priorità **InRecruiting** (molto diffuso in Italia), Greenhouse, Lever, Workday, SmartRecruiters,
   Personio, Teamtailor, Workable, Recruitee, Ashby, SuccessFactors, Factorial e Join.

## Mappa: cosa va dove e quando

Percorsi relativi a `third_party/`. Legenda dell'azione: **C** copia quasi identica · **A** adatta e
traduci · **P** porta in Python (riscrittura guidata).

### Fase 1 — Profilo, CV e prima candidatura

**privacy**
- `ai-job-search/tools/posting_guard.py` e `page_decode.py` — **C**: tolgono testo nascosto e
  caratteri invisibili, segnalano prompt injection negli annunci.
- `career-ops/lib/privacy-guard.mjs` e `config/privacy.example.yml` — **P**: modello per il blocco
  dei dati personali in uscita.

**ai**
- `Resume-Matcher/apps/backend/app/llm.py`, funzioni `_extract_json`, `_strip_thinking_tags` e il
  ciclo valida-e-riprova — **C**.
- `job-ops/orchestrator/src/server/services/llm/policies/*` — **P**: fallback json_schema → json
  → testo e criteri dei nuovi tentativi.

**documents / profiles**
- `Resume-Matcher/.../services/parser.py`, funzioni `restore_dates_from_markdown` e
  `restore_skills_from_markdown` — **A**, aggiungendo i mesi italiani.
- `Resume-Matcher/.../prompts/templates.py`, `PARSE_RESUME_PROMPT` — **A**, sullo schema JSON
  Resume esteso.
- `AIHawk/src/aihawk/profile.py`: lettura PDF/DOCX senza dipendenze e regola "mai inventare un
  contatto" — **A**.
- `AIHawk/src/aihawk/store.py`, tabella `answers` con provenienza — **A**, per la Banca risposte.
- `rendercv/.../italian.yaml` e `date.py` — **C**: mesi e date in italiano.

**cv (Redattore, Revisore)**
- `career-ops/templates/cv-template.html`, `cv-template.modern.html`, `cover-letter-template.html`
  e `fonts/` — **C**: diventano template Jinja2 per il modello moderno, la lettera e la base
  Europass.
- `Resume-Matcher/.../prompts/templates.py`, regole `CRITICAL_TRUTHFULNESS_RULES_TEMPLATE` e
  `IMPROVE_RESUME_PROMPT_*` — **A**.
- `Resume-Matcher/.../prompts/writing.py` e `refinement.py` — **A**.
- `Resume-Matcher/.../services/refiner.py`, `resume_preservation.py` e `improver.py` — **A**:
  `validate_master_alignment`, campi protetti, diff con percorsi ammessi.
- `career-ops/modes/pdf.md`, `modes/ats.md` e `templates/ats-rules.yml` — **A**: regole di
  adattamento del CV e lint ATS.
- `ai-job-search/tools/verify_pdf.py` — **C**: verifica che il PDF abbia testo estraibile.
- `ai-job-search/claude-prompts/skills/job-application-assistant/05-*` — **A**: adattamento per
  sezione e gestione dei buchi di carriera.

**Valutatore (annuncio incollato)**
- `career-ops/modes/it/_shared.md` e `modes/it/annuncio.md` — **A**: base del system prompt, già
  in italiano.
- `job-ops/shared/src/prompt-template-definitions.ts` e `.../services/scorer.ts` — **A**: rubrica
  e schema di output.
- `ai-job-search/claude-prompts/skills/job-application-assistant/04-*` — **A**: rubrica 0–100 con
  sbarramenti.
- `job-ops/.../services/manualJob.ts` — **A**: da testo incollato a campi strutturati.
- `Resume-Matcher/.../services/ats.py` e `text_match.py` — **C**: punteggio ATS deterministico,
  con le espressioni regolari tradotte in italiano.

**Copywriter**
- `Resume-Matcher/.../services/cover_letter.py` e `COVER_LETTER_PROMPT` — **A**.
- `career-ops/modes/cover.md` e `modes/_writing.md` — **A**: struttura della lettera e frasi da
  evitare.
- `ai-job-search/claude-prompts/skills/job-application-assistant/03-*`, `06-*` e `08-*` — **A**.

**applications (base)**
- `career-ops/templates/states.yml` e `templates/discard-reasons.yml` — **C**, con le etichette
  tradotte.
- `job-ops/shared/src/types/jobs.ts` — **A**: stati, fasi ed esiti.

**frontend**
- `job-ops/orchestrator/src/components/ui/*` — **C**: componenti shadcn/Radix per React e Vite.
- `job-ops/.../client/components/ScoreRing.tsx`, `FitAssessmentContent.tsx`, `StatusBadge.tsx` e
  `JobDescriptionMarkdown.tsx` — **A**.
- `job-ops/.../client/pages/OnboardingPage.tsx` e `onboarding/` — **A**: wizard di primo avvio.
- `Resume-Matcher/apps/frontend/components/builder/forms/*` e `sortable-item-list.tsx` — **A**:
  editor della scheda.
- `Resume-Matcher/apps/frontend/components/tailor/diff-preview-modal.tsx` e `ats-score-card.tsx`
  — **A**: anteprima delle modifiche dell'AI.

### Fase 2 — Ricerca automatica

**jobs, fonti**
- `career-ops/providers/*.mjs` — **P**: un adattatore Python per ogni ATS. `inrecruiting` per
  primo.
- `career-ops/providers/_salary-text.mjs` — **P**: stipendi in formato europeo ("35.000,00").
- `job-ops/extractors/adzuna/src/main.ts` — **P**: client Adzuna con paese `it`.
- `job-ops/career-boards/workday/src/workday-url-to-cxs.ts` — **P**.
- `career-ops/ats-vendor.mjs` — **P**: riconosce l'ATS di un URL.
- `ai-job-search/tools/robots_check.py` e `fetch_page.py` — **C**: controllo robots.txt e GET
  limitato.
- `JobSpy/jobspy/model.py` — **A**: riferimento per lo schema dell'annuncio normalizzato.
- `JobSpy/jobspy/util.py` — **C**: `extract_emails_from_text` e conversione HTML → testo.
- `JobSpy/jobspy/*` (scraper) e `job-ops/extractors/jobspy/scrape_jobs.py` — fonte opzionale
  "Portali (non ufficiale)", **disattivata di default**; dipendenze pesanti (pandas, curl_cffi)
  solo se attivata.

**jobs, deduplica**
- `job-ops/shared/src/job-matching.ts` — **P**: normalizza aziende e titoli e calcola la
  somiglianza; aggiungere i suffissi srl, spa, s.r.l.
- `AIHawk/src/aihawk/key.sql` — **P**: chiave canonica degli URL.
- `ai-job-search/tools/job_key.py` — **C**.
- `career-ops/fingerprint-core.mjs` — **P**: SimHash sul testo, per i ripubblicati dalle agenzie.
- `career-ops/data-static/aggregator-domains.txt` — **C**.
- `job-ops/.../services/applied-duplicate-matching.ts` — **P**.
- `job-ops/shared/src/location-support.ts` e `search-cities.ts` — **A**.

**anti-truffa e punteggio**
- `career-ops/modes/oferta.md` (blocco G "legitimacy") e `modes/oferta-signals/*` — **A**.
- `AIHawk/src/aihawk/judge.py` — **A**: domande chiuse e punteggio deterministico.
- `career-ops/batch/batch-prompt.md` — **A**: schema di riepilogo da cui partire per il JSON.

**scoperta fonti**
- `job-ops/.../services/onboarding-search-terms.ts` — **A**: termini di ricerca dedotti dal CV.

### Fase 3 — Candidature avanzate

**applications, form**
- `AIHawk/src/aihawk/apply.py` — **A**: prompt di sistema, strumento `finish_form`, giudice di
  verifica dopo l'invio, rilevatore di cicli. Le scelte "più plausibili" vanno sostituite con
  "bloccato" e una richiesta alla Banca risposte.
- `AIHawk/src/aihawk/plugins/*.md` e `plugins.py` — **C**: guida per ogni ATS, iniettata nel
  prompt.
- `career-ops/modes/apply.md`, `modes/it/candidarsi.md` e `ai-job-search/.../08-*` — **A**.
- `AIHawk/tests/sites/workday_local.py` — **C**: finto ATS locale per i test E2E.

**mail**
- `job-ops/.../post-application/ingestion/email-router.ts` — **P**: classificazione delle
  risposte delle aziende.
- `job-ops/.../post-application/ingestion/gmail-sync.ts` — **P**: soglie di confidenza e
  idempotenza.
- `job-ops/.../post-application/ingestion/gmail-api.ts` — **P**: parole chiave del prefiltro e
  estrazione del testo MIME (da adattare a IMAP).
- `job-ops/.../post-application/stage-target.ts` e `shared/src/types/post-application.ts` — **P**.
- `career-ops/modes/followup.md` e `ai-job-search/claude-prompts/commands/outcome.md` — **A**:
  solleciti e candidature ferme.

**frontend**
- `job-ops/.../client/pages/InProgressBoardPage.tsx`, `InProgressBoardCard.tsx` e
  `job/Timeline.tsx` — **A**.

**riferimento**
- `job-ops/orchestrator/src/server/db/schema.ts`: colonne delle tabelle jobs, stage_events,
  interviews e messaggi.

### Fase 4 — Assistente

- `career-ops/modes/it/interview/*` — **A**: piano, simulazione e debrief del colloquio, già in
  italiano.
- `ai-job-search/claude-prompts/commands/interview.md` e `.../07-*` — **A**: metodo STAR e domande
  difficili.
- `Resume-Matcher/.../prompts/templates.py`, `INTERVIEW_PREP_PROMPT` — **A**.
- `ai-job-search/claude-prompts/agents/*.md` — **A**: separazione tra contenuti fidati e non
  fidati, revisore dei fatti.

## Non copiato (e perché)

- **Contenuti specifici di USA e Danimarca:** visti, H-1B, leggi sulla trasparenza salariale,
  portali danesi, dati salariali danesi.
- **Generazione PDF di Resume-Matcher:** 1.150 righe legate a Next.js.
- **Architetture e interfacce:** l'interfaccia TUI di AIHawk, il database DuckDB e Hugging Face, la
  creazione automatica di account Workday.
- **Template LaTeX:** troppe dipendenze; abbiamo scelto l'HTML.
- **Typst:** stesso motivo.
- **`portals.example.yml` di career-ops** (188 KB): ha un'unica voce italiana (tenant
  InRecruiting); la si recupererà dalla scoperta fonti.

## Stima del risparmio

Prompt pronti (molti in italiano), regole anti-invenzione, rubriche, scanner ATS, template CV,
classificazione delle email e componenti UI riducono la stima di circa il **25–35%**. Lo scheletro
full-stack-fastapi-template elimina quasi tutta la parte di base della Fase 1 (login, database,
interfaccia, Docker, test). Stima aggiornata: **circa 4–5 settimane** in totale (lo spec, sezione 14,
ha il dettaglio per fase).

## Terza ricerca (Fasi 2–4) — riepilogo

Report completo: [`2026-11-08-ricerca-fasi-2-4.md`](2026-11-08-ricerca-fasi-2-4.md). Nuovi file in `third_party/`:

| Progetto | Cosa | Fase |
|---|---|---|
| **job-radar-agent** (`job_radar/sources/email_alerts.py`) | Lettura in sola lettura degli avvisi email dei portali, con ripiego oggetto + primo link | 2 |
| **JobRadar** (`jobradar/sources/aggregators.py`, `email_alerts.py`) | Client Adzuna/Jooble pronti, espressioni regolari per gli ID annuncio (deduplica esatta) | 2 |
| **autoply** (`src/core/form-filler/*`, `src/scrapers/__fixtures__`) | Classificazione dei campi dei form senza AI, domande "solo umano", riempimento robusto, pagine ATS per test offline | 3 |
| **mini-swe-agent** (`agents/default.py`, `environments/local.py`, `extra/bubblewrap.py`, `config/default.yaml`) | Agente di codice minimale con sandbox, ripiego per provider non Anthropic | 4 |

Decisioni suggerite dalla ricerca, da confermare nei piani delle fasi:
- **Fase 3:** form compilati con la `aria_snapshot(mode="ai")` di Playwright (nessuna dipendenza in più)
  al posto di browser-use, Skyvern o Stagehand.
- **Fase 4:** modalità sviluppatore con Claude Agent SDK (worktree, hook che bloccano `git push` e l'accesso
  a `data/`, limite di budget).
- **IMAP:** `imap-tools`.
- **Test:** `respx`, `pytest-recording` e `aiosmtpd`.
- **Annunci nelle pagine web:** adattatore generico per i dati strutturati JobPosting (schema.org).
- **Ricerca web:** Tavily (1.000 crediti gratuiti al mese) oppure `ddgs` (gratuito).

Da evitare: aider (richiede Python < 3.13), browser-use come dipendenza, Skyvern (licenza AGPL, 142
dipendenze), LaVague (inattivo).

Lavoro comune propedeutico (inizio Fase 3): **tool use e streaming** nei provider AI (`ai/providers`), che
servono sia ai form sia all'assistente.

## Ricerche successive
- Fase 9–10: `docs/riuso/2026-11-10-ricerca-fase-9.md`.
- Fase 11 (CV per i filtri ATS, lettura di documenti e foto): `docs/riuso/2026-11-11-ricerca-cv-documenti.md`.

## File tolti da `third_party/` nella pulizia (06/12/2026)
I pezzi già adattati restano nel codice; il sorgente originale è nella storia di git (PR di pulizia, tappa 6). Tolti:
`full-stack-fastapi-template` (tranne LICENSE, SOURCE.md e `frontend/src/index.css`), `react-dnd-kit-tailwind-shadcn-ui`,
`mrzmini/mrzmini/*`, `mini-swe-agent/src/*`, `Jobs_Applier_AI_Agent_AIHawk` `plugins/*.md`, `plugins.py` e `secret.py`
(le guide per ATS si riprendono dalla storia di git se si riparte con la compilazione dei moduli), `ai-job-search`
`03-writing-style.md`, `06-cover-letter-templates.md`, `commands/apply.md` e `rank.md`, e alcuni file mai adattati di
`career-ops`, `Resume-Matcher` e `job-ops`. Le righe sopra che li nominano valgono come indicazione di origine.
