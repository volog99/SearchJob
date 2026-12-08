# Invio automatico avanzato delle candidature — spec (07/12/2026)

Stato: **approvata**. Approvata dal capo il 07/12/2026 (scelte del §12: 1C, 2A, 3A, 4A). Richiesta del capo e decisioni
tecniche di Carlo del 07/12/2026; revisione del riuso (copia da Skyvern e ApplyPilot) e del critico dello stesso giorno.
Seconda revisione del critico (voto 7) applicata il 07/12/2026; terza (voto 7) applicata lo stesso giorno.
Riuso e prove: `docs/riuso/2026-12-07-ricerca-invio-automatico.md` («ricerca»). Spec collegate: principale §8
(8.1–8.5), `2026-12-05-ridisegno-variante-f.md` §5.0 (F20, F21, F22, F56, E11).

## 1. Scopo
La catena intera, senza intervento del capo:
1. SearchJob trova le fonti da sé, oppure le aggiunge il capo;
2. analizza gli annunci;
3. esporta i risultati;
4. invia in automatico le candidature agli annunci migliori e più pertinenti.

Il capo vuole un invio «perfetto e a livello avanzato». In «Da solo» la candidatura parte subito, senza finestra per
annullare: questa decisione del 07/12 **sostituisce F22** (10 minuti di Annulla) per la modalità «Da solo». Il clic su
«Candidatura veloce» resta com'è (§8.1: anteprima e «Conferma»).
SearchJob compila qualunque modulo: schede, popup, percorsi a più pagine, iframe. Impara ogni sito una volta sola e lo
reimpara solo quando cambiano la grafica o la disposizione delle scritte.

