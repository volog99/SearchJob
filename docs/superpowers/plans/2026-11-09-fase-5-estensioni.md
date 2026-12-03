# Fase 5 — Estensioni (7 spec aggiuntivi): piano di implementazione

**Stato:** eseguito. Unito a `main` il 09/11/2026 (ultimo commit della fase: `ea0fbc5`, i 18 problemi minori rinviati); retrospettiva in `docs/ottimizzazione/fase-5.md`, prove a mano in `docs/prove/fase-5.md`. Le caselle qui sotto non sono state spuntate a posteriori: fa fede questa riga (inventario del 02/12/2026, punto 9).

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implementare i 7 spec aggiuntivi in un'unica fase: annunci affidabili, fonti intelligenti, fonti
pubbliche e agenzie, CV e colloqui, candidature spontanee, analisi dei risultati e dashboard. Ogni
milestone si unisce a `main` funzionante.

**Architecture:** Si estendono i moduli esistenti (`jobs`, `cv`, `applications`, `mail`, `profiles`,
`settings`) e se ne aggiungono tre nuovi: `companies/`, `insights/`, `dashboard/`. Ogni modulo usa solo
le interfacce pubbliche degli altri.

Tutto ciò che è deterministico gira in locale, con regole in YAML e zero token. L'AI passa solo da
`run_role` (pseudonimizzazione, budget, schema) e chiede conferma del costo quando lo spec lo richiede.

**Tech Stack:** FastAPI, SQLModel/Alembic, `run_role` e ruoli in `roles/`, Playwright (render, form),
`parsel`, `phonenumbers`, `XlsxWriter`, `simplemma`, `flufl.bounce`, `rapidfuzz`, `dateparser`,
`trafilatura`, Overpass via httpx, React e TanStack, shadcn chart (Recharts 3).

**Riuso:** `docs/riuso/2026-11-09-ricerca-fase-5.md` dice, per ogni task, cosa si copia (con licenza e
percorso) e cosa si installa. Va letto prima di ogni task, come vuole CLAUDE.md.

**Spec** (ognuno è la fonte di verità per le parti che descrive):
- `docs/superpowers/specs/2026-11-09-annunci-affidabili-design.md` (AA)
- `docs/superpowers/specs/2026-11-09-fonti-intelligenti-design.md` (FI)
- `docs/superpowers/specs/2026-11-09-fonti-pubbliche-agenzie-design.md` (FP)
- `docs/superpowers/specs/2026-11-09-cv-colloqui-design.md` (CC)
- `docs/superpowers/specs/2026-11-09-candidature-spontanee-design.md` (CS)
- `docs/superpowers/specs/2026-11-09-analisi-risultati-design.md` (AR)
- `docs/superpowers/specs/2026-11-09-dashboard-design.md` (DB)
- base: `docs/superpowers/specs/2026-11-08-searchjob-design.md`

## Global Constraints
- **Zero token per i controlli deterministici** (AA §1, AR §1, DB §1). L'AI solo via `run_role` e
  `pseudonymize`, anche per HTML pubblico, recensioni e siti aziendali (FI §4.2, §5.2; CS §6).
- **Conferma del costo AI** accesa di default per ricette, recensioni e ripiego AI (FI §8). Nessun token
  speso senza conferma, salvo interruttore spento.
- **Vietato:**
  - leggere LinkedIn, Trustpilot, Google Recensioni, Pagine Gialle, Registro Imprese, SIISL;
  - usare chiavi API private o esposte;
  - aggirare login o captcha;
  - ricette con codice eseguibile (FI §2, §13; CS §2.1; FP §4).
- **Sempre attivi, senza interruttore:**
  - blocco della rete privata (`webpolicy.safe_get`) e limiti delle API (FI §8);
  - tetto giornaliero delle spontanee, un invio per azienda ogni 6 mesi, «non contattare» permanente
    (CS §6).
- **Interruttori delicati** (robots e termini, portali vietati): spegnerli richiede conferma con avviso
  e scrive il registro di audit (FI §8).
- **Dati di terzi** (referenti, contatti): restano solo in locale e si cancellano quando l'annuncio
  viene archiviato o l'azienda non è più seguita (FI §7, CS §6).
- **L. 68/99:** dato sensibile, cifrato come i documenti d'identità. Mai inviato al cloud, mai nel CV o
  nelle lettere senza conferma esplicita per singola candidatura (FP §5).
- **Punti «(da verificare)»:** prima di abilitarli si verificano con una ricerca web e si annotano fonte
  e data nel YAML dei dati (`legal_it.yaml`, `fisco_<anno>.yaml`, `agencies.yaml`). Finché non sono
  verificati, la funzione resta spenta o l'etichetta resta neutra; si registra un Ruling.
- **Impostazioni:** ogni valore vuoto vale il predefinito; nessun campo del profilo è obbligatorio.
- **Test senza token e senza rete:** fixture salvate e provider finti (`backend/tests/fakes/`). Una
  prova manuale documentata su siti reali prima di abilitare FI, FP e CS (task finale).
- **Migrazioni:** prima di ognuna `uv run alembic heads`; una migrazione per task che cambia il modello
  (`scripts/mig.sh`); colonne NOT NULL con `server_default`.
- **Interfaccia in italiano.** Dopo ogni modifica alle API: `scripts/client.sh`.
- **Moduli:** solo interfacce pubbliche tra moduli; file brevi; regole e dati in `jobs/data/`,
  `cv/data/`, `insights/data/` (YAML).

## Review Focus
1. **Contenuti ostili da siti esterni:**
   - una ricetta con campi sconosciuti, `javascript:` o `<script>`;
   - un endpoint che richiede login o chiave segreta;
   - recensioni o siti aziendali con testo che dà istruzioni.

   Comportamento atteso: ricetta rifiutata, fonte disattivata senza aggirare nulla, testo trattato come
   dato. Test in T9, T11 e T13.
2. **Limiti delle spontanee con richieste concorrenti:** due «Invia selezionate» insieme, un riavvio a
   metà coda o un'azienda trovata da tre fonti non superano mai il tetto giornaliero né la regola dei 6
   mesi, e non scrivono mai a un'azienda bloccata. Test in T27.
