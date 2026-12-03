# Fase 3 — Candidature avanzate: piano di implementazione

**Stato:** eseguito. Unito a `main` il 09/11/2026 (ultimo commit della fase: `88d6104`, correzioni della revisione finale); retrospettiva in `docs/ottimizzazione/fase-3.md`. Le caselle qui sotto non sono state spuntate a posteriori: fa fede questa riga (inventario del 02/12/2026, punto 9).

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** SearchJob si candida anche tramite i form dei siti aziendali e degli ATS, con Playwright. Si
ferma con «Serve intervento» ogni volta che non è sicuro. Inoltre:
- legge le risposte delle aziende e aggiorna lo stato delle candidature;
- propone i solleciti e crea l'evento `.ics` del colloquio con la scheda di preparazione;
- invia un riepilogo settimanale e le notifiche.

Prima di tutto si chiude il debito rinviato dalla Fase 2.

**Architecture:**
- **Form:**
  - `applications/forms/` contiene un classificatore deterministico dei campi, portato da autoply, e un
    ciclo Playwright «osserva → compila → verifica»;
  - lo stato della pagina si legge con `aria_snapshot(mode="ai")`;
  - l'AI interviene solo per le domande aperte (banca risposte, poi Copywriter);
  - la candidatura via form gira come task in background.
- **Risposte:** `mail/replies.py` legge la posta in sola lettura con un prefiltro a parole chiave e chiama
  un ruolo economico solo per i casi dubbi.
- **Impostazioni globali:** stanno nella tabella `AppSettings`.
- **Notifiche:** stanno nella tabella `Notification`.

**Tech Stack:**
- già presenti: FastAPI, SQLModel, Playwright 1.64.1 (`aria_snapshot(mode="ai")`, `get_by_ref`), `imap-tools`;
- solo per i test: `icalendar` (verifica del file `.ics`);
- nessun'altra dipendenza nuova.