**Principio (Carlo, 07/12).** Un flusso deterministico, con l'LLM solo dove serve giudizio. Niente agente libero che
«clicca ovunque»: i prodotti commerciali falliscono proprio lì (ricerca §2). Si costruisce sopra il codice che c'è
(`applications/forms/`, `quick_apply`, `auto_apply` della PR #212, `followup`, `insights/experiments`) e si **copia**
da Skyvern e ApplyPilot (§10). Nessuna dipendenza nuova.

**Cosa non promette (onestà).** Nessuno strumento compila il 100% dei moduli: CAPTCHA, accesso con account e verifiche
via email passano al capo. Il vantaggio non sta nel volume: i dati dicono che vincono **meno candidature e migliori**
(Huntr Q1 2026: 9,25% di colloqui con 11–20 candidature, 2,58% oltre 100; ricerca §3).

**Regola che vince su tutte: mai due invii.** Dopo il clic finale, o dopo il primo «Avanti» superato su un sito non
verificato (§4.3: `commits_on_advance` vale `True` di serie), non si reimpara, non si riprova, non si riesegue da
capo e non si rimanda per il ritmo. Se l'esito non è chiaro, la candidatura va in **«esito
incerto»** e si chiede al capo (§4.6).

## 2. Cosa esiste e cosa manca
Percorsi in `backend/searchjob/`, verificati con grep il 07/12/2026 su `main` (75966ad3) e sulla PR #212
(`r10-impostazioni`). Le righe che citano `send_due`, `_mark` e `ID_STOP` vanno ricontrollate dopo l'unione di #212.

| Anello | Esiste | Manca |
|---|---|---|
| Fonti, analisi, punteggio | `jobs/find_sources.py`, `jobs/recipe_learn.py` (ricette di **lettura**), `jobs/score.py`, `jobs/vote.py:20` `min_score_for_vote`, `jobs/scam.py`, `jobs/freshness.py` | Priorità agli annunci freschi nella coda |
| Esportazione | `jobs/export.py:50` `export_jobs` (annunci, xlsx/csv) | Esportazione delle **candidature** con gli esiti |
| CV e lettera | `cv/tailor.py`, `applications/letter.py:19` `write_letter` (con `check_fidelity`, r.29), A/B in `insights/experiments.py` | Provenienza delle affermazioni; giudizio di forza; A/B nel ramo modulo (`forms/run.py:166` chiama `write_letter` senza `variante`) |
| Risposte | `profiles/answers.py:34` `find_answer`, `:45` `add_pending_question`, campo `origin` (r.23); `letter.py:37` `answer_questions` (solo banca) | Provenienza fino al campo del profilo; alias confermati; risposte aperte con fedeltà |
| «Da solo» | `settings/models.py:26-28` (`auto_apply`, tetto 3, voto 8); PR #212 `auto_apply.py:66` `send_due` (prepara con `quick_apply`, invia con `send_preview`, r.102), `ID_STOP` r.35 | Cancello in due tempi; canale; ritmo per sito; claim atomico; invio nelle ore permesse |
| Email | `quick_apply.py:285` `deliver_email` (segno `invio_in_corso`, r.289) | Email al referente; errori SMTP dopo il DATA (oggi il segno si cancella a ogni eccezione, r.294-296) |
| Modulo web | `forms/run.py:224` `run_form`, `:192` `open_and_fill`, `forms/agent.py:82` `fill_form`, `forms/fields.py:131` `plan_fill`, `forms/snapshot.py:50` `read_fields` (`aria_snapshot(mode="ai")`) | **Ricetta per sito**, impronta e deriva, widget difficili, controllo dei valori prima del clic |
| Esito | `forms/agent.py:13` `CONFIRMED`, `mail/replies.py:35` (categoria `conferma`) | Tre segnali; campo `outcome`; «esito incerto» |
| CAPTCHA | `forms/agent.py:26` `_blocker` (reCAPTCHA, hCaptcha, testo, password) | Turnstile, «Just a moment», reCAPTCHA v3, falsi positivi dei badge passivi |
| Doppioni ed esclusioni | `jobs/dedup.py` (`canonical_key`, `simhash`), `companies/exclusions.py:65` `excluded` (attesa solo per le spontanee) | Attesa per azienda sugli annunci, con le candidature in corso |
| Portali vietati | `jobs/limits.py:177` `blocked_portals` (`jobs/data/blocked_portals.yaml`) | SSO e ATS «solo a mano» (da ApplyPilot, §10) |
| Limiti di serie | `daily_apply_cap`, `min_apply_score` valgono `None` (F21, `settings/models.py:23-24`) | Valori di serie (§6.3) |

## 3. Flusso completo
```
ricerca (manuale o pianificata) ─► punteggio e voto ─► esportazione (se accesa)
        ▼ dopo ogni ricerca (auto_apply.schedule) e ogni ora nelle ore permesse (periodico)
coda: voto ≥ minimo, non scartati, non già candidati; prima le ultime 48 ore, poi il voto
        │ claim atomico azienda + host (§6.1) · tetto del giorno · ritmo per sito · spesa AI
        ▼
quick_apply (sempre ramo anteprima in «Da solo») ─► CV + lettera (A/B) + risposte dalla banca
        ▼
gate.pre (§6.1): vivo · truffa · esclusa · claim/attesa · identità · fedeltà · selezionatore
        │ no ─► «Serve intervento» + notifica (nulla parte)
        ▼ sì
canale (§4.2): modulo indicato dall'annuncio ─► replay della ricetta (§5)
               email indicata o referente ─────► SMTP ─► esito
     replay: impronta uguale → senza LLM · 1 elemento diverso → riparazione locale
             altrimenti → mappatore_campi (solo prima di compilare il passo)
             CAPTCHA / accesso / domanda senza risposta ─► passa al capo
        ▼ before_submit(filled)
gate.final (§6.1) sui valori compilati ─► no: «Serve intervento», nessun clic
        ▼ clic finale (segno invio_in_corso = chiave di idempotenza)
esito a 3 segnali (§4.6) ─► confermata · in_attesa (30 min) · incerto (chiede al capo)
        ▼
registro + notifica ─► risposte (IMAP) ─► sollecito unico (solo email, dopo il cancello) ─► apprendimento (§7)
```

## 4. Componenti e contratti
Interfacce piccole e tipizzate; gli altri moduli usano solo quelle. I nomi sono proposte che il piano fissa.

### 4.1 Coda di invio (`applications/auto_apply.py`, esteso)
`send_due(session, profile) -> list[Application]` resta l'ingresso ed è **idempotente sui dati**: un annuncio già
segnato (`_mark`, evento `preparata_da_solo`) o già preso dal claim (§6.1) non si ritratta, anche se il task riparte
dopo un timeout (`core/tasks.py:22` `MAX_ATTEMPTS=3`) o gira in due processi (il `_lock` di #212 vale solo nel
processo). Limiti da un solo punto: `limits_for(session) -> SendLimits(min_vote, daily_cap, per_site_gap_min,
company_wait_days, hours)`.
- In «Da solo» `quick_apply` prende sempre il ramo dell'anteprima (`form_run.form_preview`), qualunque sia
  `apply_mode`: oggi `apply_mode="approvazione"` avvia `start_form_application(submit=False)` (`quick_apply.py:205-206`)
  e la candidatura non partirebbe mai. Test dedicato.
- Ore permesse: un periodico (`core/tasks.py:363` `register_periodic`) chiama `send_due` ogni ora nei giorni feriali
  tra le 8 e le 19; così le ricerche della notte o del fine settimana partono il mattino dopo.
- Il task `application.form` ha **un solo tentativo**: se riparte e trova `invio_in_corso` (`forms/run.py:217`
  `_submit_started`), si ferma con «esito incerto».

### 4.2 Canale (`applications/channel.py`, nuovo)
`choose_channel(posting, contacts: list[JobContact]) -> Channel`, con
`Channel = Literal["modulo", "email_annuncio", "email_referente", "a_mano"]`.
- **Il canale indicato dall'annuncio vince:** modulo ATS → modulo; email → email dell'annuncio.
- Il referente si usa solo se l'annuncio non indica un canale o indica l'email, e solo con un legame esplicito
  email↔persona. Oggi `JobContact` ha `email` e `person` in righe separate (`jobs/models.py:122-129`): il legame si
  aggiunge con un campo `person_email`.
- «A mano»: portale spento, SSO, ATS con account (scelta 3A).
- Le API ATS di invio chiedono la chiave **dell'azienda**: per un candidato non esistono (ricerca §1).
- Il messaggio al referente (meno di 100 parole, lettera allegata) lo scrive il Copywriter via `run_role`
  (pseudonimizzato, senza `JobContact`) e passa da fedeltà e `gate.pre`.

### 4.3 Ricetta del modulo (`applications/forms/recipe.py`, tabelle `FormRecipe` e `FormLearning`)
```python
class Locator(BaseModel):            # in ordine di preferenza
    by: Literal["role", "label", "text", "css"]
    value: str
class FieldRule(BaseModel):
    canonical: str                   # nome, email, cv, lettera… oppure domanda (risolta da resolve, §4.5)
    role: str; name: str; kind: str; required: bool
    options: list[str] = []
    locators: list[Locator]
    frame: list[str] = []            # percorso degli iframe
    mapped_by: Literal["regole", "banca", "llm"]
class RecipeStep(BaseModel):
    fields: list[FieldRule]
    advance: Locator; end_signal: str
    fp_strict: str; fp_seq: list[str]      # §5
    commits_on_advance: bool = True        # prudente: questo «Avanti» può già registrare la candidatura
    submit_request: str | None = None      # modello dell'URL della richiesta d'invio (§4.6)
class FormRecipe(SQLModel, table=True):
    id: uuid.UUID                    # chiave primaria
    ats: str; tenant: str            # da detect_ats; tenant "" = ricetta di base dell'ATS
    version: int; previous_id: uuid.UUID | None
    steps: list[RecipeStep]          # sa_column=JSON
    ok_runs: int; status: Literal["nuova", "fidata", "da_reimparare"]
    updated_at: datetime; last_ok_at: datetime | None
    # vincolo unico (ats, tenant, version)
```
- `FormLearning` è la gemella di `jobs/site_learning.py`, che è legata a una fonte (`for_source`, r.73); la chiave
  qui è `(ats, tenant)`. Si riusano `add_event` (r.52) e `clean_text` (r.47).
- **Stati.** `nuova`: un campo con `mapped_by="llm"` chiede conferma una volta (scelta 1C). `fidata`, dopo 2 esiti
  `confermata`: parte senza conferma. Un fallimento la porta a `da_reimparare`.
- Nella ricetta **non entra mai un valore**, e i riferimenti `[ref=eN]` non si salvano.
- **`commits_on_advance`.** Vale `True` di serie, su ogni passo di una ricetta `nuova` o non verificata: ogni «Avanti»
  superato può aver registrato la candidatura sull'ATS. Diventa `False` per un passo solo se la ricetta lo dimostra, con
  tutti questi segnali nello stesso passo, in **due corse consecutive** chiuse `confermata`:
  1. dopo quell'«Avanti» nessuna richiesta POST/PUT/PATCH verso il dominio registrabile del modulo o dell'ATS ha avuto
     stato 2xx/3xx con corpo non vuoto (analytics esclusi); il registro delle richieste è lo stesso del segnale
     «richiesta» del §4.6;
  2. nessuna email di conferma dell'azienda è arrivata prima del clic finale;
  3. la richiesta d'invio (`submit_request`) è stata vista solo al clic finale.
  Torna `True` a ogni deriva: impronta cambiata, versione nuova, stato `da_reimparare`, un solo segnale mancato in una
  corsa.

### 4.4 Esecutore (`forms/replay.py`, nuovo; widget in `forms/widgets.py`, deriva in `forms/drift.py`)
```python
replay(page, recipe, values, files, *, before_submit) -> ReplayResult(
    submitted: bool, step: int, reason: str | None, evidence: Evidence | None, screenshots, filled)
```
- Lo stato finale lo dà solo `verdict` (§4.6).
- Per ogni campo si provano i localizzatori in ordine, dentro il `frame_locator` salvato. Niente XPath: non attraversa
  lo shadow DOM.
- Restano il limite di passi e i 300 s di `fill_form` (`forms/agent.py:82-83`).
- Reimparare **non** avviene dentro questo tempo: il tentativo si ferma, si reimpara fuori dal flusso e si riesegue da
  capo. Si fa solo se nessun passo con `commits_on_advance=True` è stato superato (nessun `percorso_avviato`). Il segno `percorso_avviato` (evento della candidatura, come `invio_in_corso`) si scrive quando si supera un passo con
  `commits_on_advance=True`, che
  `_submit_started` (`forms/run.py:217-221`) legge insieme a `invio_in_corso`: da lì non c'è mai una riesecuzione da
  capo né un rinvio per il ritmo. Se un passo successivo fallisce, l'esito è `incerto` e si chiede al capo.
  Il ritmo per host si controlla in `run_form` **prima** di aprire il browser (§6.3), non dopo.
- Prima di ogni «Avanti» con `commits_on_advance=True` (e di ogni «Avanti» di `fill_form`, che non ha ricetta) si
  chiama `gate.final` sui campi compilati fin lì (`before_advance(filled)`), **senza** scrivere `invio_in_corso`: se
  dice no ci si ferma senza clic (revisione di I4b).
- `before_submit(filled) -> str | None` sostituisce la funzione senza argomenti di oggi (`forms/run.py:241-243`; il
  cambio di firma si fa **solo in I1b**, I4b lo usa). Restituisce il motivo per non cliccare (§6.1 `gate.final`); se
  restituisce `None`, salva il segno `invio_in_corso`.

### 4.5 Banca delle risposte (`profiles/answers.py`, esteso)
`resolve(session, profile, question, kind, *, auto: bool) -> Resolved | Missing`, con
`Resolved(text, source: Literal["profilo", "banca", "alias", "lettera", "somiglianza"], ref: str)`; `somiglianza`
è la risposta di `find_answer` (clic manuale e codice non ancora migrato a `resolve`).
1. Campo del profilo (`forms/fields.py` `_profile_values`).
2. Banca con la formulazione **esatta** normalizzata.
3. Alias: una formulazione simile (affinità locale) che il capo ha confermato una volta. In «Da solo» una somiglianza
   non confermata vale `Missing`. L'attuale `find_answer` (`profiles/answers.py:34-42`) accetta una risposta per
   `SequenceMatcher` >= `SIMILARITY`: con `auto=True` **non si chiama più**; `resolve` usa solo `question_norm` uguale o
   un alias confermato. Per risposte sì/no, numeri e date valgono solo la formulazione esatta o un alias.
4. Solo per le domande aperte di motivazione: 2–3 frasi del Copywriter con i soli fatti della lettera già verificata,
   che superano la fedeltà (regole adattate da ApplyPilot, §10).

**Provenienza esatta in modalità automatica.** Con `auto=True` vale solo una risposta con `source` in `profilo`,
`banca` (formulazione esatta), `alias` (confermato) o `lettera` (che ha superato la fedeltà). Una risposta trovata per
sola somiglianza, o senza `ref`, vale `Missing`: ci si ferma e si chiede al capo. Test: banca con una domanda simile ma
non uguale → `Missing`, nessun invio.

Quando manca la risposta (`Missing`):
- l'invio si ferma: `add_pending_question` e una notifica;
- la risposta del capo si ricorda;
- i campi sensibili vanno sempre al capo, oppure si sceglie «preferisco non rispondere» se l'opzione esiste;
- la RAL attuale non si compila mai (D.Lgs. 96/2026, già in `plan_fill`).

### 4.6 Esito (`applications/forms/outcome.py`, nuovo)
`Evidence(page: bool, request: bool, email: bool | None)`;
`verdict(e) -> Literal["confermata", "in_attesa", "incerto"]`.

**Segnali.**
- **Pagina:** testo nuovo che corrisponde a `CONFIRMED`, oppure URL con `thank|success|grazie|confirm`.
- **Richiesta:** la prima POST/PUT dopo il clic verso lo stesso dominio registrabile del modulo o dell'ATS, entro
  15 s, con stato 2xx/3xx e senza `errors` nel JSON. Il modello dell'URL si salva in `submit_request`; gli analytics
  non contano.
- **Email:** conferma dell'azienda entro 30 minuti (`mail/replies.py`, categoria `conferma`).

**Verdetto.** Mai dal solo clic.
- Pagina **e** richiesta, oppure email: `confermata`.
- Un solo segnale: `in_attesa`. Un periodico la passa a `confermata` o a `incerto` dopo 30 minuti.
- Nessun segnale, oppure crash dopo il clic: `incerto`.

**Modello.** `Application.status="inviata"` e `sent_at` si impostano al clic: valgono per il tetto
(`quick_apply.py:184`) e per il ritmo. In più c'è un campo nuovo `outcome` (migrazione). `incerto` manda una
notifica e **blocca ogni nuovo invio automatico** di quella candidatura; decide il capo («È partita» / «Invia di
nuovo»).

**Email.** Il rifiuto SMTP prima del DATA torna indietro come oggi. Un timeout o una connessione persa dopo il DATA
tengono il segno `invio_in_corso` e danno `incerto`. Oggi `deliver_email` cancella il segno (`quick_apply.py:294-296`);
il messaggio `MAYBE_SENT` c'è già (r.96).

### 4.7 Selezionatore severo (ruolo nuovo `roles/selezionatore/`)
- Riceve annuncio, CV, lettera e risposte via `run_role`, pseudonimizzati.
- Uscita: `{voto: 1-10, debolezze: list[str], blocca: bool}`.
- Blocca sotto 7, oppure con una debolezza grave: lettera generica, requisito obbligatorio mancante non dichiarato,
  tono sbagliato.
- In `gate.pre`, al primo blocco il materiale si rifà **una volta** con le debolezze come istruzione; se blocca ancora,
  «Serve intervento». In `gate.final` **non si rifà nulla**: il modulo è già compilato e cambiare le risposte vorrebbe
  dire ricompilare; un blocco porta direttamente a `serve_intervento`.
- Prima del ruolo c'è un filtro senza token adattato da ApplyPilot (`validator.py`): frasi fatte e frasi che tradiscono
  l'AI, in italiano.
- Il ruolo ha il suo insieme di valutazione (`backend/tests/evals/selezionatore/`, come quello del revisore).
- Il revisore attuale non basta: controlla il profilo, non la candidatura.

### 4.8 Mappatore dei campi (ruolo nuovo `roles/mappatore_campi/`)
- Serve solo per reimparare un passo, e si chiama solo via `run_role`.
- Riceve l'elenco `(role, label, kind, required, options)` dello snapshot **prima** della compilazione, passato da
  `jobs/contacts.py:96` `strip_contacts`: nessun valore, nessun nome di referente.
- Restituisce `canonical` per ogni campo; i campi non collegati restano domande (§4.5).
- Prima il modello locale, poi il cloud.
- Prompt adattato da Skyvern `batch-form-fill-plan.j2` e `dynamic_field_map`: una chiamata con tutti i campi del passo.

## 5. Ricette e deriva
**Chiave.** `(ats, tenant)` da `detect_ats` (`jobs/sources/ats/detect.py:47`).
- Per Greenhouse e Lever l'host è comune a tutte le aziende: l'azienda è il tenant. Per i siti senza ATS il tenant è
  l'host.
- Una ricetta di base per ATS (`tenant=""`) dà i localizzatori dei campi standard (nome, email, CV…). Così un'azienda
  nuova dello stesso ATS chiede il mappatore solo per i campi che la base non conosce.
- Le domande personalizzate si risolvono sempre con `resolve`, dal testo della domanda, e non chiedono il mappatore.

**Impronta del passo.** Si prende sullo snapshot **prima** di compilare il passo, con i nomi normalizzati e senza
valori (test: due profili finti diversi danno la stessa impronta).
- `fp_seq` è la sequenza, in ordine di documento, di `(ruolo, nome normalizzato, tipo, obbligatorio)` di campi e
  pulsanti. `fp_strict` è il suo hash (idea e codice di `structural_identity` di Skyvern, §10). Il CSS e i colori non
  entrano.
- **Metrica.** «1 elemento diverso» = l'insieme degli elementi differisce di al più 1 (uno aggiunto, tolto o
  rinominato), **oppure** l'insieme è uguale e un solo elemento è fuori posto (nella distanza di modifica sulla sequenza
  uno spostamento vale 2, quindi non si usa quella).