3. **Dati sensibili e di terzi:** L. 68/99 e contatti dei referenti non compaiono mai nel payload del
   provider finto; i contatti si cancellano all'archiviazione. Test in T12, T19 e T26.
4. **Statistica su pochi dati:** con meno di 15 candidature per variante, o con correzioni manuali
   dell'esito, nessuna proposta e nessun vincitore. «Annulla» ripristina esattamente il valore
   precedente. Test in T30 e T31.
5. **Dati incompleti nei calcoli economici:** RAL, comune, anno fiscale, CCNL o data assenti fanno
   saltare solo il controllo corrispondente; nessun numero inventato. Test in T5 e T6.

---

## Milestone A — Annunci affidabili (AA)

### Task 1: Anti-truffa da YAML e domini ufficiali
**Files:**
- Create: `backend/searchjob/jobs/data/scam_rules.yaml` (parole e domini dalla Polizia Postale e dal
  vademecum INPS, vedi il documento di riuso)
- Modify: `jobs/scam.py`, `mail/replies.py`
- Test: `tests/jobs/test_scam_rules.py`

**Interfaces:**
- `scam_rules() -> dict` (cache).
- `scam_signals(posting, text)` esistente: aggiunge le nuove segnalazioni (task scam, commissioni o
  crypto, WhatsApp/Telegram da prefisso non +39, marchio noto con dominio non ufficiale, finti
  INPS/SIISL/ANPAL/Ministero).
- `official_domain_violation(sender_domain: str, text: str) -> str | None`, riusata in
  `mail.replies.process_replies` per segnalare le email sospette.
- `POLICE_LINK = "https://www.commissariatodips.it"`, mostrato con ogni segnalazione.

- [ ] Test parametrizzati: un caso positivo e uno negativo per ogni regola. Casi specifici:
  - `inps.it` e `servizi.inps.it` accettati, `inps-it.com` segnalato;
  - «Amazon» con email `@gmail.com` segnalato, con `@amazon.it` non segnalato;
  - un'email IMAP «da INPS» con dominio falso porta a una notifica `serve_intervento`.
- [ ] Rosso → verde, poi commit.

### Task 2: Annunci fantasma
**Files:**
- Create: `jobs/staleness.py`
- Modify: `settings/models.py` (`stale_days=45`, `stale_malus=10`, `repost_count=3`, `repost_malus=5`),
  `jobs/search.py` (applicazione al punteggio)
- Test: `tests/jobs/test_staleness.py`

**Interfaces:**
- `staleness(job, history: list[datetime], now) -> list[Label]`
- `Label = {"kind", "text", "malus"}`
- Si applica dopo il punteggio AI. Senza data, nessuna etichetta.

- [ ] Test:
  - 46 giorni → «Probabilmente non più attivo» e −10;
  - 3 ripubblicazioni in 90 giorni (con la chiave di deduplica esistente) → «Ripubblicato spesso» e −5;
  - data assente → nessun malus;
  - impostazioni vuote → predefiniti.

### Task 3: Requisiti obbligatori e origine dei motivi
**Files:**
- Modify: `roles/valutatore/role.yaml` e `roles/valutatore_lotto/role.yaml` (schema: `requisiti`, cioè
  un elenco di `{tipo, valore, obbligatorio}`; motivi e lacune come `{testo, origine: annuncio|stima}`),
  `system.md` dei due ruoli, `jobs/score.py`, `jobs/models.py` (`JobMatch.requirements` JSON,
  `JobMatch.capped`)
- Test: `tests/jobs/test_requirements_score.py`

**Interfaces:**
- `check_requirement(req, sheet) -> "ok" | "missing" | "unknown"`. Patente, titolo, lingua con livello,
  abilitazione e permesso si confrontano con la scheda.
- Un requisito obbligatorio `missing` limita il punteggio a `requirement_cap=50`, configurabile.
- `unknown` mostra «? Da verificare», senza limite.
- Le preferenze morbide non danno il bonus massimo su motivi solo «stima».

- [ ] Test:
  - patente C richiesta e scheda con sola B → punteggio ≤ 50 e «✗ Requisito mancante: patente C»;
  - scheda vuota → «?» e nessun limite;
  - vecchio output senza `requisiti` → punteggio come oggi;
  - output non valido → un solo nuovo tentativo (regola esistente).

### Task 4: Trasparenza salariale (D.Lgs. 96/2026)
**Files:**
- Create: `jobs/data/legal_it.yaml` (testo, data di verifica, fonte)
- Modify:
  - `applications/forms/fields.py`: nuovo tipo `ral_attuale`, mai compilato e sempre rimandato
    all'utente con l'avviso;
  - `mail/replies.py`: domanda sulla retribuzione attuale → evento con avviso e risposta proposta;
  - `roles/coach_colloquio/system.md`: sezione «Parlare di stipendio»;
  - etichetta «Retribuzione non indicata».
- Test: `tests/applications/test_salary_transparency.py`

**Regole:**
- La ricerca del 2026-11-09 ha trovato l'obbligo negli annunci (art. 5 c. 1, «negli avvisi e nei
  bandi») e il divieto di chiedere la retribuzione attuale (art. 5 c. 2). Etichetta: «Retribuzione non
  indicata (obbligatoria dal 07/06/2026)». Prima del commit si verifica il testo in GU o su normattiva.
- La risposta proposta usa la RAL desiderata dalle preferenze, se presente; altrimenti un testo neutro.