**Spec:** `docs/superpowers/specs/2026-11-08-searchjob-design.md`:
- §8 (flusso, canali, documenti d'identità, modalità, sezione Candidature);
- §6.6 (banca risposte);
- §10.5–§10.7 (impostazioni di fonti, candidature e notifiche).

Riuso: `docs/riuso/2026-11-08-ricerca-fasi-2-4.md` §3.1–§3.3.

## Global Constraints

- Restano valide tutte le regole di `CLAUDE.md` e di `docs/ottimizzazione/errori.md`. In particolare:
  - pseudonimizzazione prima del cloud;
  - nessun campo obbligatorio;
  - test senza rete né token;
  - timeout su ogni chiamata di rete;
  - stati «in corso» sempre recuperabili;
  - regole web in `jobs/webpolicy.py`.
- **Spec §8.1:** «Serve intervento» con il motivo e i dati già preparati quando c'è:
  - un CAPTCHA;
  - un login (scaduto o richiesto);
  - una domanda nuova senza risposta;
  - una verifica di fedeltà fallita;
  - un documento d'identità richiesto.
- **Spec §8.3:** i documenti d'identità non vengono **mai** allegati in automatico.
- **Spec §8.2:**
  - i portali (LinkedIn, InfoJobs, Indeed…) sono **disattivati di default**;
  - in questa fase non si automatizzano: SearchJob prepara tutto e apre la pagina per l'invio manuale;
  - l'impostazione per portale esiste, con l'avviso sui termini d'uso.
- **Spec §8.4:**
  - modalità per profilo Manuale / Con approvazione / Automatica;
  - limiti (tetto giornaliero, soglia minima) disattivati di default;
  - il blocco dei doppi invii è sempre attivo.
- **Spec §8.5:**
  - stati: Inviata, Serve intervento, Visualizzata/Risposta, Colloquio, Offerta, Rifiutata, Ritirata;
  - follow-up dopo **10** giorni (configurabile);
  - lo stato si può sempre correggere a mano.
- **Form:**
  - uno screenshot per ogni passaggio;
  - al massimo **15** azioni e **5 minuti** per form;
  - browser sempre chiuso con `finally`;
  - nessun invio in modalità «Con approvazione» prima della conferma.
- **Posta in arrivo:**
  - lettura in sola lettura (`mark_seen=False`);
  - si salvano solo la categoria e un estratto ripulito di al massimo 300 caratteri;
  - mai il corpo completo.
- **Sicurezza di form e IMAP:** i domini dei form passano da `webpolicy.never_read` (niente indirizzi
  privati né portali vietati).

## Review Focus

1. **Form con CAPTCHA, login o campo obbligatorio sconosciuto.** Nessun invio, «Serve intervento» con lo
   screenshot e il motivo. Test nel Task 6.
2. **Form che chiede un documento d'identità o dati sensibili** (L. 68/99, stato civile, figli, salute).
   Il campo non viene mai compilato in automatico e la candidatura va in «Serve intervento». Test nei
   Task 5 e 6.
3. **Email di risposta ambigua:**
   - due candidature alla stessa azienda;
   - newsletter della stessa azienda;
   - risposta automatica «abbiamo ricevuto».

   Nessun cambio di stato sbagliato: nel dubbio lo stato resta com'è e l'evento si annota. Test nel
   Task 9.
4. **Sollecito:** mai inviato due volte, mai dopo una risposta o un rifiuto, mai in automatico. Test nel
   Task 10.
5. **Riavvio o crash a metà form:** la candidatura torna gestibile (`STALE`), senza browser rimasti
   aperti e senza doppio invio. Test nel Task 7.

## Struttura dei file

```
backend/searchjob/settings/{__init__.py, models.py (AppSettings), service.py (get_settings)}
backend/searchjob/applications/forms/{__init__.py, fields.py, snapshot.py, agent.py, run.py}
backend/searchjob/applications/{followup.py, ics.py, interview.py, summary.py}
backend/searchjob/mail/replies.py
backend/searchjob/notifications/{__init__.py, models.py, service.py}
backend/searchjob/jobs/sources/extract_ai.py
roles/{estrattore, smistatore, coach_colloquio}/{role.yaml, system.md}
roles/copywriter/skills/sollecito.md
backend/tests/fixtures/forms/{greenhouse.html, lever.html, captcha.html, multistep.html, identita.html}
backend/tests/fixtures/replies/*.eml  (30 email finte in italiano)
frontend/src/components/Applications/{ApplicationDetail, InterviewPrep, FollowupCard}.tsx
frontend/src/components/{Notifications/Bell.tsx, Settings/SearchApplySection.tsx}
frontend/tests/applications.spec.ts
```

---

## Milestone A — Debito della Fase 2 e impostazioni (Task 1–4)

### Task 1: Debito di sicurezza e fonti

**Files:**
- Modify: `jobs/webpolicy.py`, `jobs/manual.py` (`fetch_page`), `jobs/sources/jsonld.py`,
  `api/routes/sources.py`, `jobs/discovery.py`, `jobs/websearch.py`.
- Test: `backend/tests/jobs/test_phase2_debt.py`.

**Interfaces:**
- Produces:
  - `webpolicy.safe_get(client, url, *, max_redirects=5) -> httpx.Response`:
    - segue i redirect a mano;
    - rifiuta ogni passo verso un indirizzo privato, anche quando il nome si risolve a un IP privato
      (`socket.getaddrinfo`);
    - lancia `PermissionError`.
  - `fetch_page`, `_sitemap_locs` e il controllo dei link usano `safe_get`. robots.txt e sitemap passano
    da `jsonld.limiter`. Un robots.txt che risponde 401/403 vale come «vietato tutto».
  - `validate_source_config(kind, config) -> dict`:
    - `url` http(s) pubblico;
    - `ats` → `detect_ats(url)` obbligatorio;
    - un host Personio deve corrispondere a `^[a-z0-9-]+\.jobs\.personio\.(de|com)$`;
    - 422 se non valido.
  - Chiavi Adzuna salvate in due segreti, `api:adzuna_id` e `api:adzuna_key`, con lettura compatibile
    del vecchio `api:adzuna`. Un `None` lascia il segreto com'è, una stringa vuota lo cancella.
  - Tutti gli `httpx.Client` creati in `run_discovery`, `TavilyBackend` e `link_dead` si aprono con `with`.

- [ ] **Step 1:** Scrivere i test:
  - `test_redirect_to_private_blocked`: `MockTransport` con 302 verso `http://127.0.0.1/` → `PermissionError`;
  - `test_dns_private_blocked`: `getaddrinfo` sostituito via monkeypatch → `10.0.0.5`;
  - `test_robots_401_disallows`;
  - `test_sitemap_uses_limiter`: si contano le chiamate a `wait`;
  - `test_source_config_validated_422`: `http://192.168.1.2`, Personio con host arbitrario, ATS non
    riconosciuto;
  - `test_adzuna_partial_save_keeps_other_part`.

  Ogni guardia va verificata con una mutazione.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS. Poi `scripts/quick.sh`.
- [ ] **Step 5:** Commit: `fix(jobs): redirect/DNS privati, robots 401, config fonti validata, chiavi Adzuna separate` e push.

### Task 2: Debito della ricerca e dell'apprendimento

**Files:**
- Modify: `jobs/search.py`, `jobs/score.py`, `jobs/learning.py`, `jobs/sources/{__init__,jsonld}.py`,
  `jobs/sources/ats/__init__.py`, `api/routes/jobs.py`.
- Test: `backend/tests/jobs/test_phase2_debt.py`.

**Interfaces:**
- Produces:
  - `MAX_SCORED_PER_RUN = 100`: si valutano prima gli annunci più recenti (`posted_at`, poi
    `created_at`); gli altri restano «in_analisi» per la ricerca successiva.
  - `matches_roles` ed `expand_roles` si spostano in `jobs/sources/base.py` e valgono anche per
    l'adattatore JSON-LD.
  - Se un lotto successivo fallisce con `AllModelsFailed`, `score_batch` rilancia l'eccezione con
    l'attributo `partial: list[JobMatch]`. La pipeline fa comunque l'analisi approfondita dei parziali
    sopra soglia.
  - `learning.revert_discard(session, match)`: chiamata quando uno stato passa da «scartato» ad altro,
    toglie il contributo dello scarto da `Profile.learned`. Per farlo, al momento dello scarto si salva in
    `JobMatch.discard_snapshot: dict` (migrazione `0019`) cosa era stato aggiunto.
  - L'ultima scoperta conta solo i task `done`.
  - `ensure_default_sources`: un indice unico parziale `(profile_id, kind)` per i tipi predefiniti, più un
    `IntegrityError` ignorato.
  - `baseSalary` «1.400» o «1.400,50» viene letto con `parse_salary_it`.
  - `requirements` e `location` passano da `sanitize_external` in `_sanitized`.

- [ ] **Step 1:** Scrivere i test:
  - `test_scoring_capped_newest_first`;
  - `test_jsonld_filtered_by_role`;
  - `test_partial_batches_get_deep_analysis`;
  - `test_undiscard_reverts_learning`;
  - `test_failed_discovery_not_counted`;
  - `test_default_sources_unique_under_race` (due sessioni);
  - `test_italian_basesalary`;
  - `test_requirements_sanitized`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce e la migrazione `0019_phase2_debt` (up→down→up, `alembic check`).
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS. Poi `scripts/quick.sh`.
- [ ] **Step 5:** Commit: `fix(jobs): tetto valutazioni, filtro ruoli JSON-LD, scarti reversibili, debito Fase 2` e push.

### Task 3: Impostazioni dell'app (spec §10.5–10.7)

**Files:**
- Create: `settings/{models.py,service.py}`, `api/routes/app_settings.py`.
- Modify: `jobs/score.py`, `jobs/search.py`.
- Test: `backend/tests/settings/test_app_settings.py`.

**Interfaces:**
- Produces:
  - Tabella `AppSettings(id=1)`, migrazione `0020`. Campi e valori predefiniti:
    - `score_threshold: int = 70`;
    - `search_every_hours: int = 24`;
    - `discovery_every_days: int = 30`;
    - `followup_days: int = 10`;
    - `daily_apply_cap: int | None = None`;
    - `min_apply_score: int | None = None`;
    - `portals: dict[str, bool] = {}` (chiavi `linkedin`, `infojobs`, `indeed`; tutte False);
    - `notify_above_threshold: bool = True`;
    - `weekly_summary_email: bool = False`.
  - `get_settings(session) -> AppSettings`: crea la riga se manca. Nessun valore è obbligatorio e un
    valore `None` torna al predefinito.
  - API:
    - `GET /settings/app` (tutti gli utenti);
    - `PUT /settings/app` (solo amministratore), con validazione dei limiti: soglia 0–100, frequenze ≥ 1.
  - `SCORE_THRESHOLD`, `SEARCH_EVERY` e `DISCOVERY_EVERY` si leggono da `get_settings` (le costanti
    restano come predefiniti).

- [ ] **Step 1:** Scrivere i test:
  - `test_defaults_created_once`;
  - `test_threshold_used_by_search`: soglia 85, quindi un fit di 80 non attiva l'analisi approfondita;
  - `test_frequency_used_by_schedule`;
  - `test_put_admin_only_and_validated`;
  - `test_null_resets_default`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce e la migrazione `0020_app_settings`.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS. Poi `scripts/quick.sh`.
- [ ] **Step 5:** Commit: `feat(settings): soglia, frequenze, follow-up, limiti e notifiche configurabili` e push.

### Task 4: Lettura AI delle pagine senza dati strutturati (Estrattore)

**Files:**
- Create: `roles/estrattore/{role.yaml,system.md}` (`level: economico`), `jobs/sources/extract_ai.py`.
- Modify: `jobs/sources/jsonld.py`.
- Test: `backend/tests/jobs/test_extract_ai.py`.

**Interfaces:**
- Produces:
  - Output del ruolo:
    - `{"postings":[{"title","company","location","description","url","apply_email"}]}`, al massimo 20;
    - campi null se mancano.
  - `extract_postings(session, profile_id, html, page_url) -> list[RawJob]`:
    1. testo ripulito con `sanitize_external`, al massimo 12.000 caratteri;
    2. `run_role("estrattore", …)`;
    3. **controllo di fedeltà**: si tiene un annuncio solo se il suo `title` compare nel testo della pagina
       (confronto senza accenti né maiuscole) e se `url`/`apply_email`, quando presenti, compaiono nella
       pagina;
    4. `external_id = jsonld:<host>:ai:<sha1(title)[:10]>`.
  - `JsonLdAdapter`: per le fonti `non_strutturata` usa `extract_postings` invece di dare errore; apre la
    sua `Session(engine)`.

- [ ] **Step 1:** Scrivere i test:
  - `test_extracts_and_keeps_only_postings_present_in_page` (FakeProvider con un titolo inventato,
    che va scartato);
  - `test_unstructured_source_now_returns_jobs`;
  - `test_ai_down_sets_source_error`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS. Poi `scripts/quick.sh`, `scripts/check.sh`, prova reale via
      API (pagina finta servita in locale) e revisione leggera.
- [ ] **Step 5:** Commit: `feat(sources): Estrattore AI per pagine senza dati strutturati, con controllo di fedeltà`.
      PR della Milestone A, unita quando è verde. Aggiornare `docs/ottimizzazione/fase-3.md`.

---

## Milestone B — Form via Playwright (Task 5–7)

### Task 5: Classificazione dei campi e piano di compilazione

**Files:**
- Create: `applications/forms/fields.py`, adattato da `third_party/autoply/src/core/form-filler/field-classifier.ts`
  (`FIELD_PATTERNS`, `HUMAN_ONLY_PATTERNS`, `SENSITIVE_QUESTION_PATTERNS`, `isIdentityField`) e tradotto
  in italiano e inglese.
- Test: `backend/tests/applications/test_form_fields.py`.

**Interfaces:**
- Produces:
  - `FormField(ref: str, role: str, label: str, required: bool, options: list[str], kind: str)`, dove
    `kind` è uno tra `text`, `email`, `tel`, `select`, `radio`, `checkbox`, `file`, `textarea`.
  - `classify(field) -> str`. Valori possibili:
    - `nome`, `cognome`, `email`, `telefono`, `citta`, `cv`, `lettera`;
    - `linkedin`, `privacy_consenso`, `disponibilita`, `ral`, `patente`;
    - `aperta`, `sensibile`, `identita`, `sconosciuta`.
  - `FillPlan(values: dict[str, str], files: dict[str, str], human: list[str], sensitive: list[str], open: list[FormField])`.
  - `plan_fill(session, profile, fields: list[FormField]) -> FillPlan`:
    - i valori vengono da `effective_contacts`, dalla scheda e da `find_answer` della banca risposte;
    - il consenso privacy si spunta solo se il campo è obbligatorio;
    - i campi `sensibile` e `identita` non si compilano mai e finiscono in `sensitive`;
    - i campi `aperta` senza risposta in banca finiscono in `open`.

- [ ] **Step 1:** Scrivere i test, parametrizzati con 30 etichette italiane e inglesi:
  - `test_classify_italian_and_english_labels`;
  - `test_sensitive_never_filled`: «Appartieni alle categorie protette L. 68/99?», «Stato civile»,
    «Carta d'identità (fronte)»;
  - `test_answers_bank_reused`;
  - `test_empty_profile_plan_no_crash`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(forms): classificazione campi e piano di compilazione dalla scheda` e push.

### Task 6: Agente form con Playwright e finto ATS locale

**Files:**
- Create: `applications/forms/{snapshot.py,agent.py}`.
- Create: `backend/tests/fixtures/forms/*.html`, dalle fixture di autoply (`greenhouse.html`, `lever.html`)
  rese statiche, più `captcha.html`, `multistep.html` (Avanti → Invia), `identita.html` (campo upload
  documento) e una pagina di conferma.
- Test: `backend/tests/applications/test_form_agent.py`, con un server `http.server` locale in un fixture
  e Chromium da `/opt/pw-browsers`.

**Interfaces:**
- Produces:
  - `read_fields(page) -> list[FormField]`, da `page.locator("form, body").aria_snapshot(mode="ai")`;
    i riferimenti `[ref=eN]` si usano con `page.get_by_ref`; si rifà lo snapshot dopo ogni azione.
  - `FormResult(status: Literal["inviata","pronta","serve_intervento"], reason: str|None, screenshots: list[bytes], filled: dict[str,str])`.
  - `fill_form(page, plan_builder, *, files, submit: bool, max_actions=15, deadline_s=300) -> FormResult`.
    Si ferma con «Serve intervento» in questi casi:
    - CAPTCHA: iframe di reCAPTCHA o hCaptcha, oppure testo «non sono un robot»;
    - pagina di login: campo password;
    - `plan.sensitive` o `plan.human` non vuoti;
    - campo obbligatorio sconosciuto;
    - superamento del limite di azioni o di tempo.
  - Le domande aperte prendono la risposta dalla banca; se manca, `answer_questions` (Copywriter
    esistente), e la risposta deve passare `check_fidelity`. Senza risposta valida si aggiunge alla banca
    con `add_pending_question` e si va in «Serve intervento».
  - Pulsanti: «Avanti/Continua/Next» passa alla pagina successiva; «Invia/Candidati/Submit/Apply» invia
    solo se `submit=True`, altrimenti `status="pronta"`.
  - La riuscita si verifica col testo di conferma («grazie», «candidatura inviata», «received»), oppure con
    un cambio di URL senza errori del form.

- [ ] **Step 1:** Scrivere i test:
  - `test_greenhouse_filled_and_submitted`;
  - `test_lever_ready_not_submitted_in_approval`;
  - `test_multistep_next_then_submit`;
  - `test_captcha_stops_with_screenshot` (Review Focus 1);
  - `test_identity_upload_requested_stops` (Review Focus 2);
  - `test_unknown_required_field_stops`;
  - `test_action_limit_stops`.

  Le pagine sono servite da un server locale e il provider è finto.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS. Poi `scripts/quick.sh`.
- [ ] **Step 5:** Commit: `feat(forms): agente Playwright con snapshot AI, stop sicuri e screenshot` e push.

### Task 7: Candidatura via form nel flusso «Candidatura veloce»

**Files:**
- Create: `applications/forms/run.py`.
- Modify: `applications/quick_apply.py`, `applications/models.py`, `api/routes/applications.py`,
  `core/files.py` (screenshot cifrati).
- Test: `backend/tests/applications/test_apply_form.py`.

**Interfaces:**
- Consumes: `fill_form` e `plan_fill` (Task 5–6); `get_settings` (Task 3); `webpolicy.never_read`.
- Produces:
  - `ApplicationEvent.screenshot: str | None`, il percorso del file cifrato (migrazione `0021`).
  - Nuovi stati:
    - `in_compilazione`: task del form in corso, coperto da `STALE`;
    - `pronta`: form compilato, in attesa di conferma;
    - `ritirata`.
  - `quick_apply` con canale `form` (`apply_channel == "form"`, `apply_url` presente):
    - se il dominio è di un portale (`linkedin`, `infojobs`, `indeed`) → «Serve intervento: invia dal
      portale» con CV e lettera già pronti, a qualunque valore di `portals`, perché in questa fase non
      si automatizza;
    - se `never_read` → «Serve intervento»;
    - altrimenti si accoda il task `application.form` (Playwright in background, browser chiuso in
      `finally`).
  - Modalità del profilo: in «approvazione» (o con `submit` False) → `pronta`; `POST /applications/{id}/confirm`
    riaccoda con `submit=True`; in «automatica» → invio diretto.
  - Limiti: `daily_apply_cap` e `min_apply_score` si applicano solo se impostati.
  - `STALE` copre anche le candidature `in_compilazione`; all'avvio `recover_interrupted` riaccoda il task.

- [ ] **Step 1:** Scrivere i test:
  - `test_form_channel_queues_task_and_sends`;
  - `test_portal_domain_needs_manual_send`;
  - `test_approval_mode_ready_then_confirm`;
  - `test_daily_cap_only_when_set`;
  - `test_crash_midform_recoverable_no_double_send` (Review Focus 5);
  - `test_screenshots_saved_encrypted`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce e la migrazione `0021_form_apply`.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS. Poi `scripts/check.sh`, prova reale via API (finto ATS servito
      in locale, profilo finto, invio e screenshot) e revisione leggera.
- [ ] **Step 5:** Commit: `feat(applications): candidatura via form con approvazione, limiti e screenshot`.
      PR della Milestone B, unita quando è verde. Aggiornare la retrospettiva.

---

## Milestone C — Risposte delle aziende e follow-up (Task 8–10)

### Task 8: Lettura delle risposte

**Files:**
- Create: `mail/replies.py`, `roles/smistatore/{role.yaml,system.md}` (`level: economico`).
- Create: `backend/tests/fixtures/replies/*.eml`: 30 email finte in italiano su colloquio, rifiuto, richiesta
  documenti, conferma automatica, newsletter e altro.
- Modify: `mail/imap.py`.
- Test: `backend/tests/mail/test_replies.py`.

**Interfaces:**
- Consumes: `imap.fetch_alert_messages` (generalizzata in `fetch_messages(account, password, folder, since)`).
- Produces:
  - `match_application(session, profile, msg) -> Application | None`. Candidate: candidature inviate
    negli ultimi 120 giorni il cui dominio email o sito coincide con il dominio del mittente, oppure il
    cui nome d'azienda (normalizzato) compare nell'oggetto. Più candidature possibili → `None`, con
    l'evento «risposta da abbinare».
  - `classify_reply(session, profile_id, msg) -> Literal["colloquio","rifiuto","documenti","conferma","altro"]`:
    - prima un prefiltro a parole chiave («colloquio», «non è stata selezionata», «altri candidati»,
      «abbiamo ricevuto», «documenti»…);
    - poi `smistatore` solo per i casi `altro` ambigui;
    - l'output del ruolo include `interview_at` (ISO) se presente.
  - `process_replies(session, profile) -> int`:
    - aggiorna gli stati: `colloquio` → «Colloquio» (con `interview_at`), `rifiuto` → «Rifiutata»,
      `documenti` → «Serve intervento», `conferma` → nessun cambio;
    - lo stato messo a mano dall'utente non viene mai abbassato;
    - salva l'evento con un estratto ripulito di al massimo 300 caratteri.
  - Task periodico ogni ora per i profili che hanno candidature inviate. INBOX o `replies_folder` in sola
    lettura.
  - `PUT /applications/{id}/status`: uno tra gli stati dello spec §8.5 (`inviata`, `risposta`, `colloquio`,
    `offerta`, `rifiutata`, `ritirata`). Imposta `status_manual=True` e aggiunge un evento «stato
    modificato a mano».

- [ ] **Step 1:** Scrivere i test:
  - `test_italian_fixtures_classified` (almeno 90% senza AI e il resto via FakeProvider);
  - `test_two_applications_same_company_not_guessed` (Review Focus 3);
  - `test_newsletter_and_auto_ack_no_change`;
  - `test_manual_status_not_downgraded`;
  - `test_body_not_stored`;
  - `test_manual_status_endpoint_and_ownership`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce e la migrazione `0022_replies`, se servono campi
      (`Application.interview_at`, `status_manual`).
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS. Poi `scripts/quick.sh`.
- [ ] **Step 5:** Commit: `feat(mail): risposte delle aziende abbinate e classificate` e push.

### Task 9: Solleciti (follow-up)

**Files:**
- Create: `applications/followup.py`, `roles/copywriter/skills/sollecito.md`.
- Modify: `api/routes/applications.py`.
- Test: `backend/tests/applications/test_followup.py`.

**Interfaces:**
- Produces:
  - `due_followups(session, now) -> list[Application]`: stato «inviata», nessuna risposta, nessun
    sollecito, `sent_at` più vecchio di `followup_days`.
  - `draft_followup(session, profile, app) -> str`: Copywriter con la skill `sollecito`; verifica di
    fedeltà; testo salvato in `Application.followup_draft`.
  - `POST /applications/{id}/followup/send`:
    - invio con un clic tramite `mailer`, solo sul canale email e solo se c'è una bozza;
    - `followup_sent_at` salvato in modo atomico (claim come `_claim`);
    - al secondo clic risponde 409.
  - Task periodico giornaliero che prepara le bozze, senza mai inviarle.

- [ ] **Step 1:** Scrivere i test:
  - `test_due_after_configured_days`;
  - `test_never_after_reply_or_rejection`;
  - `test_send_once_409_on_second` (Review Focus 4);
  - `test_draft_only_never_auto_sent`;
  - `test_form_channel_followup_manual_only`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce e la migrazione `0023_followup` (`followup_draft`, `followup_sent_at`).
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS. Poi `scripts/quick.sh`.
- [ ] **Step 5:** Commit: `feat(applications): solleciti proposti e inviati con un clic` e push.

### Task 10: Evento calendario del colloquio (.ics)

**Files:**
- Create: `applications/ics.py`.
- Modify: `api/routes/applications.py`.
- Test: `backend/tests/applications/test_ics.py`; `icalendar` solo come dipendenza di test (`uv add --dev icalendar`).

**Interfaces:**
- Produces:
  - `interview_ics(app_id, title, start: datetime, minutes=60, location=None, description=None) -> str`,
    scritto a mano secondo RFC 5545:
    - `VCALENDAR`/`VEVENT`, con `UID=<app_id>@searchjob`;
    - `DTSTART` e `DTEND` con `TZID=Europe/Rome`, più un blocco `VTIMEZONE` minimo;
    - escaping di `,;\` e degli a capo;
    - righe piegate a 75 ottetti;
    - `CRLF`.
  - `PUT /applications/{id}/interview` (`interview_at`, `location`) per correggere a mano.
  - `GET /applications/{id}/interview.ics`, con `Content-Disposition` RFC 5987.

- [ ] **Step 1:** Scrivere i test:
  - `test_ics_parses_with_icalendar`;
  - `test_escaping_and_folding` (titolo con accenti e virgole, lungo 200 caratteri);
  - `test_rome_timezone`;
  - `test_ics_404_without_interview`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS. Poi `scripts/check.sh`, prova reale via API (email `.eml` finte
      in una casella IMAP locale finta o via `fetch_messages` sostituita; sollecito; `.ics`) e revisione leggera.
- [ ] **Step 5:** Commit: `feat(applications): evento .ics del colloquio`. PR della Milestone C, unita quando è
      verde. Aggiornare la retrospettiva.

---

## Milestone D — Colloquio, riepilogo, notifiche e chiusura (Task 11–14)

### Task 11: Scheda di preparazione al colloquio

**Files:**
- Create: `roles/coach_colloquio/{role.yaml,system.md}`, basato su `third_party/career-ops/modes/it/interview/{plan,practice}.md`;
  `applications/interview.py`.
- Modify: `api/routes/applications.py`.
- Test: `backend/tests/applications/test_interview_prep.py`.

**Interfaces:**
- Produces:
  - Output del ruolo, che usa solo i dati di annuncio e scheda:
    - `{"azienda": {"cosa_fa": str|null, "fonte": "annuncio"}, "domande": [{"domanda","perche","traccia"}] (≤ 12),
      "punti_forti": [str] (≤ 6), "lacune": [str] (≤ 6)}`;
    - `azienda.cosa_fa` è null se l'annuncio non lo dice.
  - `prepare_interview(session, profile, app) -> InterviewPrep`. Tabella `InterviewPrep(application_id PK, data JSON, created_at)`,
    migrazione `0024`.
  - Le tracce di risposta passano `check_fidelity` con la scheda; le tracce non fedeli vengono tolte, non
    corrette.
  - API:
    - `POST /applications/{id}/interview/prep` → Task;
    - `GET /applications/{id}/interview/prep`.

- [ ] **Step 1:** Scrivere i test:
  - `test_prep_uses_only_posting_and_sheet`: una traccia inventata viene tolta;
  - `test_prep_generated_once_and_regenerable`;
  - `test_empty_sheet_no_crash`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce e la migrazione `0024_interview_prep`.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS.
- [ ] **Step 5:** Commit: `feat(applications): scheda di preparazione al colloquio` e push.

### Task 12: Notifiche e riepilogo settimanale

**Files:**
- Create: `notifications/{models.py,service.py}`, `applications/summary.py`, `api/routes/notifications.py`.
- Modify: `jobs/search.py`, `mail/replies.py`, `applications/followup.py`.
- Test: `backend/tests/notifications/test_notifications.py`.

**Interfaces:**
- Produces:
  - Tabella `Notification(id, profile_id, kind, title, body, link, read: bool, created_at)`, migrazione `0025`.
    Valori di `kind`: `sopra_soglia`, `risposta`, `colloquio`, `sollecito`, `serve_intervento`,
    `riepilogo`.
  - `notify(session, profile_id, kind, title, body=None, link=None) -> Notification`: niente doppioni con
    stesso `kind` + `link` nelle ultime 24 ore. Si chiama:
    - dopo la ricerca, per gli annunci sopra soglia (se `notify_above_threshold`);
    - dalle risposte;
    - dalle bozze di sollecito;
    - da «Serve intervento».
  - `weekly_summary(session, profile, since) -> dict`: annunci trovati e sopra soglia, candidature inviate,
    risposte, colloqui, prossimi passi. Task periodico il lunedì: notifica `riepilogo` ed email
    all'indirizzo delle candidature solo se `weekly_summary_email`.
  - API:
    - `GET /profiles/{id}/notifications?unread=true`;
    - `POST /notifications/{id}/read`;
    - `POST /profiles/{id}/notifications/read-all`.

- [ ] **Step 1:** Scrivere i test:
  - `test_above_threshold_notified_once`;
  - `test_summary_counts`;
  - `test_summary_email_only_when_enabled` (FakeMailer);
  - `test_notifications_ownership`;
  - `test_empty_profile_summary_no_crash`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare le interfacce e la migrazione `0025_notifications`.
- [ ] **Step 4:** Rieseguire i test. Atteso: PASS. Poi `scripts/quick.sh`.
- [ ] **Step 5:** Commit: `feat(notifications): notifiche in app e riepilogo settimanale` e push.

### Task 13: Interfaccia (un unico passaggio)

**Files:**
- Create: `components/Applications/{ApplicationDetail,InterviewPrep,FollowupCard}.tsx`,
  `components/Notifications/Bell.tsx`, `components/Settings/SearchApplySection.tsx`.
- Modify:
  - `routes/_layout/candidature.tsx`;
  - `routes/_layout.tsx` (campanella);
  - `routes/_layout/settings.tsx` (scheda «Ricerca e candidature»);
  - `components/Jobs/{SearchSummary,SourcesPanel}.tsx`: polling mentre la ricerca è in corso; modulo
    delle chiavi solo per l'amministratore (`useAuth().user.is_superuser`).
- Test: `frontend/tests/applications.spec.ts`, con le API simulate.

**Interfaces:**
- Consumes: le API dei Task 3 e 7–12. Il client si rigenera una sola volta all'inizio del task.
- Produces:
  - Candidature:
    - stati con colori;
    - dettaglio con registro e screenshot;
    - «Conferma invio» per lo stato `pronta`;
    - «Invia sollecito» con la bozza modificabile;
    - «Scarica .ics» e modifica di data e luogo del colloquio;
    - scheda colloquio;
    - stato modificabile a mano.
  - Campanella con le notifiche non lette.
  - Impostazioni:
    - soglia, frequenze, giorni del follow-up, limiti (disattivati di default);
    - portali, con l'avviso sui termini d'uso;
    - riepilogo via email.

- [ ] **Step 1:** Scrivere i test E2E:
  - `conferma invio form pronto`;
  - `invia sollecito una volta`;
  - `scarica ics`;
  - `notifiche lette`;
  - `impostazioni salvate`;
  - `ricerca in corso si aggiorna`.
- [ ] **Step 2:** Eseguire i test. Atteso: FAIL.
- [ ] **Step 3:** Implementare i componenti.
- [ ] **Step 4:** Eseguire `scripts/check.sh` (un solo giro). Atteso: tutto verde.
- [ ] **Step 5:** Commit: `feat(ui): candidature avanzate, notifiche e impostazioni` e push.

### Task 14: Chiusura della fase

- [ ] **Step 1:** Aggiornare `docs/avvio.md`:
  - form (cosa fa e quando si ferma);
  - cartella delle risposte;
  - solleciti;
  - `.ics`;
  - notifiche.

  Aggiornare anche README e la retrospettiva `docs/ottimizzazione/fase-3.md`, e aggiungere i nuovi
  errori a `errori.md`.
- [ ] **Step 2:** Eseguire `scripts/check.sh` e la prova reale via API dell'intero flusso: ricerca → candidatura
      via form sul finto ATS locale → risposta `.eml` finta → colloquio → `.ics` → riepilogo.
- [ ] **Step 3:** Revisione finale indipendente dell'intero branch, poi un solo passaggio di correzione con test
      RED→GREEN. I problemi minori vanno annotati per la Fase 4.
- [ ] **Step 4:** Commit, push e PR della Milestone D, unita quando è verde.