- **Impronta uguale:** riesecuzione senza LLM.
- **Al più 1 elemento diverso** e **nessun obbligatorio nuovo:** riparazione
  locale senza LLM. Si ritrova ogni campo per ruolo e nome simile (come `jobs/recipe_repair.py`) e si riscrivono i
  localizzatori.
- **Altrimenti:** si reimpara il passo con il mappatore.

Esempi su un passo di 6 elementi:
- classe CSS cambiata → impronta uguale;
- «Telefono» spostato sotto «Email» → 1 elemento diverso, riparazione;
- un facoltativo «Sito web» in più → 1 diverso, riparazione;
- un obbligatorio «Patente» in più → reimparare;
- due etichette rinominate → reimparare.

**Reimparare.** Si reimpara solo **prima del clic finale**. Lo fanno partire l'impronta cambiata oppure un passo
fallito:
- campo non trovato dopo tutti i localizzatori;
- errore di validazione del sito;
- «Avanti» assente;
- segnale di fine passo mancato.

**Dopo** `before_submit`, o dopo un «Avanti» con `commits_on_advance=True` (di serie su un sito nuovo, §4.3), non si
reimpara, non si riclicca, non si riesegue da capo: c'è solo `verdict` (`incerto` se qualcosa fallisce).
Test: errore di validazione dopo l'invio → nessun secondo clic; pagina finta «salva al primo Avanti», passo 2 che
fallisce → nessuna seconda esecuzione e `incerto`.
Si salva la versione nuova (`previous_id`) e la ricetta torna `nuova`. Il blocco «pagina ferma» (stessa firma dei
campi dopo «Avanti») viene da `fill_multipage_form` di Skyvern.

**Widget** (`forms/widgets.py`; ognuno con una pagina finta):
- `<select>`: `select_option`, con l'opzione scelta da `fuzzy_matcher.match_option` (Skyvern) al posto di
  `forms/fields.py:96` `_pick`; poi rilettura del valore.
- Combobox (React-Select e simili): apri, scrivi, scegli `role=option`, rileggi (da `fill_autocomplete` di Skyvern).
- Date:
  - `input[type=date]` → `YYYY-MM-DD`;
  - con segnaposto → quel formato;
  - senza → il formato della lingua della pagina, poi rilettura;
  - se il widget blocca la scrittura, passa al capo.
- File: `set_input_files`, oppure `expect_file_chooser` se l'input è nascosto. Il caricamento si verifica dal nome nello
  snapshot. La lettera si allega solo se il modulo la chiede.
- Iframe: `frame_locator`. Popup: `context.expect_page`.
- Campi trappola nascosti («leave blank»): si saltano.
- Campi che l'ATS precompila dopo il caricamento del CV: si ricontrollano sul profilo (regole di ApplyPilot).

## 6. Controlli
### 6.1 Cancello in due tempi (`applications/gate.py`, nuovo)
`pre(session, profile, app, shown) -> GateVerdict(ok, reasons)` è chiamato da `send_due` prima di `send_preview`.
1. Annuncio vivo (`quick_apply.py:44` `link_alive`). È debole: un 403/429 conta come vivo. Per i moduli il controllo
   vero è l'apertura della pagina in `replay`.