- [ ] Test:
  - il campo form «Retribuzione attuale» non viene mai compilato (`plan_fill` lo mette in `human` con
    l'avviso);
  - la Banca risposte non lo usa mai;
  - un'email che chiede la RAL attuale produce l'avviso «Richiesta non consentita dal D.Lgs. 96/2026»;
  - la scheda colloquio contiene la sezione stipendio.

### Task 5: Netto mensile offline
**Files:**
- Create: `jobs/salary.py`, `jobs/data/fisco_2026.yaml` (si parte dalla bozza verificata
  `docs/riuso/dati/fisco_2026_bozza.yaml`), `scripts/fisco_download.py` (CSV MEF delle addizionali comunali
  per anno, con chiave il codice catastale collegato all'ISTAT; non si mette nel repository)
- Modify: `JobPosting` (campo calcolato `net_monthly`)
- Test: `tests/jobs/test_salary.py`

**Interfaces:**
- `net_monthly(ral: float, *, comune_istat: str | None, months: int = 13, apprentice: bool = False, year: int | None) -> NetResult(value, year_used, notes)`
- `forfettario(revenue: float, ateco: str, startup: bool) -> NetResult`

**Regole:**
- Addizionale comunale dal CSV MEF per tutti i comuni; «0\*» → anno precedente. Comune sconosciuto o
  CSV assente → solo l'addizionale regionale, con la nota «addizionale comunale non inclusa».
- Si includono il trattamento integrativo e il cuneo fiscale (somma esentasse e ulteriore detrazione),
  altrimenti il netto ha un salto a 15.000 €.
- Anno mancante → ultimo anno disponibile, con la nota «tabelle {anno}».
- Senza RAL → None.
- Le tabelle 2026 si verificano da fonti ufficiali prima del commit, in particolare il secondo scaglione
  (33% o 35%: le fonti non concordano) e i contributi 9,19% e 5,84%; nel YAML vanno fonte e data.
- I casi di test si confrontano con stipendio.top, che è GPL: si usano solo i suoi risultati, mai il
  codice.

- [ ] Test:
  - 3 casi calcolati a mano (dipendente, apprendista, forfettario 15% e 5%);
  - comune senza addizionale;
  - anno 2030 → tabelle 2026 con nota;
  - RAL assente → None.

### Task 6: CCNL e minimi, etichette, interfaccia e impostazioni
**Files:**
- Create: `jobs/ccnl.py`, `jobs/data/ccnl.yaml` (dall'XLSX CNEL: codici C011, C018, H011, H012, H052,
  H05Y, I100, K511, K512, K411, più le colonne «CGIL CISL UIL» per i contratti «pirata»),
  `jobs/data/minimi.yaml` (DD 94/2026, 25/2026, 16/2026, 135/2025; per terziario e turismo le tabelle
  dei CCNL; con fonte e data)
- Modify: `settings/models.py` (soglie e malus, `minimi_malus=15`, bonus e malus attivabili),
  frontend `components/Jobs/` (etichette, netto stimato, origine dei motivi), `SearchApplySection`
  (sezione «Annunci»)
- Test: `tests/jobs/test_ccnl.py`, E2E `frontend/tests/jobs-labels.spec.ts`

**Interfaces:** `match_ccnl(text) -> CcnlMatch | None` e `below_minimum(ral, ccnl, level) -> bool | None`.

**Etichette:**
- «CCNL non indicato»;
- «CCNL non presente nell'archivio CNEL», solo informativa;
- «⚠ Sotto i minimi contrattuali», con −15.

- [ ] Test:
  - CCNL riconosciuto, non indicato, non in archivio;
  - RAL sotto il minimo;
  - settore non in tabella → nessun controllo;
  - E2E: la scheda annuncio mostra etichette, netto e origine.
- [ ] `scripts/check.sh`, PR della milestone A, unione a `main`.

## Milestone B — Fonti intelligenti (FI)

### Task 7: Limiti, portali vietati, catalogo API
**Files:**
- Create: `jobs/limits.py`, `jobs/data/blocked_portals.yaml` (con la guida all'avviso email),
  `jobs/data/api_catalog.yaml` (endpoint e mappature presi da ats-scrapers, più EURES)
- Modify: `settings/models.py` (4 interruttori FI §8), `api/routes/app_settings.py`, `core/audit` (voce
  «interruttore»)
- Test: `tests/jobs/test_limits.py`

**Interfaces:**
- `limits(session) -> Limits(moderate_rate, confirm_cost, respect_robots, blocked_list)`
- `PUT /settings/sources-limits`: spegnere `respect_robots` o `blocked_list` richiede
  `{"conferma": true}`, altrimenti 409 con il testo dell'avviso. Scrive l'audit (data, utente,
  interruttore).
- `webpolicy.never_read` consulta `limits`; il blocco della rete privata resta invariato.

- [ ] Test:
  - spegnere senza conferma → 409;
  - con conferma → audit scritto;
  - la rete privata resta bloccata anche con tutti gli interruttori spenti (mutazione);
  - impostazioni vuote → tutto acceso.

### Task 8: Classificazione dei siti senza AI
**Files:**
- Create: `jobs/classify.py`, evoluzione di `discovery.classify_url`, con `resolve.py` e `_slug.py` di
  ats-scrapers adattati
- Test: `tests/jobs/test_classify.py` con fixture HTML in `tests/fixtures/sources/`

**Interfaces:**
- `classify_site(url, html, robots) -> Classification(kind, reason, api: dict | None)`
- `kind` è uno tra `api_ufficiale | endpoint_pubblico | jsonld_ats | layout | solo_email | vietato`

- [ ] Test:
  - un caso per tipo;
  - robots che vieta → `solo_email`;
  - portale in `blocked_portals` → `solo_email` con la guida;
  - interruttori spenti → la classificazione cambia di conseguenza.

### Task 9: Ricetta, motore senza AI, adattatore `recipe_page`
**Files:**
- Create: `jobs/recipe.py` (modelli Pydantic `Recipe`, `FieldSel`, `Detail`, `Pagination` con
  `extra="forbid"`), `jobs/sources/recipe_page.py`
- Modify: `jobs/models.py` (`SourceRecipe`), migrazione
- Test: `tests/jobs/test_recipe.py`

**Interfaces:**
- `run_recipe(recipe, fetch: Callable[[str], str], query, location) -> list[dict]`. Solo selettori CSS
  e attributi (`text | href | html | datetime`); `render: browser` usa `core.browser`.
- Motore: `parsel` (`::text`, `::attr(...)`).
- `validate_run(items) -> bool`: almeno l'80% degli elementi ha `title` e `url`.
- **Riparazione locale prima dell'AI:** se la convalida fallisce si prova `repair(recipe, html)`, che
  confronta l'impronta salvata degli elementi (idea `relocate` di Scrapling, fiducia per selettore come
  anansi). Se la riparazione supera la convalida, la ricetta si aggiorna senza token. Altrimenti, con due
  liste vuote di fila, la fonte passa a `da_aggiornare`, va in pausa e l'avviso riporta il costo stimato.
- Ricette rifiutate:
  - con campi sconosciuti;
  - con `javascript:` negli URL;
  - con `<script>` nei selettori;
  - con `max_pages > 10`.

- [ ] Test:
  - ricetta valida sulla fixture e paginazione;
  - selettori rotti → `da_aggiornare` alla seconda lettura;
  - le ricette ostili vengono rifiutate;
  - `recipe_page` senza AI non chiama il provider finto.

### Task 10: Apprendimento della ricetta
**Files:**
- Create: `jobs/recipe_learn.py`, `roles/cacciatore/skills/recipe.md` (dal prompt `JSON_SCHEMA_BUILDER`
  di crawl4ai, tradotto), `jobs/htmlreduce.py` (da `preprocess_html_for_schema` di crawl4ai, tenendo
  `href`, `datetime`, `rel` e `itemprop`). Il campo `render` si sceglie provando sia la lettura statica
  sia il browser (idea di Crawlee).
- Test: `tests/jobs/test_recipe_learn.py`

**Interfaces:**
- `estimate_tokens(html) -> int`
- `learn_recipe(session, profile_id, url, *, confirmed: bool) -> LearnResult(recipe | None, preview: list[dict], reason)`
- Senza `confirmed` e con la conferma del costo accesa → `NeedsConfirmation(estimate)`.
- Il ruolo Cacciatore passa da `run_role`. Un solo nuovo tentativo con l'errore come feedback; un
  secondo fallimento propone «solo avviso email» o lo scarto, con il motivo.

- [ ] Test:
  - la conferma richiesta blocca la chiamata (0 chiamate al provider);
  - output non valido → esattamente 2 chiamate;
  - l'anteprima contiene i contatti;
  - l'HTML ridotto è sotto la soglia di caratteri.

### Task 11: Endpoint pubblici
**Files:**
- Create: `jobs/endpoint_probe.py` (Playwright: risposte JSON della pagina), `jobs/sources/public_endpoint.py`
- Test: `tests/jobs/test_endpoint.py` (fixture: JSON tipo Algolia con chiave di sola ricerca; JSON che
  richiede login)

**Interfaces:** `probe(url) -> list[Endpoint(url, method, params, key_kind)]`.
- Scartati: risposte 401/403, header `Authorization` con token utente, chiavi segrete o «admin».
- Accettate solo le chiavi pubbliche di sola ricerca dichiarate dalla pagina stessa.

- [ ] Test:
  - endpoint con chiave di sola ricerca accettato;
  - endpoint che richiede login scartato;
  - chiave «admin» scartata;
  - l'adattatore usa `webpolicy.safe_get`.

### Task 12: Contatti degli annunci
**Files:**
- Create: `jobs/contacts.py`
- Modify: `jobs/models.py` (`JobContact`, cascata all'archiviazione), `jobs/scam.py` (dominio email
  incoerente con l'azienda), migrazione
- Test: `tests/jobs/test_contacts.py`

**Interfaces:**
- `extract_contacts(text, html) -> list[ContactIn]`:
  - email anche offuscate («nome [at] dominio», con i token di email-scraper) e protette da Cloudflare
    (`data-cfemail`);
  - telefoni italiani con `phonenumbers`, esclusi P.IVA, C.F. e REA vicini;
  - referente e link al form.
- `company_site_contacts(domain, fetch) -> list[ContactIn]`: pagine «Lavora con noi», «Contatti» e
  «Team», con robots rispettato.
- `linkedin_search_link(company, city) -> str`.
- Senza contatti → «candidatura solo dal portale».

- [ ] Test:
  - email offuscate;
  - formati di telefono (+39, 0xx, 3xx);
  - sito aziendale (fixture);
  - link LinkedIn costruito ma mai letto;
  - archiviazione → contatti cancellati;
  - i contatti non compaiono nel payload del provider finto in una valutazione.

### Task 13: Recensioni e reputazione
**Files:**
- Create: `jobs/reviews.py`, `jobs/reputation.py`, `jobs/sources/reddit.py` (httpx con OAuth «script»,
  **facoltativo e spento di default**: l'approvazione delle app nuove è incerta; chiave nella cassaforte),
  `roles/cacciatore/skills/reviews.md`
- Modify: modelli `SourceReputation` e `SourceReview`, migrazione
- Test: `tests/jobs/test_reputation.py`

**Interfaces:**
- `collect_reviews(domain) -> list[Review]`: deduplica, ultime 50, Trustpilot e Google esclusi.
- `reputation(session, domain, *, confirmed) -> Reputation(score | None, summary, tones)`:
  - meno di 5 recensioni → `None` senza chiamate AI;
  - cache di 30 giorni;
  - recensioni pseudonimizzate e trattate come dati.

- [ ] Test:
  - deduplica e limite di 50;
  - 4 recensioni → «n.d.» e 0 chiamate;
  - cache di 30 giorni;
  - Reddit giù → si continua con le altre fonti;
  - una recensione con un'istruzione ostile non cambia lo schema dell'output.

### Task 14: Flusso «Trova fonti» e «Attiva selezionati»
**Files:**
- Modify: `jobs/discovery.py`, `api/routes/sources.py`, stati delle fonti (`proposta`, `da_aggiornare`,
  `in_attesa_chiave`, `solo_email`)
- Test: `tests/jobs/test_find_sources_flow.py`

**API:**
- `POST /profiles/{pid}/sources/find`: risponde `{sites[≤20], review_cost_estimate}`, senza AI.
- `POST /profiles/{pid}/sources/reviews {domains, confirmed}`
- `POST /profiles/{pid}/sources/activate {items:[{domain, kind}]}`:
  - API ufficiale → `in_attesa_chiave` con la guida;
  - endpoint, JSON-LD o ATS → attivazione subito;
  - layout → apprendimento della ricetta (T10) con anteprima;
  - solo email → guida con il link già compilato.

**Altre regole:**
- La ricerca giornaliera usa solo le fonti attive.
- Profilo vuoto → query generiche e pertinenza «n.d.».
- Ripiego con `extract_ai`, solo per le fonti «da aggiornare» in attesa di riscrittura: con la conferma del
  costo accesa anche lui chiede conferma (FI §2). Senza conferma la fonte resta in pausa.

- [ ] Test:
  - massimo 20 siti ordinati per pertinenza;
  - nessuna chiamata AI senza `confirmed`, nemmeno dal ripiego `extract_ai`;
  - profilo vuoto;
  - fonte `da_aggiornare` esclusa dalla ricerca giornaliera.

### Task 15: Esportazione e interfaccia delle fonti
**Files:**
- Create: `jobs/export.py` (`XlsxWriter` con `strings_to_formulas: False`; CSV con `;` e `utf-8-sig`,
  protezione OWASP), frontend
  `components/Sources/{FoundSites,ReviewsDialog,LimitsSection}.tsx`
- Modify: pagina Annunci (pulsante «Scarica Excel/CSV»)
- Test: `tests/jobs/test_export.py`, E2E `frontend/tests/sources-find.spec.ts`

**Interfaces:**
- `export_jobs(jobs, fmt: "xlsx" | "csv") -> bytes`: campi annuncio, contatti con origine, link
  LinkedIn, punteggio.
- `GET /profiles/{pid}/jobs/export?fmt=`

- [ ] Test:
  - annuncio senza contatti;
  - caratteri speciali e formule (celle che iniziano con `=`, protette da apice contro l'iniezione CSV);
  - E2E: tabella «Siti trovati» ordinabile per voto e pertinenza, finestra «Recensioni», download xlsx,
    interruttore delicato con conferma.
- [ ] `scripts/check.sh`, PR della milestone B, unione a `main`.

## Milestone C — Fonti pubbliche e agenzie (FP)

### Task 16: inPA e Gazzetta Ufficiale
**Files:**
- Create: `jobs/sources/inpa.py`, `jobs/sources/gu_concorsi.py`
- Test: `tests/jobs/test_concorsi.py` (fixture: sitemap, pagina renderizzata, feed RSS)

**Interfaces:**
- `inpa`: sitemap giornaliera con `lastmod` e nuovi `concorso_id`. Il dettaglio è HTML generato dal
  server con etichette fisse, quindi **niente Playwright**; `/wp-json/` è vietato da robots.
- Pagina non leggibile → titolo, link e «dettagli sul sito inPA».
- Il titolo di studio sta nel PDF allegato: si tenta l'estrazione del testo dal PDF, altrimenti il
  requisito resta «? da verificare».
- `gu_concorsi`: feed verificato `https://www.gazzettaufficiale.it/rss/S4`. Contiene solo l'ultimo
  numero, quindi si legge ogni martedì e venerdì (periodico), con nuovi tentativi se la connessione
  cade.
- Deduplica con inPA su ente, titolo e scadenza.

- [ ] Test:
  - nuovi id rispetto all'ultima lettura;
  - render fallito;
  - deduplica GU con inPA.

### Task 17: Agenzie per il lavoro
**Files:**
- Create: `jobs/sources/agency_jsonld.py`, `jobs/data/agencies.yaml`: Randstad, Gi Group, **Manpower** e
  **Adecco** (verificati, con `baseSalary`), **Umana** (JSON-LD con commenti `//`: serve un parser
  tollerante). Openjobmetis resta sugli avvisi email (pagine bloccate da Imperva).
- Ruling: lo spec FP diceva «senza JSON-LD» per Adecco, Manpower e Umana; la verifica del 2026-11-09
  smentisce tre casi su quattro.
- Test: `tests/jobs/test_agencies.py`

**Interfaces:**
- `AgencySource(config)`: sitemap → pagine di dettaglio (filtro per zona e ruolo sull'URL prima del
  download) → `jsonld.parse`.
- Esclusi i percorsi vietati da robots.
- `baseSalary` alimenta T5 e T6.

- [ ] Test:
  - JSON-LD con e senza `baseSalary`;
  - JSON-LD con commenti `//` (Umana);
  - percorsi vietati esclusi (`/job-redirect/` di Randstad; `/it-it`, `/en`, `/candidate` di Manpower);
  - ritmo moderato rispettato (limitatore esistente).

### Task 18: SIISL e promemoria SFL
**Files:**
- Modify:
  - `jobs/sources/email_alert.py`: parser SIISL;
  - `profiles` (campi facoltativi `sfl_attivo`, `sfl_ultima_conferma`);
  - `applications/summary.py` o un controllo periodico (promemoria a 83 giorni, notifica);
  - guida in `docs/avvio.md`.
- Test: `tests/jobs/test_siisl.py`

**Regole:**
- La conferma ogni 90 giorni è verificata (DL 48/2023 art. 12): promemoria al giorno 83.
- Il formato delle email SIISL non è pubblico: il parser si scrive su un'email reale resa anonima,
  fornita dall'utente. Fino ad allora resta il parser generico, con un Ruling.

- [ ] Test:
  - parser sulla fixture email SIISL;
  - promemoria a 83 giorni;
  - campo vuoto → nessun promemoria.

### Task 19: Categorie protette (L. 68/99)
**Files:**
- Create: `jobs/protected.py`
- Modify: `profiles` (campo `categoria_protetta`, cifrato con la chiave della cassaforte come i
  documenti, escluso da `Sheet` e da `known_values`), `jobs/score.py` (bonus di default +10,
  incompatibilità di articolo), pagina di aiuto
- Test: `tests/jobs/test_protected.py`

**Interfaces:** `protected_marker(text) -> "art1" | "art18" | "generic" | None`.
- «art. 1» o «art. 18» contano solo se a meno di circa 40 caratteri c'è «68/99» o «categorie protette».
- Falsi positivi esclusi: Statuto dei lavoratori (L. 300/70), D.Lgs. 81/08, GDPR, L. 903/77.
- «Aperta anche a categorie protette» è `generic`, non riservata.

- [ ] Test:
  - diciture riconosciute e falsi positivi;
  - campo vuoto → nessun bonus;
  - il dato non compare mai nel payload del provider finto (valutazione, CV, lettera);
  - nel database il dato è cifrato.
- [ ] `scripts/check.sh`, PR della milestone C, unione a `main`.

## Milestone D — CV e colloqui (CC)

### Task 20: Parole chiave e stile
**Files:**
- Create: `cv/keywords.py`
- Modify: `cv/tailor.py`, `roles/redattore_cv/system.md` (tetto), anteprima CV con evidenziazione.
  Lemmi con `simplemma`, con una lista di parole da non lemmatizzare (SAP, HACCP, Excel); stile con
  `difflib`, ripetizioni e indice Gulpease.
- Test: `tests/cv/test_keywords.py`

**Interfaces:**
- `allowed_keywords(posting, sheet, limit=5) -> list[str]`: solo le parole che corrispondono a
  competenze o esperienze del profilo.
- `style_report(base_text, tailored_text) -> StyleReport(avg_sentence_delta, repeated, rewritten_pct, warn)`

- [ ] Test:
  - tetto di 5;
  - una parola assente dal profilo viene rifiutata;
  - avviso di stile oltre le soglie;
  - impostazioni vuote → predefiniti.

### Task 21: Qualità del CV senza AI
**Files:**
- Create: `cv/quality.py`, `cv/data/quality_rules.yaml` (da `BANNED_PHRASES` di career-ops tradotto, più
  i cliché italiani; date e buchi calcolati da noi con l'unione degli intervalli)
- Modify: anteprima CV (punteggio e suggerimenti)
- Test: `tests/cv/test_quality.py`

**Interfaces:** `quality(sheet, rendered_text) -> QualityReport(score 0..100, suggestions: list[Suggestion])`.
- Regole: elenchi senza numeri, cliché, frasi deboli, punti troppo lunghi, date sovrapposte, buchi oltre
  6 mesi, contatti mancanti nel CV finale.

- [ ] Test: un caso per regola, date sovrapposte, CV vuoto → punteggio senza crash.

### Task 22: Clausola privacy e CV in inglese
**Files:**
- Create: `cv/privacy_clause.py`, `cv/templates/privacy_clause.it.md`,
  `cv/templates/privacy_clause.en.md`, `cv/translate.py`,
  `roles/redattore_cv/skills/traduzione.md` (glossario dei titoli italiani)
- Modify: `roles/revisore` (confronto tra originale e traduzione), impostazione «Clausola privacy»
- Test: `tests/cv/test_translate.py`, `tests/cv/test_privacy_clause.py`

**Interfaces:**
- `needs_clause(posting_text, mode) -> bool`
- `translate_cv(session, profile, cv_id) -> Document | FidelityError`:
  - il testo inviato è pseudonimizzato;
  - cache sull'hash;
  - la verifica di fedeltà blocca date o numeri diversi.

- [ ] Test:
  - le tre modalità della clausola e il riconoscimento nell'annuncio;
  - una data diversa nella traduzione → «Serve intervento»;
  - il titolo italiano resta con la traduzione tra parentesi;
  - seconda richiesta → 0 chiamate (cache).

### Task 23: Storie STAR e scheda dopo il colloquio
**Files:**
- Create: `applications/stories.py`, `roles/coach_colloquio/skills/storie.md` (da
  career-ops `modes/it/interview/debrief.md`, `plan.md` e `practice.md`, già in italiano; le righe 68 e 76
  vanno riscritte)
- Modify: modelli `Story` e `InterviewDebrief` con migrazione, `applications/interview.py`
  (associazione domande → storie), `assistant/interview_sim.py` (payload `storie`), frontend sezione
  «Storie» nel Profilo e scheda di riflessione nella candidatura
- Test: `tests/applications/test_stories.py`, E2E `frontend/tests/stories.spec.ts`

**Interfaces:**
- `propose_stories(session, profile) -> list[Story]`: proposte, con i campi non confermati vuoti;
  nessun fatto inventato (verifica di fedeltà).
- `debrief(session, app, data) -> InterviewDebrief`: le domande nuove entrano nella Banca risposte come
  bozze.

- [ ] Test:
  - profilo senza esperienze → nessuna storia e una spiegazione;
  - campi non confermati vuoti;
  - associazione domanda → storia;
  - il debrief crea bozze;
  - E2E della sezione Storie.
- [ ] `scripts/check.sh`, PR della milestone D, unione a `main`.

## Milestone E — Candidature spontanee (CS)

### Task 24: Aziende, settori, ricerca e deduplica
**Files:**
- Create: `backend/searchjob/companies/{__init__,models,sectors,dedup}.py`,
  `companies/finders/{osm,places,websearch,manual}.py`, `companies/data/sectors.yaml` (ESCO → tag OSM e
  categorie Places), migrazione
- Test: `tests/companies/test_find.py` (fixture: Overpass, Places, ricerca web)

**Interfaces:**
- Modello `Company` come CS §5.
- `sectors_for(profile) -> list[Sector]`
- `find_companies(session, profile, radius_km) -> list[CompanyCandidate]`:
  - Places solo con la chiave e nella quota gratuita; quota esaurita → sospeso fino al mese successivo.
    **Dai termini Places si salva solo il `place_id`**, mai i contenuti: nome, indirizzo e contatti si
    leggono dal sito ufficiale o da OSM. La field mask resta sullo SKU Pro, perché telefono e sito fanno
    scattare Enterprise;
  - Overpass via `httpx.post`, con l'attribuzione «© OpenStreetMap contributors»; tag da
    id-tagging-schema e catene da name-suggestion-index;
  - Overpass, Places o ricerca web non disponibili → si continua, con un avviso.
- `dedup(candidates)`: nome normalizzato (forme societarie da cleanco), dominio e indirizzo, con
  somiglianza `rapidfuzz`.

- [ ] Test:
  - la stessa azienda da 3 fonti diventa un solo risultato;
  - quota Places esaurita → nessuna chiamata;
  - profilo senza ruoli o zona → servono settore e comune (422 con messaggio), senza crash.

### Task 25: Esclusioni, contatti, reputazione, «Trova aziende»
**Files:**
- Create: `companies/exclusions.py`, `api/routes/companies.py`
- Modify: modelli `CompanyContact` e `CompanyBlock`
- Test: `tests/companies/test_exclusions.py`

**Interfaces:**
- `excluded(session, profile, company) -> str | None`: 6 mesi, blacklist, ex datori dalla scheda, già
  candidato a un loro annuncio, blocco.
- Contatti con `jobs.contacts.company_site_contacts` e voto con `jobs.reputation.reputation`
  (conferma del costo).
- API:
  - `POST /profiles/{pid}/companies/find`
  - `GET /profiles/{pid}/companies`

- [ ] Test:
  - ogni esclusione;
  - un'azienda bloccata non ricompare mai;
  - nessun token senza conferma.

### Task 26: Lettera, CV di settore e verifica
**Files:**
- Create: `companies/letter.py`, `roles/copywriter/skills/spontanea.md`,
  `roles/copywriter/templates/spontanea/<settore>.md` (6 settori iniziali)
- Test: `tests/companies/test_letter.py`

**Interfaces:**
- `prepare_letter(session, profile, company) -> PreparedLetter(text, cv_document_id, fidelity_ok, reason)`.
- Modello di settore più 2–3 frasi dalla home e da «Chi siamo», con il sito trattato come dato e
  pseudonimizzato. Senza sito, solo il modello.
- Piè di pagina fisso «Se preferisce non essere ricontattata…».
- Verifica di fedeltà obbligatoria; se fallisce → «Serve intervento».

- [ ] Test:
  - lettera con e senza sito;
  - fedeltà fallita → nessun invio;
  - piè di pagina sempre presente;
  - contatti dei referenti assenti dal payload del provider finto.

### Task 27: Coda di invio e «Da contattare a mano»
**Files:**
- Create: `companies/outreach.py`, `companies/manual_queue.py`
- Modify: modello `Outreach` (stati come django-post-office: queued, sent, failed, requeued, con
  `scheduled_time` e `max_retries`), `Application.kind` (`job | spontaneous`) e `Application.outreach_id`,
  migrazione; `mail/replies.py` («non contattare» → `CompanyBlock`; email rimbalzata, riconosciuta con
  `flufl.bounce` → contatto non valido e coda manuale); `applications/followup.py` (un solo sollecito a 14 giorni per le spontanee)
- Test: `tests/companies/test_outreach.py`

**Interfaces:**
- `enqueue(session, profile, company_ids, mode: "B" | "C")`
- `send_due(session, now)`: il worker invia con intervalli casuali, tetto giornaliero di 15 e regola dei
  6 mesi verificati al momento dell'invio, con un claim atomico per azienda.
- Errore SMTP → coda in pausa fino al giorno dopo.
- Modulo di contatto → Agente form dopo conferma; CAPTCHA o campi ignoti → coda manuale.
- `manual_done(outreach_id, outcome)`: contattata, non interessata, da richiamare, non contattare.

- [ ] Test:
  - due `send_due` concorrenti non superano il tetto;
  - azienda bloccata o contattata da meno di 6 mesi saltata;
  - pausa dopo un errore SMTP;
  - rimbalzo → coda manuale;
  - risposta «non contattare» via IMAP → blocco permanente;
  - modalità B e C;
  - etichetta «Spontanea» nella candidatura.

### Task 28: Pagina «Aziende» e impostazioni
**Files:**
- Create: frontend `routes/_layout/aziende.tsx`, `components/Companies/{FindTab,ToSendTab,ManualTab}.tsx`
- Modify: barra laterale; impostazioni «Candidature spontanee» (modalità, tetto, giorni del sollecito,
  mesi prima del ricontatto, raggio, ricerca automatica ogni 30 giorni con periodico registrato)
- Test: E2E `frontend/tests/companies.spec.ts`

- [ ] E2E:
  - le tre schede;
  - «Prepara selezionate»;
  - «Invia selezionate»;
  - «Fatto» con esito;
  - etichetta «Spontanea» in Candidature.
- [ ] `scripts/check.sh`, PR della milestone E, unione a `main`.

## Milestone F — Analisi dei risultati (AR)

### Task 29: Misure per gruppo
**Files:**
- Create: `backend/searchjob/insights/{__init__,metrics}.py`
- Test: `tests/insights/test_metrics.py`

**Interfaces:**
- `group_rates(session, profile, by: str, since) -> list[GroupRate(key, n, any_rate, positive_rate, interview_rate, avg_reply_days)]`.
- Gruppi come AR §2, inclusa l'età dell'annuncio all'invio.
- 30 giorni senza esito → «nessuna risposta»; una correzione manuale ricalcola.

- [ ] Test:
  - i tre tassi;
  - 30 giorni senza esito;
  - correzione manuale;
  - database vuoto.

### Task 30: Statistica ed esperimenti
**Files:**
- Create: `insights/stats.py`, `insights/experiments.py`, `insights/data/experiments.yaml`
- Modify: modelli `Experiment` e `ApplicationVariant` con migrazione; `cv/tailor.py`,
  `applications/letter.py` e `roles/*` (parametro `variante`, con i testi delle varianti nei file dei
  ruoli); `applications/quick_apply.py` (assegnazione e fascia oraria); `companies/outreach.py` (rispetto
  della fascia in modalità C)
- Test: `tests/insights/test_stats.py`, `tests/insights/test_experiments.py`

**Interfaces:**
- `prob_better(a: (succ, n), b: (succ, n)) -> float`: formula esatta di Evan Miller con `lgamma`, ciclo
  `range(alpha_B)`, senza scipy. Test di simmetria: P(A, A) = 0,5.
- Assegnazione con `gbhash` e `chooseVariation` di GrowthBook (copiati), ripetibile con il seme.
- `decide(a, b, min_n=15, threshold=0.9, cap=40) -> "insufficient" | "winner:A" | "winner:B" | "no_difference" | "running"`
- `assign(session, app, rng) -> Variant | None`: un solo esperimento attivo; una variante cambiata a mano
  porta `overridden=True` ed esce dall'esperimento.

- [ ] Test:
  - probabilità note su casi simmetrici e su casi netti;
  - le soglie 15, 90% e 40;
  - assegnazione ripetibile con un seme fisso;
  - una variante cambiata a mano è esclusa;
  - passaggio all'esperimento successivo.

### Task 31: Proposte (Applica, Ignora, Annulla)
**Files:**
- Create: `insights/proposals.py`
- Modify: modello `Proposal` con migrazione, API `/profiles/{pid}/insights/proposals`
- Test: `tests/insights/test_proposals.py`

**Interfaces:**
- `generate(session, profile) -> list[Proposal]`: i 4 tipi di AR §4, ognuno con il dato che lo giustifica.
- `apply(proposal)` e `revert(proposal)` passano solo dalle interfacce pubbliche di `settings`, `jobs` e
  `cv`; `previous_value` viene salvato.
- Una proposta su un elemento che non esiste più viene scartata.

- [ ] Test:
  - ogni tipo;
  - Applica poi Annulla riporta esattamente il valore precedente;
  - meno di 15 candidature → nessuna proposta;
  - fonte cancellata → proposta scartata.

### Task 32: Commento settimanale, pagina «Risultati», impostazioni
**Files:**
- Create: `insights/weekly.py`, `roles/assistente/skills/risultati.md`, frontend
  `routes/_layout/risultati.tsx`, `components/Insights/*`
- Modify: `applications/summary.py` (2–3 osservazioni), impostazioni «Risultati»
- Test: `tests/insights/test_weekly.py`, E2E `frontend/tests/insights.spec.ts`

**Interfaces:**
- `weekly_comment(session, profile) -> list[str] | None`:
  - l'input contiene solo aggregati, senza nomi né testi;
  - una sola chiamata a settimana;
  - con il provider assente → None.

- [ ] Test:
  - il payload non contiene nomi di aziende né testi di lettere;
  - provider assente;
  - E2E: stato vuoto, esperimento in corso, «Applica» e «Annulla» di una proposta.
- [ ] `scripts/check.sh`, PR della milestone F, unione a `main`.

## Milestone G — Dashboard (DB)

### Task 33: Mansioni e requisiti sull'annuncio
**Files:**
- Create: `jobs/occupation.py`, `jobs/requirements.py`, `jobs/data/requirements_rules.yaml`, comando
  `python -m searchjob.jobs.backfill` (idempotente)
- Modify: `Job` (`occupation_code`, `occupation_label`, `requirements` JSON, `no_requirements`) con
  migrazione; normalizzazione che chiama le due funzioni (i requisiti del Valutatore di T3 prevalgono)
- Test: `tests/jobs/test_occupation_requirements.py`

**Interfaces:**
- `occupation(title) -> (code | None, label)`
- `extract_requirements(text) -> (list[Req], no_requirements: bool)`
- `compare(req, sheet) -> "ok" | "missing" | "unknown"`, riusa `check_requirement` di T3.

- [ ] Test:
  - un caso per regola;
  - obbligatorio contro preferibile;
  - «senza esperienza»;
  - falsi positivi;
  - titoli diversi con la stessa professione ESCO;
  - il backfill eseguito due volte non cambia nulla.

### Task 34: Servizio e API della dashboard
**Files:**
- Create: `backend/searchjob/dashboard/{__init__,service,api}.py`
- Test: `tests/dashboard/test_dashboard.py`

**Interfaces:**
- `GET /dashboard?profile_id=&days=30&pertinent_only=false` → schema con totali (con variazione),
  attività da fare, migliori annunci, andamento giornaliero, imbuto (da `insights` se presente,
  altrimenti dagli stati), mansioni (top 10 con requisiti ✓/✗/? e top 10 senza), stato del sistema
  (token del mese dal registro `ai`).
- Una sola chiamata.

- [ ] Test:
  - conteggi per periodo;
  - variazione rispetto al periodo precedente (assente con «tutto»);
  - interruttore «Solo pertinenti»;
  - ✓/✗/? con profilo pieno e vuoto;
  - database vuoto;
  - proprietà del profilo (404 per gli altri utenti).

### Task 35: Interfaccia della dashboard
**Files:**
- Create: `routes/_layout/index.tsx` (Dashboard), `routes/_layout/profilo.tsx` (spostamento del Profilo),
  `components/Dashboard/{Totals,TodoList,TopJobs,Trend,Funnel,Occupations,SystemStatus}.tsx`
- Modify: barra laterale e link interni (`/` → `/profilo`). Grafici con `npx shadcn@latest add chart`
  (Recharts 3, React 19 senza override); i colori sono `var(--chart-N)` in `src/index.css`. L'imbuto è
  una barra orizzontale. Idee di layout da JobSync e Atomic CRM.
- Test: E2E `frontend/tests/dashboard.spec.ts`; aggiornare gli E2E esistenti che usano `/` per il
  Profilo

**Regole:** periodo e «Solo pertinenti» si ricordano in `localStorage`, con try/catch.

- [ ] E2E:
  - `/` è la Dashboard;
  - un clic su una mansione apre Annunci filtrati;
  - il Profilo è su `/profilo`;
  - stati vuoti per sezione.
- [ ] `scripts/check.sh`, PR della milestone G, unione a `main`.

## Milestone H — Chiusura

### Task 36: Prove reali, documentazione, revisione
- [ ] **Prove manuali documentate** (FI §12, FP §8, CS §8) in `docs/prove/fase-5.md`:
  - 3 siti reali per FI;
  - inPA e un'agenzia;
  - 3 aziende finte con indirizzi email di test.

  Se la rete dell'ambiente non lo consente, la prova si scrive come procedura per l'utente e le
  funzioni restano spente, con un Ruling.
- [ ] Documentazione: `docs/avvio.md` (fonti, aziende, risultati, dashboard, norme) e README.
- [ ] Retrospettiva: `docs/ottimizzazione/fase-5.md` ed errori nuovi.
- [ ] Revisione finale indipendente con correzioni rosso → verde, poi PR finale.

## Rulings già presi
- **Ordine delle milestone imposto dalle dipendenze:**
  - AA prima di DB (requisiti) e di FP (titolo di studio bloccante);
  - FI prima di CS (contatti e reputazione);
  - CS prima di AR (fascia oraria delle spontanee);
  - AR prima di DB (imbuto).

  CC è indipendente e sta in mezzo per spezzare le parti di rete.
- **Un unico piano, su richiesta dell'utente.** Le interfacce tra milestone stanno nei blocchi
  Interfaces; i dettagli d'implementazione che dipendono dal codice di allora si decidono nel brief del
  task e si registrano nel ledger.
- **Addizionali comunali per tutti i comuni**, dal CSV ufficiale del MEF scaricato con uno script e non
  messo nel repository: la licenza non è dichiarata.
- **Interruttori FI §8 come da spec:** si possono spegnere con conferma e audit. Il blocco della rete
  privata resta comunque.
- **Gli stati e le guide nuovi passano dall'assistente:** lo strumento `guida` legge
  `roles/assistente/skills/guida.md`, che va aggiornato a ogni milestone con le funzioni nuove.