2. Sospetto di truffa: in «Da solo» blocca sempre.
3. Azienda esclusa (`companies/exclusions.py:65` `excluded`).
4. **Claim atomico.** Una riga `SendClaim(company_norm, host, application_id, created_at, active)` si scrive con
   `BEGIN IMMEDIATE` (SQLite, `core/db.py:8`): il controllo e l'inserimento stanno nella stessa transazione, quindi due
   processi non passano insieme. In più un indice unico parziale su `company_norm` dove `active=1`; `active` si azzera
   alla scadenza della finestra (la finestra nel tempo non si scrive come vincolo SQL).
   - Contano come occupate anche le candidature in `preparazione`, `in_compilazione`, anteprima, `in_attesa` e
     `incerto` degli ultimi `company_wait_days` giorni (di serie 30), su qualunque portale.
   - Il doppione tra portali si riconosce con `dedup.simhash` su azienda e titolo.
   - Test: due annunci della stessa azienda nello stesso giro → un solo invio.
5. Documento d'identità richiesto o allegato: blocca sempre, con un test per ogni percorso (email, modulo, riprova).
6. Fedeltà con la provenienza (§6.5) su CV, lettera e risposte già note.
7. Selezionatore severo (§4.7): per ultimo, perché costa token.

`final(session, app, filled: list[Filled]) -> str | None`, con `Filled(canonical, text, source: Literal["profilo",
"banca", "alias", "lettera", "somiglianza"], file: bool)`, è chiamato da `before_submit` subito prima del clic.
- Controlla fedeltà e selezionatore sulle **risposte compilate nel modulo**: nascono durante la compilazione, nel thread
  `interactive` (`forms/run.py:290`). Non controlla il ritmo (già controllato prima di aprire il browser, §6.3) e non
  rifà nulla (§4.7).
- **Privacy: al cloud solo valori pseudonimizzati.** `pseudonymize` copre solo i valori noti del profilo (nome,
  cognome, email, telefono, indirizzo esatto: `ai/runner.py:358-383`) e i modelli con etichetta o formato
  (`privacy/recognizers.py:171-181`: IBAN, CF, email, telefoni, documenti, «nato il …», «data di nascita:», via e numero,
  nomi con etichetta). **Non copre (oggi, in `main`)** una data di nascita nuda («15/03/1990»), un URL di LinkedIn o del profilo,
  la città sola, la RAL desiderata, il preavviso, codici (CAP, matricola, codice fiscale anche con cifra di controllo errata): lo chiude I0, con un modello nuovo in `privacy/recognizers.py` per il codice fiscale (16 caratteri nella forma, controllo non richiesto) e per la matricola con etichetta («matricola:», «n. matricola»).
  **I0 estende `known_values`** (§11) e i modelli di `privacy/recognizers.py` (codice fiscale per forma, matricola con etichetta; test: «RSSMRA80A01H501X» con cifra errata e «matricola: AB12345» in una risposta della banca non arrivano al provider finto) con `basics.birthDate` (ISO, `gg/mm/aaaa`, `gg-mm-aaaa`, `gg.mm.aaaa`), URL di LinkedIn e dei profili, città, CAP,
  indirizzo e telefono del profilo: da I0 `pseudonymize` li maschera in ogni payload al cloud, CV compreso.
  Per i valori compilati nel modulo resta il confronto locale qui sotto. Perciò i campi con `source="profilo"` e i campi
  che quei modelli non coprono **non vanno mai al selezionatore né alla fedeltà**: si confrontano **in locale e in modo deterministico** con il valore del profilo (normalizzato), e
  all'LLM arriva solo un segnaposto tipizzato: `<DATA_NASCITA:ok>`, `<URL_PROFILO:ok>`, `<TELEFONO:ok>`,
  `<INDIRIZZO:ok>`, `<CODICE:ok>`, oppure `...:diverso` (e allora `final` blocca da sé, senza chiamare l'LLM). I file non
  vanno mai. Al selezionatore arrivano in testo solo le risposte di testo libero con `source` in `banca`, `alias`,
  `lettera`, **dopo un filtro locale per tipo** (date nude, URL, importi, CAP, città del profilo da `known_values`) che mette i segnaposto tipizzati sopra
  (es. «RAL 35.000, disponibile dal 15/03/2027, abito a Lecco» diventa «RAL <IMPORTO>, disponibile dal <DATA>, abito a
  <CITTA>»), e poi da `run_role` (pseudonimizzate: `ai/runner.py:533,540`). `find_pii`
  (`privacy/recognizers.py:171-188`) da solo non basta.
- Test (I1b): la frase di esempio con RAL, data e città e `source="banca"` → nessun valore nel prompt.
- Test: profilo finto con data di nascita nuda, URL LinkedIn, telefono, indirizzo e un codice → nessuno di questi
  valori compare nel prompt del provider finto (cloud e locale), compaiono i segnaposto; valore diverso dal profilo →
  blocco senza chiamata all'LLM.
- `source="somiglianza"`: in `gate.final` con `auto=True` è un blocco (`serve_intervento`); nel clic manuale si tratta come
  testo libero (filtro locale qui sopra, poi `run_role`).
- Se dice di no: `serve_intervento`, nessun clic.

Il rilevamento di CAPTCHA, Turnstile e «Just a moment» resta in `_blocker` di `forms/agent.py`, esteso e non duplicato
qui.

### 6.2 CAPTCHA, accesso, verifiche
- **Rilevamento** in `_blocker`, con lo script di rilevamento di ApplyPilot (ordine hCaptcha → Turnstile → reCAPTCHA v3
  → v2). Il badge passivo di reCAPTCHA si ignora (`is_passive_recaptcha_badge` di Skyvern). **Solo rilevare.**
- **Ferma solo una sfida a vista** (scelta del 07/12/2026, revisione di I8): casella da spuntare o riquadro della sfida
  oltre 256 px². reCAPTCHA v3 e le versioni invisibili non fermano: si invia normalmente, senza nulla per alzare il
  punteggio; se il sito rifiuta o la conferma non arriva l'esito è `incerto`, si chiede al capo e non c'è mai un
  secondo tentativo automatico. `_blocker` si richiama subito dopo il clic su «Invia» (sfida aperta dal clic).
- **Azione:** la candidatura passa al capo con una notifica, e la finestra visibile **si riapre dall'inizio** con i campi
  già noti. Oggi `forms/run.py:258` chiude sempre il browser; conservare la sessione costerebbe una tappa in più.
- **Nessuno strumento di evasione:** niente CapSolver (la parte di ApplyPilot non si porta), stealth o impronte finte.
- Link di verifica via email: mai cliccati in automatico.

### 6.3 Limiti di serie
Chiudono F21.
- **«Da solo»:** voto minimo 8 e tetto di 3 al giorno, già presenti.
- **Clic manuale** (scelta 2A): `daily_apply_cap = 3` e `min_apply_score = min_score_for_vote(8)`. È sulla scala 0–100
  (`api/routes/app_settings.py:28`).
- **Ritmo per sito:** almeno 20 minuti tra due invii allo stesso host. Si registra alla messa in coda, nel claim, e si
  controlla in `run_form` **prima di aprire il browser**. Se non è rispettato, il task si rimanda con
  `tasks.submit(..., delay=...)` (`core/tasks.py:168`). A percorso iniziato (`percorso_avviato`, §4.4) non c'è più
  rinvio: `gate.final` non guarda il ritmo. Test: secondo modulo allo stesso host → rimandato prima di aprire il browser.
- Attesa per azienda (§6.1) e ore permesse (§4.1).
- **Portali:** LinkedIn e gli altri che vietano l'automazione restano spenti di serie, con l'etichetta del rischio. SSO
  (Google, Microsoft) e ATS con CAPTCHA fisso vanno «a mano»: l'elenco è adattato da `sites.yaml` di ApplyPilot, in
  `jobs/data/blocked_portals.yaml`.
- **Interruttore dell'invio automatico.** `auto_send_enabled()` nasce in **I1a**, la prima tappa che tocca l'invio, e
  **resta spento finché mancano i pezzi**: `applications/gate.py` tiene `REQUIRED_PIECES = {"gate_final", "provenance",
  "resolve_exact", "selector_on_filled", "outcome", "accensione"}`. Le tappe I1b (`gate_final`, `selector_on_filled`), I2
  (`provenance`), I7 (`resolve_exact`) e I8 (`outcome`) consegnano il codice del pezzo ma **non** lo registrano: lo
  registra solo **I11**, insieme a `accensione` e a tutti gli altri. `auto_send_enabled()` vale `True` solo se tutti i
  pezzi ci sono **e** il capo ha acceso «Da solo»; finché manca `accensione`, vale `False` anche con `auto_apply`
  acceso.
  - **Ogni percorso che invia da solo lo controlla fin dalla sua tappa:** `_send_due` in testa (`return []`, I1a: copre
    anche il ramo anteprima di «Da solo»); `choose_channel` per `email_referente` e `modulo` (I3); `replay` in `run_form`
    per «Da solo» (I4b); qualunque percorso nuovo. Prima di I11 nessuna tappa invia quindi in automatico: «Da solo»
    prima di I11 non invia e non prepara: `_send_due` esce subito con `[]`, la coda resta «pronte» e le anteprime restano quelle create dal flusso manuale. Gli invii **manuali** confermati dal capo (clic su
    «Candidatura veloce» e «Conferma») non passano dal flag e restano come oggi.
  - I11 è solo la tappa di **accensione**: registra tutti i pezzi, compreso `accensione`, toglie il messaggio «Invio automatico non ancora disponibile» (l'interruttore «Da solo» esiste già, `settings/models.py:26`) e aggiunge il test
    end-to-end con provider finti. Dipende da I1b, I2, I4b, I5, I6, I7, I8.
  - Messaggio (I1a): se il capo accende «Da solo» mentre `auto_send_enabled()` è `False`, Impostazioni mostra «Invio automatico non ancora disponibile» e le candidature restano in «pronte». Test in I1a: flag spento con `auto_apply=True` → il messaggio c'è e la coda è invariata; lo toglie I11.
  - Test in I1a: `auto_apply=True` e un pezzo mancante → `send_due` non chiama `send_preview`. Con il flag spento
    `choose_channel` non dà mai `modulo` né `email_referente` per l'invio automatico e `send_due` non chiama mai `replay`
    né `deliver_email` al referente; con un pezzo mancante il flag resta spento anche se il capo l'ha acceso; in
    modalità automatica `find_answer` non viene mai chiamata.
  - Test in I8 (e in ogni tappa che consegna un pezzo): dopo I8 e prima di I11, con `auto_apply=True` e tutti i pezzi
    tranne `accensione`, non parte nessun invio: `send_due` non chiama né `send_preview` né `replay`.

### 6.4 Privacy
| Dato | Percorso nel codice | Controllo |
|---|---|---|
| CV, lettera, testo libero delle risposte → selezionatore, Copywriter | `run_role` (`ai/runner.py:632`); mascherato se `policy.pseudonymize or not provider.is_local` (r.533), cioè **sempre al cloud**, in locale solo se la policy lo chiede | `_mask` → `pseudonymize` (r.398, 540). Copre i valori noti (r.358-383) e i modelli di `privacy/recognizers.py:171-181`. **Oggi non** una data di nascita nuda, URL di profilo, città, codici, né cittadinanza e albi: **I0** aggiunge il filtro unico `CLOUD_EXCLUDED_BASICS` in `run_role` prima di `_mask` (cittadinanza, albi, data di nascita, indirizzo e simili, a qualunque profondità) ed estende `known_values` e i modelli (codice fiscale per forma, matricola con etichetta, con test) (`basics.birthDate` in ISO, `gg/mm/aaaa`, `gg-mm-aaaa`, `gg.mm.aaaa`, `basics.url`, `basics.profiles[].url`, `location.city`, `postalCode`, indirizzo, telefono) con test: nessuno di questi valori del profilo finto arriva al provider finto. La RAL e il testo libero passano dal filtro locale per tipo (§6.1) |
| Valori compilati nel modulo → `gate.final` | oggi non esiste; nasce in I1b | **mai al cloud in chiaro**: confronto locale con il profilo e segnaposto tipizzato (§6.1); solo il testo libero con `source` banca/alias/lettera passa da `run_role`. Vero da I1b, con il test del §6.1 |
| Snapshot del passo → mappatore | oggi non esiste; nasce in I5, via `run_role` | struttura prima di compilare, passata da `strip_contacts` (`jobs/contacts.py:96`). Vero da I5, con il test: nessun valore del profilo finto nel prompt del provider finto |
| Contatti dell'annuncio | `JobContact` (`jobs/models.py:122-123`, docstring «mai al provider AI») | il messaggio al referente (§4.2) non li riceve; test in I3 |
| Documenti d'identità | `quick_apply.py:41,214` (`ID_REQUEST`), `forms/fields.py:18,135` (`identita`), PR #212 (non unita) `auto_apply.py:35,100` (`ID_STOP`) | mai allegati; test per percorso (§6.1 punto 5) |
| Schermate del modulo | `forms/run.py:266` `save_file(..., encrypted=True)` | cifrate |
| CV e lettera su disco | `forms/run.py:262-263` | cartella cancellata dopo l'uso |
| JSON della ricetta | `FormRecipe.steps` | test: nessun valore del profilo |
| Email dell'azienda (esito) → smistatore | `mail/replies.py:95` `run_role("smistatore", {oggetto, testo})`, quando le regole non bastano | **Oggi**: l'oggetto passa da `sanitize_external` (`privacy/sanitize.py:36`), il corpo (`text[:AI_TEXT]`) no; al cloud `run_role` pseudonimizza (r.533), ma firme e nomi dei selezionatori senza etichetta (dati di terzi) restano in chiaro e `strip_contacts` non è chiamato. **Non è «solo locale».** Diventa vero in **I0** (il bug c'è già in `main`): `sanitize_external` + `strip_contacts` (`jobs/contacts.py:96`) + `strip_people` (r.91) sul corpo, taglio del blocco firma dopo i saluti; test: email finta con la firma di un selezionatore → la firma non arriva nel prompt del provider finto |

**Informativa.**
- Nessuna formula di consenso nel CV.
- Al primo contatto, una riga in fondo all'email con il link all'informativa breve (art. 13 GDPR, art. 111-bis del
  Codice). Il testo di serie arriva in I3 e diventa modificabile in I10.
- Stato **«da confermare»**: le fonti sono secondarie (ricerca §3) e il testo di legge va verificato (scelta 4A).

### 6.5 Fedeltà con la provenienza (`cv/fidelity.py`, esteso)
`check_fidelity(master, candidate)` (`cv/fidelity.py:132`) restituisce violazioni, ma non collega le frasi ai fatti. Si
aggiunge `provenance(master, cited, ad) -> list[Provenance(sentence, ref | None, kind, missing)]`.
- Devono avere un'origine solo le **affermazioni fattuali**: ruoli, datori, date, titoli di studio, competenze, numeri.
- Le frasi di cortesia e di motivazione sono libere.
- Un'affermazione fattuale senza `ref` blocca.
- L'insieme dei fatti del profilo (competenze, aziende, scuole) si costruisce come `_build_skills_set` di ApplyPilot
  (§10).

**Riferimenti scritti dal ruolo (decisione tecnica di Carlo del 07/12/2026).** Perché: indovinare i fatti dal testo
italiano con regole (`cv/claims.py`, prima versione di I2) è stato bocciato due volte in revisione, con tre difetti
gravi: bloccava lettere normali, lasciava passare competenze inventate e datori inventati. Chi scrive sa da dove viene
ogni frase; verificare un riferimento è facile e sicuro, indovinarlo no. Quindi:
- il ruolo che scrive la lettera (Copywriter, payload `riferimenti`; le risposte aperte dalla tappa I7) riceve la
  scheda con un `id` per voce (`cv.with_ids`: `work[0]`, `skills[2]`, `basics.location`…) e scrive dopo ogni frase
  con un fatto l'`id` tra doppie quadre (`[[work[0]]]`; una voce di lavoro o studio più competenze, lingue, patenti
  con `+`). `write_letter` toglie i segni: il testo che parte è pulito, le frasi citate (`Cited(text, ref)`) restano
  nell'anteprima (`Preview.cited`). Al cloud vanno solo gli identificativi; i testi passano da `run_role` con
  `data=PERSONAL_TEXT` (pseudonimizzati);
- in locale `provenance` cerca nomi propri e sigle, numeri (anche in lettere) e date, ruoli e competenze del profilo
  e le parole chiave dell'annuncio (`AdWords.asks`, il requisito copiato) **solo nella voce citata**; senza
  riferimento sono fatti anche loro («mi occupavo di saldatura a filo» blocca). Azienda e fonte dell'annuncio e il
  nome dopo un titolo («Dott. Rossi») non sono fatti sul capo; titolo e città dell'annuncio sono liberi solo nelle
  frasi senza riferimento («mi candido come magazziniere»). Un segno `[[…]]` scritto male si toglie dal testo e la
  frase resta senza riferimento;
- le risposte della banca nate dalla scheda (`seed_from_sheet`: patenti, lingue, titolo, disponibilità) uniscono più
  voci: si verificano su tutta la scheda (`cv.WHOLE_SHEET`, mai scritto da un ruolo AI);
- una frase senza riferimento che contiene un fatto, o con un fatto che la voce citata non ha, ferma `gate.pre`
  (`fedelta`): `send_due` fa riscrivere la lettera una volta con le frasi da correggere, poi blocca in «Conferma».
  Un testo modificato a mano tiene i riferimenti solo nelle frasi non toccate (`cv.align`);
- profilo vuoto o voce mancante: il Copywriter scrive una lettera breve e generica senza fatti, che passa; un fatto
  con un riferimento a una voce che non c'è blocca con un messaggio chiaro, mai un errore;
- limiti noti, in locale non si riconoscono: una competenza scritta in minuscolo che non compare né nel profilo né
  nell'annuncio; in una frase senza riferimento, il titolo dell'annuncio dichiarato come esperienza («ho lavorato
  come saldatore»); un nome inventato in apertura di frase. Li vede il Selezionatore, che riceve profilo e lettera.

### 6.6 Aziende preferite (decisione del capo del 07/12/2026)
L'opposto delle aziende escluse. Per le aziende dell'elenco SearchJob prepara tutto (CV, lettera, risposte, controlli),
ma **l'invio aspetta la conferma del capo, anche in «Da solo»**.
- `preferred(session, profile, company) -> bool` in `companies/`, con lo stesso riconoscimento del nome di
  `excluded`. Un'azienda esclusa resta esclusa anche se è nell'elenco.
- `gate.pre` risponde «serve conferma»: la candidatura resta pronta con una notifica, non è un errore e non conta nel
  tetto del giorno finché non parte.
- Vale per ogni canale (modulo, email, referente, sollecito) e si ricontrolla subito prima dell'invio: un'azienda
  aggiunta dopo la preparazione non parte.
- Elenco vuoto: nulla cambia.
- Test: in «Da solo», con tutti i pezzi accesi, un'azienda preferita non parte mai senza conferma (per ogni canale).

## 7. Apprendimento
- **Esiti:** `mail/replies.py` dà colloquio, rifiuto, documenti, conferma. Si contano per fonte, fascia di voto, canale
  e variante.
- **Soglia e bersaglio** (scelta 2A): dopo almeno 30 esiti chiusi il voto minimo si sposta di 1, **sempre tra 7 e 9**.
  Il tetto resta **tra 1 e 5** al giorno. Ogni spostamento va nel registro con il motivo.
- **A/B:** `insights/experiments.py` c'è già. Si aggiungono le varianti del CV (una o due colonne) e la variante della
  lettera anche nel ramo modulo. Nessuna conclusione prima di 30 invii per variante, e l'interfaccia lo dice. Oggi
  `exp_min_n` vale 15 (`settings/models.py:71`): I9 porta il valore di serie a 30 (decisione del 07/12/2026) e,
  perché la riga già salvata in `app_settings` (riga unica, `id=1`) non cambia da sola, una migrazione lo porta da 15
  a 30 solo se è ancora 15; valuta anche `exp_cap` a 60 (oggi 40, r.73: con 30 restano 10 invii di finestra). Test con
  29 e 30 invii per variante. «Andamento» (T10 della spec `2026-12-07-funzioni-prima-del-collaudo.md` §2.9) legge
  l'impostazione, senza un numero suo.
- **Sollecito unico:** solo dove c'è un'email del canale, dopo 7 giorni lavorativi senza risposta. È breve, con un
  fatto nuovo e senza allegati. Passa da `excluded`, dall'assenza di risposte e da `mail/signals.py:26`
  `asks_not_to_contact`. Mai un secondo.
- **Freschezza:** prima gli annunci delle ultime 48 ore.

## 8. Interfaccia: cosa vede il capo
Il mockup è l'artefatto dello spec principale e qui non si ridisegna.
- **Aziende preferite** (§6.6): «Aggiungi ai preferiti» nella scheda dell'azienda ed elenco accanto alle escluse;
  la candidatura pronta dice «Azienda preferita: aspetta la tua conferma», con il tasto «Conferma e invia».
- **Impostazioni › Candidature,** gruppo «Da solo» (PR #212):
  - ritmo per sito e attesa per azienda;
  - limiti dell'apprendimento;
  - testo dell'informativa;
  - «Esporta anche le candidature dopo ogni giro»;
  - se il capo accende «Da solo» prima di I11, vede «Invio automatico non ancora disponibile» e le candidature
    restano nella coda «pronte» (messaggio: I1a).
- **Candidature:**
  - colonna «Esito» (confermata, in attesa, incerto) e filtro «Inviate da solo»;
  - nel dettaglio: canale, ricetta (versione), segnali, schermate, voto e motivi del selezionatore;
  - su «incerto», i tasti «È partita» e «Invia di nuovo».
- **Fonti › «Moduli imparati»:** ATS e tenant, versione, stato, ultimo invio, «Dimentica la ricetta».
- **Notifiche** solo quando serve il capo: CAPTCHA, accesso, domanda, blocco del selezionatore, esito incerto, primo
  campo collegato dall'LLM. Più un riepilogo del giorno.
- **Decisione del capo del 07/12/2026 (esportazione automatica):** il file resta in chiaro, ma si salva solo
  nella cartella dei dati di SearchJob e mai in cartelle sincronizzate, anche quando è la cartella dei dati a stare
  lì: in quel caso non si scrive e Impostazioni lo dice. Regola di Carlo del 07/12/2026 (`core/synced.py`): una
  cartella è sincronizzata solo se il suo percorso reale risolto sta sotto una radice vera: le variabili
  `%OneDrive%`, `%OneDriveConsumer%`, `%OneDriveCommercial%`; le radici di Dropbox (`info.json`), Google Drive
  (`DriveFS/root_preference_sqlite.db`, vecchio `sync_config.db`) e Nextcloud (`nextcloud.cfg`, anche cartelle con
  segnaposto e multiple) lette dai loro file di configurazione; l'unità virtuale di Google Drive in streaming (es.
  `G:\`) dal registro (`HKCU\Software\Google\DriveFS`, `PerAccountPreferences`) e dalla tabella `media` del suo
  database, formato verificato sul progetto Files (MIT); le cartelle OneDrive, Dropbox, Google Drive, iCloud,
  Nextcloud direttamente sotto il profilo, con il nome intero o seguito da spazio, trattino o parentesi (mai «My
  Drivers»). Il percorso reale segue symlink e junction. Desktop e Documenti contano solo se reindirizzati dentro
  una di queste radici. Un file di configurazione illeggibile si salta.
  Se la cartella dei dati diventa sincronizzata, al giro dopo il file automatico già scritto si cancella.
  Spegnendo l'opzione il file si cancella. Lo scaricamento da «Candidature › Esporta» non cambia.
- **Esportazione** (Excel e CSV): annuncio, azienda, data, canale, stato, esito, voto, variante, risposte.

## 9. Rischi e limiti
| Rischio | Contromisura |
|---|---|
| Invio sbagliato senza annullo | Cancello in due tempi, tetto basso, scelta 1C passo per passo |
| Candidatura doppia | Regola del §1, chiave di idempotenza (`invio_in_corso`), claim atomico, un solo tentativo del task, «incerto» |
| Testi «da AI» scartati (Greenhouse 2026: 90% dei datori; ricerca §3) | Filtro delle frasi fatte, selezionatore, volume basso |
| Account email segnalato come spam | Volumi bassi, niente tracciatori, ritmo; SPF e DKIM del provider |
| Portali che vietano i bot, SSO | Spenti di serie o «a mano» |
| Siti con account (Workday) | «A mano» con il materiale pronto (scelta 3A) |
| Costo AI | Riesecuzione senza LLM; mappatore solo per i passi nuovi; tetto della spesa automatica (`auto_cap_reached`) |
| Informativa non conforme | «Da confermare» finché il testo di legge non è verificato |

## 10. Riuso con licenze
Decisione del capo del 07/12/2026: il codice di qualunque licenza si copia senza un ok per ogni pezzo.
- Skyvern (AGPL-3.0, commit `7a33296a`) e ApplyPilot (AGPL-3.0, commit `4a8d521f`) sono in `third_party/skyvern/` e
  `third_party/applypilot/`: solo i file utili, ognuno con il suo `SOURCE.md`.
- Mai importati a runtime: si copiano nel modulo, con `# Adattato da <progetto>/<percorso>` in cima, si adattano e si
  testano.

| Tappa | Da (progetto/percorso, funzione) | In SearchJob | Adattamento |
|---|---|---|---|
| I1a | ApplyPilot `config/sites.yaml` (`manual_ats`, `blocked_sso`) | `jobs/data/blocked_portals.yaml` | dati |
| I1a, I8 | ApplyPilot `apply/launcher.py` `PERMANENT_FAILURES`, `_is_permanent_failure` | `forms/outcome.py` | motivi in italiano |
| I1b | ApplyPilot `scoring/validator.py` `BANNED_WORDS`, `LLM_LEAK_PHRASES`, `validate_cover_letter` | `applications/gate.py` | elenchi in italiano |
| I1b | ApplyPilot `apply/prompt.py` regole «HARD RULES» e «NEVER DO» | `roles/selezionatore/system.md` | in italiano |
| I2 | ApplyPilot `scoring/validator.py` `_build_skills_set`, `validate_tailored_resume` | `cv/fidelity.py` `provenance` | sopra `Sheet` |
| I3 | ApplyPilot `apply/prompt.py` passo 4 (annuncio «solo email»), `scoring/cover_letter.py` `_strip_preamble` | `applications/channel.py`, `letter.py` | regex in italiano |
| I4 | Skyvern `webeye/scraper/scraper.py` `structural_identity`, `clean_element_before_hashing` | `forms/drift.py` (impronta) | `hashlib` al posto di `calculate_sha256` |
| I4 | Skyvern `core/script_generations/extract_form_fields.js` (`getLabel`, `isStableId`, `buildSelector`) | `forms/locators.js` | localizzatori di riserva |
| I4 | Skyvern `skyvern_page.py`: schema «selettore, poi AI di riserva» (`upload_file`, `ai="fallback"`), `_wait_for_selector_with_retry` | `forms/replay.py` | API sync |
| I5 | Skyvern `skyvern_page.py` `fill_multipage_form` (firma dei campi per la pagina ferma), `element_fallback` (solo dal passo corrente) | `forms/drift.py` | API sync |
| I5 | Skyvern `forge/prompts/batch-form-fill-plan.j2`, `dynamic_field_map` | `roles/mappatore_campi/` | prompt in italiano |
| I6 | Skyvern `core/script_generations/fuzzy_matcher.py` `match_option` | `forms/widgets.py` | `logging` al posto di `structlog` |
| I6 | Skyvern `skyvern_page.py` `fill_autocomplete`, `_find_best_option`, `select_option`, `upload_file` | `forms/widgets.py` | async → sync |
| I6 | Skyvern `webeye/actions/handler.py` (commit `7a33296a`, non copiato in `third_party`: 874 KB): `_set_native_checkbox_via_label` r.7847, `_verify_autocomplete_input_readback` r.1033, `_normal_select_readback_contradicts` r.4579 | `forms/widgets.py` | solo le parti senza `SkyvernElement` |
| I6 | ApplyPilot `apply/prompt.py` «FORM TRICKS» (trappole, precompilati, prefisso del telefono) | `forms/widgets.py` | regole + test |
| I7 | ApplyPilot `apply/prompt.py` `_build_screening_section` | `roles/copywriter/` (risposte aperte) | **senza** la regola «answer YES» |
| I8 | ApplyPilot `apply/prompt.py` script «CAPTCHA DETECT» | `forms/agent.py` `_blocker` | solo rilevamento |
| I8 | Skyvern `webeye/utils/challenge_signature.py` `is_passive_recaptcha_badge`, `ChallengeVendor` | `forms/agent.py` `_blocker` | API sync |

**Già nel progetto:** AIHawk (banca delle risposte), growthbook-python (`insights/experiments.py`), Scrapling e anansi
(idea di `recipe_repair.py`).

**Non si porta:**
- la parte CapSolver di ApplyPilot (evasione);
- il suo invio con Claude Code e Playwright MCP (agente libero e costoso);
- browser-use e il motore di Skyvern (dipendenze).

**Dipendenze.** Nessun pezzo ne chiede una nuova, se si adatta così:
- `structlog` → `logging`;
- Playwright async → sync: i moduli girano con `sync_playwright` (`forms/run.py:246`);
- interni di Skyvern (`app`, `prompt_engine`, `SkyvernElement`, gestori LLM) → `run_role` e il nostro `Snapshot`;
- `rich` di ApplyPilot non si copia: si prendono solo le costanti.

`jinja2`, `rapidfuzz` e `playwright` sono già dipendenze; i prompt vanno comunque in `roles/`.

## 11. Tappe proposte
Una PR per tappa, dopo l'unione della PR #212. Le ore sono di lavoro dell'agente, con la CI compresa; tra parentesi le
ore risparmiate dalla copia. Le migrazioni si serializzano: chi unisce per secondo riallinea `down_revision`.

| # | Tappa | Contenuto | Dipende da | Ore |
|---|---|---|---|---|
| I0 | Privacy: pseudonimizzazione completa | `known_values` (`ai/runner.py:358-383`) esteso a `basics.birthDate` (ISO, `gg/mm/aaaa`, `gg-mm-aaaa`, `gg.mm.aaaa`), URL di LinkedIn e dei profili, città, CAP, indirizzo e telefono; test che fallisce se uno di questi valori del profilo finto arriva al provider finto; modelli nuovi per codice fiscale (anche con cifra errata) e matricola con etichetta, con test; correzione di `mail/replies.py` (§6.4: `sanitize_external`, `strip_contacts`, `strip_people` sul corpo, taglio della firma, test della firma). **Filtro unico** `CLOUD_EXCLUDED_BASICS` (elenco tipizzato: cittadinanza, albi, data di nascita, indirizzo e simili) in `run_role`, prima di `_mask`, a qualunque profondità del payload; in `known_values` anche numero e nome dell'albo e la provincia (la cittadinanza no, resta nel filtro); test parametrizzato su tutti i ruoli (copywriter, coach_colloquio, revisore, estrattore, assistente) con un provider finto che non deve ricevere nessuno di quei campi, sui percorsi `applications/letter.py:22`, `profile_letter.py:101`, `interview.py:46`, `stories.py:50`, `followup.py:66`, `assistant/interview_sim.py:76`, `assistant/chat.py:50`, `assistant/tools.py:54-58`, `checks/rules.py:118`, `companies/letter.py:95`, `cv/refresh.py:33`, `jobs/manual.py:242`, `jobs/score.py:104`, `contacts/actions.py:36`, `contacts/crm.py:75`, con la data di nascita in 4 formati. Parte **dopo l'unione della PR #206** (tocca `mail` e `privacy`) | #206 | 6 |
| C0 | Contratti | tipi, firme senza logica e test di contratto (piano `2026-12-07-invio-automatico.md`, PR #232), più i dati di «Andamento»: `stops.py` (`STOP_CODES`, `stop`), `SentBy`; dopo #217 una PR piccola con `sent_by`, `stop_code`, `capo_seconds` (migrazione), il passaggio dei chiamanti a `stop` e il test «nessun motivo di oggi in `altro`» | — (colonne: #217) | 2,5 + 1,5 = 4 |
| I1a | Cancello pre e limiti | `gate.pre` 1–5, claim atomico, limiti di serie, ore permesse, ramo anteprima in «Da solo», messaggio «Invio automatico non ancora disponibile» con il suo test, test identità, `auto_send_enabled()` con `REQUIRED_PIECES` (spento) chiamato in testa a `_send_due`, test: `auto_apply=True` con un pezzo mancante → nessun `send_preview` | #212, I0 | 7 (−1) |
| I1b | Selezionatore e gate.final | ruolo con eval, filtro delle frasi fatte, `before_submit(filled)` (cambio di firma solo qui), `gate.final` con confronto locale e segnaposto tipizzati, filtro locale per tipo sul testo libero, `source="somiglianza"`, test privacy, pezzi `gate_final` e `selector_on_filled` | I0, I1a | 8 (−1) |
| I1c | Aziende preferite | §6.6: elenco (migrazione), `preferred`, «serve conferma» in `gate`, API, test «mai senza conferma»; i tasti in I10 | I1a | 3 |
| I2 | Fedeltà con provenienza | `provenance`, affermazioni fattuali, casi di test | I1b | 9 (−1) |
| I3 | Canale, coda, email | `channel.py`, referente con legame, SMTP «incerto», riga dell'informativa, A/B nel ramo modulo; `choose_channel` controlla `auto_send_enabled()` | I1a | 6 (−1) |
| I4a | Ricette e impronta | `FormRecipe`, `FormLearning` (migrazione), `drift.py` (impronta), `locators.js`, pagine finte | — | 6 (−1) |
| I4b | Riesecuzione e idempotenza | `replay.py`, `percorso_avviato`, `commits_on_advance` di serie `True` e segnali per `False`, ritmo prima del browser, regola «mai due invii», un solo tentativo; `replay` in `run_form` per «Da solo» controlla `auto_send_enabled()` | I4a, I1b | 7 (−1) |
| I5 | Deriva e mappatore | riparazione locale, ruolo `mappatore_campi` via `run_role` con insieme di valutazione `backend/tests/evals/mappatore_campi/`, pagina ferma, versioni | I4b | 7 (−1) |
| I6 | Widget | `widgets.py`: select, combobox, date, file, iframe, popup, trappole; pagine finte | I4b | 5 (−3) |
| I7 | Banca delle risposte | `resolve` con provenienza esatta (`find_answer` mai in modalità automatica), alias confermati, risposte aperte con fedeltà, pezzo `resolve_exact` | I2 | 5 |
| I8 | Esito e CAPTCHA | `outcome.py` a 3 segnali, campo `outcome` (migrazione), periodico dei 30 minuti, `_blocker` esteso, pezzo `outcome`; **non** accende l'interruttore (la privacy di `mail/replies.py` è in I0) | I4b | 5 (−1) |
| I9 | Apprendimento ed esportazione | conteggi, soglia 7–9, A/B del CV, `exp_min_n` 30 con migrazione 15→30 se invariato e test 29/30 (§7), sollecito unico col cancello, esportazione delle candidature | I3, I8 | 6 |
| I10 | Interfaccia | Impostazioni, «Esito» e «incerto», «Moduli imparati», testo dell'informativa | I1a–I9 | 5 |
| I5b | Prima ricetta | dalla corsa riuscita di `fill_form` (invio confermato dalla pagina) la ricetta `nuova` dell'azienda (`forms/first_recipe.py`, `save_version`, localizzatori di `relearn.capture`, `known=`), solo se l'azienda non ne ha una o se è `da_reimparare`; nessun valore del profilo né delle risposte (test con un profilo finto e Chromium); `jobs/recipe_learn.py` e `jobs/site_learning.py` sono le ricette delle fonti di annunci, non dei moduli (aggiunta da Carlo il 07/12/2026) | I5 | 4 |
| I11 | Accensione | solo accensione: registra tutti i pezzi, compreso `accensione` (`auto_send_enabled()` esiste da I1a), interruttore in Impostazioni, test end-to-end con provider finti | I1b, I2, I4b, I5, I5b, I6, I7, I8 | 1 |

Totale stimato: **91 ore** (87 più le 4 di I5b; 83 più le 4 di C0, prima scritte solo nel piano; erano 76: I0 +6, I1a +1, I1b +1, I8 −1; prima 65: I1b +1, I4 diviso e portato a 13, I5 +2, I7 +1, I8 +1, I11 +1).
- La copia ne risparmia circa 11.
- Il critico ne ha aggiunte: la provenienza vera, il claim, l'esito incerto e lo sdoppiamento di I1.

**C0: contratto dei dati per «Andamento»** (decisione di Carlo e del capo del 07/12/2026; la regia «invio» conferma
questi nomi): `Application.sent_by` (`SentBy` = `capo` | `da_solo`; vuoto nelle candidature di prima = «non noto»),
`Application.stop_code` con l'elenco tipizzato `STOP_CODES` di `applications/stops.py` e `stop(session, app, code,
reason)`, `Application.capo_seconds: int = 0`; la variante A/B di ogni invio è già in
`insights.models.ApplicationVariant`. L'elenco e la mappa dei motivi di oggi (ogni chiamata di `_stop` e di
`forms/run._set(..., "serve_intervento", ...)` con un codice diverso da `altro`; `_set` resta per gli altri stati)
sono in §2.9 della spec `2026-12-07-funzioni-prima-del-collaudo.md`. Le colonne e la migrazione aspettano l'unione
di **#217** (tocca `applications/models.py`); se C0 (PR #232) chiude prima, le porta una PR piccola dei contratti,
con il passaggio dei chiamanti a `stop`. **I1a** (`send_due` segna `sent_by="da_solo"`, l'invio confermato
`capo`), **I1b** (`selezionatore`), **I1c** (`azienda_preferita`), **I7** (`domanda_senza_risposta`) e **I8**
(`captcha`, `accesso`, `esito_incerto`) scrivono i campi di C0 e fermano con `stop`, senza testo libero nuovo. Il
filtro «Inviate da solo» di I10 usa `sent_by`. **T10a della spec del collaudo legge questi campi: nessuna tappa I
aspetta T10a.**

I0 va per prima, dopo l'unione di #206. In parallelo, su file disgiunti:
- I1a con I4a;
- I4b parte dopo I1b: il cambio di firma di `before_submit` (`forms/run.py:241-243`, `forms/agent.py:84`) si fa solo in
  I1b e I4b lo usa, così i file non si pestano;
- dopo I4b, I5 (`drift.py`) con I6 (`widgets.py`). `replay.py` lo tocca solo I4b.

## 12. Scelte del capo (decise il 07/12/2026)
1. **Primo invio su un sito mai visto: C.**
   - Parte da solo se ogni campo obbligatorio del passo è collegato da `plan_fill`, dalla banca esatta o da un alias.
   - Un campo collegato dal mappatore su una ricetta `nuova` chiede una conferma, una volta.
   - Vale passo per passo: nei percorsi a più pagine i passi successivi si giudicano quando si aprono.
2. **Limiti dell'apprendimento: A.** Voto minimo tra 7 e 9, tetto tra 1 e 5 al giorno; 3 e voto 8 di serie anche per
   il clic manuale.
3. **Siti che chiedono un account (Workday, InfoJobs…): A.** «A mano», con il materiale pronto e la pagina aperta.
4. **Informativa privacy nell'email: A.** Una riga in fondo con il link all'informativa breve, «da confermare» finché
   il testo di legge non è verificato.

## 13. Test
- **TDD** in ogni tappa.
- **Nessun invio reale:**
  - SMTP finto (`backend/tests/fakes/fake_mailer.py`) e provider AI finti;
  - pagine HTML finte per ogni ATS e widget, e risposte di rete finte;
  - nessun sito reale in CI.
- **Contratti:** `choose_channel`, `replay`, `resolve`, `verdict`, `gate.pre`, `gate.final`. Chi aggiunge un ATS o un
  widget scrive solo la pagina finta e la ricetta attesa.
- **Profilo vuoto:** in ogni componente il risultato atteso è «Serve intervento» o «a mano», mai un errore o un valore
  inventato.
- **Mai due invii:**
  - errore di validazione dopo il clic → nessun secondo clic;
  - crash dopo un passo `commits_on_advance` → nessuna nuova esecuzione;
  - pagina finta «salva al primo Avanti», poi passo 2 che fallisce → nessuna seconda esecuzione, esito `incerto`;
  - ritmo per host non rispettato → rimando prima di aprire il browser, mai dopo un «Avanti»;
  - stesso payload di `send_due` due volte → un invio;
  - mailer finto in timeout dopo il DATA → «incerto».
- **Claim:** due annunci della stessa azienda nello stesso giro → un invio; due moduli allo stesso host → il secondo
  rimandato.
- **Identità:** un test per percorso, che fallisce se un file d'identità arriva a `deliver_email` o a `set_input_files`.
- **Deriva:** i cinque esempi del §5, più il caso limite «1 facoltativo in più → riparazione; 1 obbligatorio →
  reimparare».
- **Privacy:** nessun valore del profilo finto nel JSON della ricetta né nel prompt del mappatore; impronta uguale con
  due profili diversi; `gate.final`: data di nascita nuda, URL LinkedIn, telefono, indirizzo non arrivano mai
  al provider finto, arrivano i segnaposto (§6.1); email finta con la firma di un selezionatore → la firma non arriva nel
  prompt dello smistatore (§6.4).
- **Privacy I0:** test parametrizzato su tutti i ruoli: nessun campo di `CLOUD_EXCLUDED_BASICS` arriva al provider finto; `known_values` copre `basics.birthDate` (quattro formati), URL, città, CAP, indirizzo, telefono: nessuno arriva al provider finto.
- **Interruttore:** flag spento → nessun `replay` né email al referente; pezzo mancante → flag spento; modalità
  automatica → `find_answer` mai chiamata, somiglianza = `Missing` (§4.5, §6.3).
- **Esito:** una pagina finta per ciascuna variante (2xx, 302, GraphQL 200 con `errors`, analytics in parallelo).

**Rilievi del critico non applicati:** nessuno (giro 3: 2 High, 3 Medium, 1 Low applicati; giro 2: 4 High, 6 Medium, 1 Low).
- I cinque «Low» costavano poco e sono applicati: A/B nel ramo modulo, `link_alive` debole, date `type=date`,
  `ReplayResult` senza stato finale, `_blocker` non duplicato.
- Il «Medium» sulla finestra visibile è risolto riaprendo dall'inizio (§6.2), non conservando la sessione, per costo.
