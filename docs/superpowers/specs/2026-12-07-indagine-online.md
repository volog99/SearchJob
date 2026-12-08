# Indagine online su chi assume — Specifica

Data: 07/12/2026. Stato: **approvata**.
Approvata dal capo il 07/12/2026 (scelte 1A, 2B, 3B).

Ricerca di riuso (fonti, licenze, condizioni d'uso):
`docs/riuso/2026-12-07-ricerca-indagine-online.md`. Spec principale: `2026-11-08-searchjob-design.md` (§5 privacy,
§7.4 anti-truffa). Collegate: `2026-12-07-funzioni-prima-del-collaudo.md` (T7 VIES e Albo),
`2026-11-09-fonti-intelligenti-design.md` (reputazione dei siti di annunci). Regole: `AGENTS.md`.

## 1. Scopo

Richiesta del capo (07/12/2026): un pulsante su ogni scheda annuncio apre una finestra con **tutto quello che si
trova online** su chi ha messo l'annuncio (azienda, agenzia o selezionatore): recensioni di dipendenti e clienti,
notizie e inchieste, siti, discussioni nelle community. Tutto ordinato, con le fonti.

Scelte del capo, 07/12/2026:
1. Parte **al clic**, con avanzamento (1–3 minuti). Il risultato si salva **30 giorni**; «Aggiorna» lo rifà.
2. Fonti: **tutte**, anche i siti che nelle condizioni d'uso vietano la lettura automatica (Glassdoor, Indeed,
   Trustpilot, Google). Il capo accetta il rischio (blocco dell'indirizzo, violazione delle condizioni d'uso).
   Glassdoor, Indeed e Trustpilot si leggono **sempre** anche in pagina diretta (scelta 2B, §10).
3. Selezionatore: ricerca completa **solo sul ruolo professionale**. Mai la vita privata.
4. Finestra: giudizio in 5 righe con i segnali d'allarme in cima, poi le sezioni; ogni frase con fonte e data.
5. LinkedIn solo come link (scelta 1A); un sito che blocca passa al capo in un browser visibile (scelta 3B).

Limiti del progetto che **non** cambiano (non negoziabili): nessuno strumento di evasione (plugin «stealth», proxy a
rotazione, risolutori di CAPTCHA, finte identità del browser); CAPTCHA o blocco = si rileva e si passa al capo in un
browser visibile (§10.3), che lo risolve lui; ritmo educato; **mai** con l'account LinkedIn (o un altro account) del capo; dati solo in
locale; nessuna frase senza fonte.

**Esiste già fuori?** Sì, a pezzi: Glassdoor/Indeed (recensioni), Trustpilot (clienti), servizi a pagamento di
«due diligence» aziendale, GPT Researcher (ricerca web con citazioni). Nessuno unisce le fonti italiane, i segnali
del reclutamento e l'annuncio che il capo ha davanti. Vale la pena per l'uso personale: evita colloqui con aziende
che non pagano o annunci truffa, che è il danno più caro della ricerca di lavoro. Onestà sul rendimento: i siti più
protetti (Glassdoor, Indeed, Trustpilot) bloccheranno spesso la lettura diretta; allora serve il capo al PC per
il controllo (§10.3), altrimenti restano gli estratti dei motori e la finestra dice «fonte bloccata» con il link.

## 2. Cosa esiste e cosa manca

| Pezzo | Dove | Uso qui |
|---|---|---|
| Ricerca web ddgs (gratis), Tavily, Brave | `jobs/websearch.py` (`SearchBackend.search`, `get_backend`) | tutte le domande ai motori |
| Raccolta recensioni con domande, dedup e Reddit | `jobs/reviews.py` (`collect_reviews`), `jobs/sources/reddit.py` | schema delle domande, dedup `_similar`, Reddit con la chiave dell'utente |
| Voto con cache 30 giorni e conferma del costo | `jobs/reputation.py`, tabelle `sourcereview`/`sourcereputation` (migr. 0039) | stesso schema: cache, `NeedsCostConfirmation`, `sanitize_external` sugli estratti |
| Rilevatore di blocchi anti-bot | `jobs/antibot.py` (`is_blocked`), `applications/forms/agent.py` (`_blocker`, `CAPTCHA`) | «fonte bloccata» |
| Ritmo per dominio | `jobs/sources/jsonld.py` (`limiter = DomainRateLimiter()`) | una richiesta alla volta per sito |
| Regole di rete | `jobs/webpolicy.py` (`safe_get`, `guard_requests`, `private`) | rete privata sempre vietata |
| Browser Playwright | `core/browser.py` (`launch_chromium`, `in_use_scope`) | pagine che servono JavaScript |
| Lavori in background con avanzamento | `core/tasks.py` (`register`, `report(progress, detail)`) | le 1–3 minuti di indagine |
| Ruoli AI, pseudonimizzazione | `ai/runner.run_role` → `privacy.pseudonymize()` | sintesi |
| Google Places (chiave dell'utente, quota) | `companies/finders/places.py` (`api_key`, `quota_left`) | recensioni Google per vie ufficiali |
| Partita IVA e VIES, Albo delle agenzie | T7 di `2026-12-07-funzioni-prima-del-collaudo.md` (`jobs/vat.py`, da fare) | dati ufficiali |
| Contatti dell'annuncio (persona) | `jobs/models.py::JobContact` (kind `person`, «mai al provider AI») | nome del selezionatore |
| Scudo anti-truffa a regole | `jobs/scam.py` | segnali dell'annuncio, riportati nel giudizio |
| Annunci fantasma | `jobs/staleness.py` (`staleness`, `ghost_signals`, `same_text_cities`) | segnale «annuncio fantasma» già calcolato in locale: si riporta, non si rifà |

**Manca:** il modulo che raccoglie per *soggetto* (non per sito di annunci), la lettura delle pagine di recensioni,
la sintesi con verifica delle fonti, la finestra. `actions/investigate.py` **non** serve: spiega gli errori dell'app
(ruolo `indagatore`), ne prendiamo solo l'idea «la fonte deve essere tra quelle date» (`allowed` sugli URL).
Il «link alle recensioni» della pagina Aziende è solo nello spec (R8), nel codice non c'è.

Nota onesta: oggi `jobs/reviews.py` **esclude** Trustpilot e Google per le condizioni d'uso, e `glassdoor.it`/
`indeed.com` sono nella sezione `lista` di `jobs/data/blocked_portals.yaml`. La scelta 2 del capo vale **solo per
l'indagine**: un elenco a parte (`inquiry/data/review_sites.yaml`), senza toccare le regole delle fonti di annunci.
Le domande «recensioni/opinioni/truffa» e la deduplica di `jobs/reviews.py` si riusano importandole, non si
copiano: `collect_reviews` lavora per dominio, non per soggetto, quindi N1 rende pubblica `_similar` (`similar`) e
le domande diventano un parametro, con i test di `jobs/` invariati.

**Riuso dall'esterno** (dettagli e licenze nella ricerca di riuso; nessuna dipendenza nuova):
- prompt di sintesi con citazione obbligatoria per ogni affermazione: GPT Researcher `gpt_researcher/prompts.py`
  (Apache-2.0, copia adattata in `roles/reputazione_soggetto/system.md`);
- giudizio di fedeltà per singola affermazione: ragas `_faithfulness.py` (Apache-2.0, idea dei 2 prompt; il
  controllo vero resta a regole, §6.3, come `cv/fidelity.py`);
- punteggio a soglie con «dati insufficienti» invece di un numero: ghost-job-detector `lib/server/score.js` (MIT,
  porting in Python dentro `inquiry/synthesis.py`);
- theHarvester (GPL-2.0): solo l'idea delle domande ai motori, modalità (b), nessun codice copiato;
- scartati: scraper open source di Trustpilot (MIT, ma leggono con httpx e Trustpilot risponde 403 ai client non
  browser), OpenCorporates (chiave obbligatoria). La ricerca consiglia di non leggere affatto Glassdoor, Trustpilot e
  Indeed; la spec segue la scelta del capo (2B, §10.2).

## 3. Flusso

1. Il capo apre un annuncio e preme **«Indaga su chi assume»**. I soggetti con prove di meno di 30 giorni si
   riusano (con la data); si raccolgono solo quelli nuovi o scaduti.
2. **Soggetti** (§4.2): azienda, agenzia (se l'annuncio è di un'agenzia), selezionatore (se l'annuncio ne nomina
   uno). La finestra li mostra con una casella ciascuno; la persona è **spenta di serie** (si accende con un clic).
3. **Conferma del costo** se `limits.confirm_cost` è acceso (come la reputazione): il primo `POST` crea l'indagine
   nello stato **`in_attesa_conferma`** con la stima (ricerche, pagine, token al tetto delle 60 prove, §4.5) e **non
   avvia nulla**; «Avvia» manda `confirmed=true` e solo allora parte il lavoro. Con la conferma spenta si parte subito.
4. Lavoro `inquiry.run` (corsia `interactive`), stato `in_corso`, con avanzamento: «Cerco nei motori (3/14)»,
   «Leggo Trustpilot», «Glassdoor chiede un controllo: risolvilo nella finestra del browser», «Scrivo il giudizio».
   Tetto: **3 minuti** di raccolta automatica (l'attesa del capo su un sito bloccato, max 3 minuti per sito, non
   conta e non ferma le altre fonti); allo scadere si sintetizza ciò che c'è.
5. Raccolta per categoria (§5), deduplica, filtro di pertinenza (omonimi) e filtro della vita privata (§7).
6. Sintesi AI con le prove numerate (§6), verifica delle fonti in locale, salvataggio.
7. Finestra (§8). «Aggiorna» rifà tutto; le prove vecchie si sostituiscono.

## 4. Componenti e contratti

Modulo nuovo `backend/searchjob/inquiry/`; interfaccia pubblica in `inquiry/__init__.py`. Nessuna dipendenza nuova.

### 4.1 Tipi

```python
SubjectKind = Literal["azienda", "agenzia", "persona"]
Category = Literal["dipendenti", "clienti", "notizie", "community", "ufficiali", "annuncio"]  # annuncio = segnali locali
Match = Literal["certa", "probabile", "incerta"]      # quanto la prova riguarda davvero il soggetto

class Subject(BaseModel):
    kind: SubjectKind
    name: str                    # come nell'annuncio; senza nome il Subject non si crea (§4.2)
    domain: str | None = None    # sito dell'azienda, se noto
    vat: str | None = None       # partita IVA trovata nel testo (T7)
    city: str | None = None
    employer: str | None = None  # per la persona: azienda o agenzia per cui recluta

class Evidence(BaseModel):       # una prova: mai pagine intere
    n: int                       # numero citato dalla sintesi
    category: Category
    site: str                    # host; «annuncio» per i segnali locali
    url: str | None = None       # per i segnali locali l'URL dell'annuncio, se c'è
    title: str = ""
    excerpt: str                 # max 400 caratteri, ripulito da sanitize_external
    published_at: date | None = None   # dalla pagina o dal motore; None = «data non indicata»
    match: Match
    rating: float | None = None  # voto del sito, se c'è (es. 3,4/5)

class SourceStatus(BaseModel):
    site: str
    status: Literal["letta", "vuota", "attesa_capo", "bloccata", "errore", "saltata"]
    url: str | None = None       # link da aprire a mano se bloccata
    detail: str = ""             # «CAPTCHA», «accesso richiesto», «429», …

class Collector(Protocol):
    name: str
    def collect(self, subject: Subject, ctx: CollectContext) -> tuple[list[Evidence], list[SourceStatus]]: ...
```

`CollectContext` (campi in §4.5): due backend di ricerca separati, `search` per azienda e agenzia e
`search_person: DdgsBackend` per la persona, client httpx, fabbrica del browser, `deadline`, `report(detail)`; nei
test tutto finto. Ogni raccoglitore è una classe piccola in `inquiry/collectors/`; aggiungerne uno = una classe + una riga
in `COLLECTORS` + il test di contratto (`tests/inquiry/test_collector_contract.py`: niente rete, rispetta la
scadenza, estratti ≤ 400, mai eccezioni fuori dal raccoglitore, blocco → `SourceStatus("bloccata")`).

### 4.2 Soggetti — `inquiry/subjects.py`
`subjects_for(session, job) -> list[Subject]`: `job.data["company"]`; agenzia con `jobs/criteria.agency_names()` e
`jobs/data/agencies.yaml`; persona da `JobContact(kind="person")` con `employer` = azienda o agenzia; dominio da
`apply_url`/`url` solo se non è un portale (`jobs/dedup.is_aggregator`); partita IVA con `jobs.vat.find_vat` **solo
se T7 è già unita** (`jobs/vat.py` oggi non esiste): import protetto, altrimenti `vat=None`. N1 non dipende da T7;
un test gira «senza T7».
Segnali locali, già calcolati e mai rifatti: `JobMatch.labels` con i tipi di `jobs/staleness.py` (`AGE_KINDS`,
`QUALITY_KINDS`, scritti da `refresh_labels`) e `scam_flags`; diventano prove con `category="annuncio"`,
`site="annuncio"`, `url` = URL dell'annuncio, `match="certa"`. Nessun campo obbligatorio: senza nome dell'azienda il
pulsante dice «L'annuncio non dice chi assume» e propone di
scriverlo a mano.

### 4.3 Politica di rete — `inquiry/policy.py`
- `review_sites.yaml`: per sito il modo di lettura (`motore` = solo estratti dei motori; `pagina` = lettura diretta),
  il tetto di pagine (3) e l'attesa minima tra richieste (5 s). Istanza propria `DomainRateLimiter(interval=5.0)`
  (`jobs/sources/jsonld.py:34`, con `fits(url, deadline)` e `wait(url)`), non il singleton delle fonti di annunci.
  **Seriale sullo stesso sito, fino a 4 siti diversi in parallelo.**
- `BlockedSites`: insieme dei siti bloccati **per questa indagine** (vive nel lavoro, non nel database).
- **Motori:** una domanda senza risultati è `vuota`, non un blocco (ddgs mette `last_error` anche per «nessun
  risultato», `websearch.py:30-35`). Il motore è `bloccata` (`site="motore"`) solo se `last_error` cita un limite di
  richieste («ratelimit», «429», «202») **oppure** dopo 2 errori di fila; allora si fermano le domande a quel backend
  e si prosegue con le altre fonti.
- Ogni pagina passa da `webpolicy.safe_get` (httpx) o `guard_requests` (Playwright). Contesto del browser **nuovo,
  vuoto e senza accesso**: nessun cookie, profilo o account del capo; user agent normale di Chromium (nessuna finta).
- `blocked(status, html, headers, page)`: `antibot.is_blocked` + i segnali di `forms/agent._blocker` (CAPTCHA, campo
  password, muro di accesso). Un blocco, `403` e `429` compresi, ferma la lettura automatica di **quel sito** (niente
  nuovi tentativi) e lo passa al capo (§10.3).
- **Passaggio al capo** (`inquiry/handoff.py`): `launch_chromium(headed=True)` (`core/browser.py:34`, lo stesso
  modo di «Impara un sito») in un contesto **nuovo e vuoto**, sulla pagina bloccata; stato della fonte `attesa_capo`
  e avviso nella finestra dell'app. Durante l'attesa l'automazione **non tocca** la pagina (nessun clic, tasto o
  script): ogni 2 s rilegge solo l'HTML e richiama `blocked(...)`. Quando il blocco sparisce la lettura continua da
  sola nella stessa finestra (max 3 pagine, stesso ritmo), poi la finestra si chiude. Dopo 3 minuti senza esito,
  o se il capo chiude la finestra: `bloccata` con link e «Incolla il testo» (§6.3). Un sito alla volta in attesa;
  le altre fonti vanno avanti.
- `robots.txt`: vale l'interruttore esistente «Rispetto di robots.txt» in Limiti (spento di serie, come per tutte
  le letture). Con l'interruttore acceso i siti che lo vietano diventano `saltata` con il link.

### 4.4 Sintesi — `inquiry/synthesis.py` + ruolo `roles/reputazione_soggetto/`
(Nome scelto per non confonderlo con `roles/indagatore/`, che spiega gli errori dell'app.)
`synthesize(session, subjects, evidence, signals) -> Report`. Ruolo nuovo (role.yaml, system.md, una skill per la
persona); categoria `ragionamento`, livello `economico`, `max_tokens` 1800. Lo schema d'uscita è in §6.

### 4.5 Servizio, modelli, API
- `inquiry/models.py`, cache **per soggetto**: `InquirySubject` (id, profile_id, subject_key = hash di
  tipo+nome normalizzato+dominio, kind, sources JSON, `updated_at`; unico su `profile_id + subject_key`) con le sue
  `InquiryEvidence` (colonne di `Evidence`); `Inquiry` (id, profile_id, job_id, subject_ids JSON, status
  `in_attesa_conferma|in_corso|pronta|errore`, estimate JSON, report JSON, created_at, `updated_at`), che è la
  sintesi di un insieme di soggetti. Accendere la persona dopo aggiunge un soggetto (si raccoglie solo lei) e rifà la
  sintesi. `ondelete="CASCADE"` su profilo, annuncio, soggetto e indagine.
  Migrazione con il **prossimo numero libero al momento della PR** (oggi l'ultima è 0114). Contatori ed errori in
  variabili locali, assegnati alla fine (regola 10). Pulizia giornaliera (`tasks.register_periodic`) delle indagini
  oltre 30 giorni, prove della persona comprese.
- `inquiry/service.py`: `start(session, job_id, *, include_person: bool = False, refresh: bool = False,
  confirmed: bool = False) -> InquiryOut` (ritorna subito: `in_attesa_conferma` con la stima, oppure `in_corso` con
  il lavoro avviato, oppure `pronta` dalla cache); `latest(session, job_id) -> InquiryOut | None`;
  `run_inquiry_task(payload)` registrato come `inquiry.run`. Cache: un `InquirySubject` dello stesso profilo con
  `updated_at` < 30 giorni si riusa anche da un altro annuncio; mai tra profili. `refresh=true` lo rifà.
- `api/routes/inquiry.py`: `POST /jobs/{id}/inquiry` (corpo `{include_person, refresh, confirmed}`, tutti `false`
  di serie; risponde sempre 200 con `InquiryOut`, niente 409), `GET /jobs/{id}/inquiry`, `POST /jobs/{id}/inquiry/paste`
  (§6.3), `DELETE /jobs/{id}/inquiry`. Solo il proprietario del profilo.
- Tipi: `CollectContext(search: SearchBackend, search_person: DdgsBackend, client: httpx.Client, browser:
  Callable[[], Any], limiter: DomainRateLimiter, blocked: BlockedSites, deadline: float, report: Callable[[str],
  None])`. `search` viene da `get_backend()`; `search_person` è **sempre** `DdgsBackend()` (`websearch.py:26`), mai
  `get_backend()`: il tipo impedisce Tavily e Brave per la persona, e i raccoglitori della persona ricevono solo
  `search_person`. `Report(giudizio, allarmi, sezioni, tolte: int)` come §6.2; `InquiryOut(status, created_at,
  subjects, report, sources: list[SourceStatus], evidence: list[Evidence], progress, estimate: Estimate | None)`;
  `Estimate(searches, pages, tokens)`. Stima **prima della raccolta**, al tetto fisso: 60 prove × 400 caratteri / 4
  + 2 000 = 8 000 token per la sintesi (il caso peggiore), come `NeedsCostConfirmation` di `reputation.py:94`.

## 5. Fonti per categoria

Ordine di lettura: prima i motori (veloci, mai bloccano il capo), poi **sempre** le pagine dirette di Glassdoor,
Indeed e Trustpilot (scelta 2B), entro il tetto di tempo. Domande ai motori (italiano, `region="it-it"`; massimo
**14 ricerche** per l'azienda, **8** per l'agenzia, **6** per la persona).

| Categoria | Fonti | Come si leggono | Se bloccata |
|---|---|---|---|
| Dipendenti | Glassdoor, Indeed (`/cmp/<nome>/reviews`), forum di settore | motore con `site:glassdoor.it`, `site:it.indeed.com` + «recensioni»; poi **sempre** pagina diretta col browser, max 3 per sito | passaggio al capo (§4.3); se non risolto `bloccata` + link; gli estratti dei motori restano |
| Clienti | Trustpilot, Google (Places API), siti di opinioni | Trustpilot: `robots.txt` con `Disallow: /` e 403 ai client non browser (verificato 07/12), quindi motore e **sempre** pagina col browser; Google **solo** con l'API Places della chiave dell'utente (max 5 recensioni, conta sulla quota) | Trustpilot: passaggio al capo; Google senza chiave: link alla scheda Maps |
| Notizie e inchieste | motori con «truffa», «denuncia», «stipendi non pagati», «licenziamenti», «causa», «sciopero», «fallimento»; GDELT DOC 2.0 (gratis, senza chiave, JSON con data e dominio; provato il 07/12) | estratti dei motori + titoli GDELT con data e testata | link |
| Community | Reddit (API ufficiale con le credenziali che l'utente ha già messo per le recensioni, `jobs/sources/reddit.py`; `search_reddit` oggi cerca un dominio: si aggiunge la ricerca per nome), forum italiani, Hacker News (Algolia, già usato da `hn_hiring.py`) per aziende tech | API o motore con `site:` | link alla ricerca |
| Dati ufficiali | VIES (T7), GLEIF (gruppo societario, gratis, senza chiave), Albo delle agenzie e Registro Imprese **solo come link precompilati** (nessuna API gratuita; OpenCorporates vuole sempre una chiave) | chiamata diretta (VIES, GLEIF), altrimenti link | «servizio occupato» o link |
| Annuncio (segnali locali) | `scam_flags` e `JobMatch.labels` già calcolati (`jobs/scam.py`, `jobs/staleness.py`: annuncio vecchio, ripubblicato, stesso testo in più città) | nessuna rete | — |

Senza credenziali Reddit, Places o chiave della fonte: `saltata` con il link. Con l'interruttore robots acceso, i
siti che lo vietano (Trustpilot) sono `saltata` per la lettura diretta; gli estratti dei motori restano.
Reddit, GDELT, Hacker News, Places e GLEIF lavorano **solo per azienda e agenzia**: la persona si cerca solo con
`search_person` (§4.5, §7).

**LinkedIn non si legge mai** in automatico (§10.1, scelta 1A): il profilo o la pagina aziendale compaiono solo come
estratto del motore e link.

**Omonimi** (`inquiry/relevance.py`): `certa` se la prova cita il dominio o la partita IVA; `probabile` se cita
nome e città o nome e settore; `incerta` se solo il nome. Per la **persona** si tiene una prova solo se cita anche
`employer` o una parola del reclutamento (recruiter, selezione, colloquio, HR, agenzia): altrimenti si scarta. Le
prove `incerta` restano visibili ma con l'etichetta «potrebbe riguardare un omonimo» e non entrano nei segnali
d'allarme.

## 6. Sintesi e fedeltà

### 6.1 Ingresso al modello
Prove numerate `{n, categoria, sito, data, estratto, corrispondenza}`, già passate da `sanitize_external` (un
estratto con istruzioni rivolte all'AI resta contato ma senza testo, come in `reputation.py`). Più i segnali locali.
Tutto passa da `run_role` → `pseudonymize()`. `ai.runner.known_values` copre solo i dati del profilo del capo:
il nome della persona (e le sue varianti: nome, cognome, iniziale e cognome) lo sostituisce **prima** `inquiry/
synthesis.py` con `<PERSONA_1>` in tutte le prove, e lo rimette in locale nell'uscita (§7). Un estratto in cui il
nome resta dopo la sostituzione non parte. Massimo 60 prove, le più recenti e più `certa` per categoria.

### 6.2 Uscita (`output_schema` del ruolo)
```yaml
giudizio: [{frase: str ≤ 220, fonti: [int] ≥ 1}]          # max 5 righe
allarmi:  [{tipo: enum, frase: str ≤ 220, fonti: [int] ≥ 1}]
# tipo: truffa | cause | stipendi_in_ritardo | licenziamenti | annuncio_fantasma | crisi | altro
sezioni:  {dipendenti|clienti|notizie|community|ufficiali: [{frase: str ≤ 300, fonti: [int] ≥ 1}]}
```

### 6.3 Verifica in locale — `inquiry/fidelity.py`
`check(report, evidence) -> tuple[Report, list[str]]`:
- ogni frase senza fonti, o con un numero di fonte che non esiste, **si toglie**;
- numeri, cifre e date della frase devono comparire negli estratti citati; parole chiave degli allarmi («truffa»,
  «causa», «non pagati», …) devono comparire in almeno un estratto citato; altrimenti la frase si toglie.
  Confronto su testo normalizzato (minuscole, senza accenti, radice: «pagat», «licenzi», «truff»), con l'elenco
  delle radici in `inquiry/data/alarm_terms.yaml`; una prova in cui la radice ha una negazione entro 4 parole prima
  («non è una truffa», «nessun ritardo») **non** conferma l'allarme. Numeri: prima del confronto virgola e punto
  decimali si uniformano («3,4/5» = «3.4»); un numero che è un **conteggio delle fonti citate** («3 dipendenti
  dicono…») è ammesso se non supera il numero delle prove citate che lo confermano;
- un allarme con una sola fonte resta ma diventa «segnalazione isolata»; uno con sole prove `incerta` si toglie;
- data e sito accanto alla frase vengono **dalle prove**, mai dal modello;
- la finestra dice quante frasi sono state tolte («2 frasi tolte perché la fonte non le conferma»).
Se dopo la verifica il giudizio è vuoto: «Online si trova poco su questo soggetto» con l'elenco delle prove.

Il ruolo è istruito a non giudicare oltre le prove, a separare «molte recensioni dicono» da «una recensione dice», a
non scrivere nulla sulla vita privata. Il controllo vero è quello locale, non il prompt.

**Blocco → capo:** prima il browser visibile (§4.3, scelta 3B). Se il capo non risolve il controllo entro 3 minuti,
la fonte è `bloccata` e la finestra mostra il link e **«Incolla il testo»**: il capo apre la pagina nel suo browser,
copia ciò che vede e lo incolla (max 4 000 caratteri). Il testo passa dagli stessi filtri
delle altre prove (`sanitize_external`, vita privata, omonimi, nome della persona), si divide in estratti da 400
caratteri e diventa prove con `site`, `url` e data di oggi; «Rifai il giudizio» rifà solo la sintesi. Nessun programma risolve CAPTCHA: lo fa solo il capo (§10.3).

## 7. Privacy e limiti legali (una volta, chiari)

- **Dove stanno i dati:** solo nel database locale; nessun invio a terzi oltre a: motori di ricerca (le parole
  della domanda, compreso il nome del soggetto), i siti letti (una richiesta di pagina), l'AI (estratti
  pseudonimizzati). Nei registri del server niente estratti né nomi di persone.

Ogni fonte e ogni destinazione (i percorsi `inquiry/…` sono nuovi; i riusati con file:riga):

| Fonte o destinazione | Cosa riceve | Nome della persona? | Percorso nel codice | Controllo (test) |
|---|---|---|---|---|
| Motore per azienda/agenzia (ddgs, Tavily o Brave) | domande con nome, dominio, parole del §5 | **mai** | `collectors/search.py` → `ctx.search` = `websearch.get_backend()` (`websearch.py:105`) | backend finto: domande attese, nessun nome di persona |
| Motore per la persona | domande con nome + termine professionale | sì, **solo qui** | `collectors/person.py` → `ctx.search_person: DdgsBackend` (`websearch.py:26`) | con Tavily e Brave finti configurati non ricevono nulla della persona |
| Reddit API (credenziali del capo) | nome dell'azienda/agenzia | **mai** | `collectors/reddit.py` → `jobs/sources/reddit.py:18` `search_reddit` | client finto controlla le query |
| GDELT DOC 2.0 | nome dell'azienda/agenzia | **mai** | `collectors/news.py` | client finto controlla le query |
| Hacker News (Algolia) | nome dell'azienda | **mai** | `collectors/hn.py` | client finto controlla le query |
| Google Places (chiave del capo) | nome e città dell'azienda | **mai** | `collectors/places.py` → `companies/finders/places.py` (`api_key`, `quota_left`) | client finto; quota contata |
| GLEIF, VIES (T7) | nome dell'azienda; partita IVA | **mai** | `collectors/official.py`; `jobs/vat.py` solo se c'è | client finto; nessuna chiamata VIES senza T7 |
| Siti letti (httpx o browser, anche visibile in §4.3) | una richiesta di pagina per URL; nessun cookie né account | solo se l'URL è quello di un risultato | `collectors/pages.py`, `inquiry/handoff.py` → `webpolicy.safe_get`, `guard_requests`, `launch_chromium` | test di architettura: contesto vuoto, nessun `storage_state` |
| `POST /jobs/{id}/inquiry/paste` | testo incollato dal capo (resta in locale) | può contenerlo | `api/routes/inquiry.py` → stessi filtri delle prove | test con istruzioni, parole private e nome |
| AI (sintesi) | prove `Data.PUBLIC_TEXT` (`privacy/destination.py:19`) | **mai**: sostituito con `<PERSONA_1>` in `inquiry/synthesis.py` prima di `run_role` (`ai/runner.py:632`); `known_values` (`ai/runner.py:358`) non si tocca | `sanitize_external` (`privacy/sanitize.py:36`), poi `pseudonymize()` (`privacy/pseudonymize.py:34`) | il provider finto non riceve mai il nome, né in titoli né in estratti |
| Registro del server | sito, stato, conteggi | **mai** | `inquiry/service.py` | test sul registro |

`JobContact` resta «mai al provider AI» (`jobs/models.py:122`): il nome non parte, partono solo estratti pubblici
in cui è già stato sostituito. Le prove sono `Data.PUBLIC_TEXT`.

- **Persona:** casella spenta di serie. Domande ai motori sempre con un termine professionale (`"<nome>"
  recruiter`, `"<nome>" "<employer>"`, `"<nome>" truffa colloquio`). Si scartano in locale, prima dell'AI: siti di
  social personali (Facebook, Instagram, TikTok, X), elenchi telefonici e di indirizzi, e gli estratti con parole di
  vita privata (indirizzo, famiglia, figli, salute, malattia, religione, politica, orientamento) — elenco in
  `inquiry/data/private_terms.yaml`. Il nome va all'AI solo come `<PERSONA_1>`. Le prove della persona si cancellano
  con l'indagine; «Elimina indagine» nella finestra.
- **Base legale (riassunto onesto, non parere legale):** uso personale del capo (esenzione domestica del GDPR,
  art. 2.2.c) di informazioni professionali già pubbliche; si tengono solo estratti brevi con il link (citazione,
  art. 70 L. 633/1941), mai pagine copiate. Leggere siti che lo vietano viola le loro **condizioni d'uso** (contratto,
  non reato): il rischio è il blocco dell'indirizzo IP del capo o, in teoria, una diffida. Il capo l'ha accettato il
  07/12/2026. Aggirare un blocco tecnico invece no: per questo nessuno strumento di evasione.
- **Ritmo:** una richiesta alla volta per sito, ≥ 5 s tra due pagine dello stesso sito, max 3 pagine per sito per
  indagine, max 4 siti diversi in parallelo, niente nuovi tentativi automatici dopo un blocco (solo il passaggio al
  capo, che risolve lui il controllo nel browser visibile).

## 8. Interfaccia

- **Scheda annuncio** (`frontend/src/components/Jobs/JobDetail.tsx`): pulsante «Indaga su chi assume» accanto ai segnali dello scudo; se
  c'è un'indagine salvata, accanto la data e l'eventuale numero di allarmi («2 allarmi · 03/12»).
- **Finestra** (`frontend/src/components/Jobs/InquiryDialog.tsx`, ampia, scorrevole):
  1. Testa: soggetti con caselle (persona spenta), «Avvia» o «Aggiorna», data dell'indagine; in
     `in_attesa_conferma` la stima (ricerche, pagine, token) sopra «Avvia».
  2. Durante: barra di avanzamento con la riga del passo e l'elenco delle fonti che si accendono (letta, bloccata);
     per una fonte `attesa_capo` un avviso evidente: «Trustpilot chiede un controllo: risolvilo nella finestra del
     browser che si è aperta, poi la lettura continua da sola».
  3. **Giudizio** (max 5 righe) e **allarmi** con icona e colore della guida di stile (`docs/design/guida-stile.md`),
     «segnalazione isolata» in grigio.
  4. Sezioni a fisarmonica: Dipendenti · Clienti · Notizie e inchieste · Community · Dati ufficiali. Ogni frase
     con le fonti come piccoli link «Glassdoor · 03/2026»; voto medio del sito se c'è.
  5. «Fonti consultate»: tabella sito → stato (letta, vuota, bloccata con link e «Incolla il testo», saltata).
  6. «Prove» (chiuse di serie): estratti brevi con etichetta di corrispondenza («potrebbe riguardare un omonimo»).
- È una finestra nuova: Carlo la aggiunge al mockup collegato allo spec principale (variante F).

## 9. Costi per indagine

| Voce | Quanto | Note |
|---|---|---|
| Ricerche ai motori | 14 (azienda) + 8 (agenzia) + 6 (persona) | ddgs gratis; con Tavily o Brave contano sulla quota del mese già mostrata (§6.5 spec principale) |
| Pagine lette | ≤ 15 (≤ 3 per sito); Glassdoor, Indeed e Trustpilot sempre | rete del capo |
| Google Places | 1 ricerca + 1 dettaglio | solo con chiave, conta su `quota_left` |
| Token AI | ~6–9 mila in ingresso, ≤ 1,8 mila in uscita | una chiamata; modello economico; con un modello locale costo zero |
| Tempo | 1–3 minuti | tetto 3 minuti di raccolta automatica, più l'eventuale tempo del capo sui controlli (max 3 minuti per sito) |

Cache di 30 giorni per soggetto: lo stesso datore di lavoro in più annunci costa una sola volta.

## 10. Scelte del capo (07/12/2026)

1. **LinkedIn — 1A.** Non si legge mai in automatico: solo estratti dei motori e link, che il capo apre a mano col
   suo account. Nessun account secondario (le condizioni di LinkedIn vietano i profili finti).
2. **Lettura diretta — 2B.** Le pagine di Glassdoor, Indeed e Trustpilot si leggono **sempre**, oltre agli estratti
   dei motori: più dati, più tempo e più blocchi (rischio accettato). Con un 403 o un blocco: «fonte bloccata» e
   si passa al punto 3.
3. **Sito che blocca — 3B.** Si apre un browser visibile sulla pagina; il capo risolve lui il controllo e poi la
   lettura continua da sola (§4.3). Nessuno strumento di evasione: nessun programma tocca il controllo. Se il capo
   non c'è o chiude la finestra: dopo 3 minuti link e «Incolla il testo» (§6.3).

## 11. Tappe

Ogni tappa: una PR, subagent in un worktree, revisione del diff. Ore con **+0,5** per il giro del critico.

| Tappa | Contenuto | File | Ore |
|---|---|---|---|
| N1 | Tipi, soggetti, politica di rete, modelli (`InquirySubject`, `Inquiry`, prove) e migrazione, raccoglitori dai motori (azienda, agenzia, persona con `DdgsBackend`), Reddit, GDELT, HN, segnali locali, omonimi, filtro vita privata, `similar` pubblica in `jobs/reviews.py`, test di contratto e della privacy per raccoglitore | `inquiry/{__init__,types,subjects,policy,relevance,models}.py`, `inquiry/collectors/{search,person,reddit,news,hn,local}.py`, `inquiry/data/*.yaml`, `jobs/reviews.py`, migrazione (prossimo numero libero) | 13,5 + 0,5 = 14 |
| N2 | Pagine dirette sempre: Trustpilot, Glassdoor, Indeed col browser; Google Places, GLEIF, link Registro Imprese e Albo, VIES (se T7 è unita); rilevamento dei blocchi; passaggio al capo nel browser visibile (`handoff.py`); fixture con dati inventati (per Glassdoor e Indeed spesso solo la pagina di blocco: il rendimento vero si prova in N4) | `inquiry/collectors/{pages,trustpilot,glassdoor,indeed,places,official}.py`, `inquiry/handoff.py` | 13,5 + 0,5 = 14 |
| N3 | Ruolo `reputazione_soggetto`, sintesi con sostituzione del nome, verifica delle fonti (radici, negazioni, numeri), servizio con `in_attesa_conferma` e stima, lavoro con avanzamento, cache per soggetto, pulizia a 30 giorni, 4 route, «Incolla il testo» | `roles/reputazione_soggetto/`, `inquiry/{synthesis,fidelity,service}.py`, `inquiry/data/alarm_terms.yaml`, `api/routes/inquiry.py`, `api/main.py` | 11,5 + 0,5 = 12 |
| N4 | Pulsante e finestra (stima, attesa del capo, fonti, prove), E2E con backend finto, prova reale su 3 datori veri (azienda nota, agenzia, piccola impresa), documenti (architettura, roadmap) | `frontend/src/components/Jobs/{JobDetail,InquiryDialog}.tsx`, client generato, `frontend/tests/` | 7,5 + 0,5 = 8 |

**Totale 48 ore** (30 nella bozza, 36 dopo il giro 1; dopo il giro 2 i 46 stimati dal critico più 2 per la scelta
3B, cioè il browser visibile con l'attesa del capo, in N2). Ordine: N1 → (N2 ∥ N3, file disgiunti) → N4. N2 usa `jobs/vat.py` di T7 solo se esiste.

## 12. Test

- **Nessuna rete vera:** motori, siti, Reddit, Places e VIES finti (`httpx.MockTransport`, pagine HTML salvate
  come fixture con dati inventati); provider AI finto in `backend/tests/fakes/`.
- Contratto dei raccoglitori (§4.1) per ognuno; scadenza rispettata con un orologio finto.
- Blocchi: pagina Cloudflare, CAPTCHA, muro di accesso, 403, 429 → `bloccata`, nessun secondo tentativo sullo stesso
  sito, le altre fonti proseguono.
- Fedeltà: frase senza fonte, con fonte inesistente, con numero non presente nell'estratto, allarme con una sola
  fonte, allarme con sole prove `incerta` → tolti o declassati come in §6.3; «3,4/5» = «3.4»; conteggio delle fonti
  ammesso solo fino al numero di prove citate; negazione vicina che non conferma l'allarme.
- Privacy: il nome della persona non arriva al provider finto (solo `<PERSONA_1>`); con Tavily e Brave finti
  configurati, la persona usa solo `DdgsBackend`; Reddit, GDELT, HN, Places, GLEIF finti non ricevono mai il nome
  della persona; estratti con parole di vita privata e siti social scartati prima dell'AI; persona spenta di serie;
  nessun nome nei registri.
- Conferma del costo: con `confirm_cost` acceso il primo `POST` dà `in_attesa_conferma` con la stima e **nessuna**
  richiesta di rete; `confirmed=true` avvia il lavoro; con la conferma spenta si parte subito.
- Motore: domanda senza risultati = `vuota`, non blocco; limite di richieste o 2 errori di fila = `bloccata`.
- Passaggio al capo (3B): pagina finta bloccata che si sblocca dopo N letture → la lettura continua da sola;
  nessuna azione dell'automazione sulla pagina durante l'attesa (nessun clic, tasto o script); scadenza di 3 minuti
  con orologio finto → `bloccata` + link; le altre fonti intanto finiscono.
- Segnali locali: `JobMatch.labels` e `scam_flags` diventano prove `annuncio` senza ricalcolo; annuncio senza
  etichette = nessuna prova.
- **Profilo e annuncio vuoti:** senza azienda, senza dominio, senza partita IVA, senza persona, senza chiavi
  (Tavily, Brave, Reddit, Places) l'indagine funziona con ciò che c'è o dice cosa manca; mai un errore.
- Cache per soggetto: secondo clic entro 30 giorni non fa richieste; «Aggiorna» sì; stessa azienda da due annunci,
  una sola raccolta; accendere la persona dopo raccoglie solo la persona e rifà la sintesi.
- Motore bloccato (ddgs con errore o limite): `bloccata`, stop a quel backend, le altre fonti proseguono.
- Cancellazione: «Elimina indagine», annuncio o profilo cancellati → prove sparite; pulizia oltre 30 giorni.
- Due profili con la stessa azienda: nessuna prova condivisa.
- Incolla con istruzioni per l'AI o parole private: filtrato come le altre prove; negazioni («non è una truffa»).
- Test di architettura: il browser dell'indagine parte da `launch_chromium` senza profilo, cookie o accesso; nessun
  `storage_state` e nessuna pagina di `linkedin.com` letta.
- E2E: pulsante → avanzamento → giudizio con fonti cliccabili → fonte bloccata con «Incolla il testo».

## 13. Rischi

| Rischio | Cosa si fa |
|---|---|
| Glassdoor, Indeed e Trustpilot bloccano quasi sempre | Passaggio al capo nel browser visibile; estratti dei motori sempre; finestra onesta sulle fonti bloccate |
| Omonimi (stesso nome, altra azienda o persona) | Corrispondenza `certa/probabile/incerta`; `incerta` mai negli allarmi |
| Accusa ingiusta (una recensione arrabbiata) | «Segnalazione isolata» con una fonte; fedeltà sulle parole chiave |
| Estratti con istruzioni per l'AI | `sanitize_external`, come la reputazione |
| Siti che cambiano struttura | Lettori piccoli per sito; se l'estrazione non trova nulla → `vuota`, non errore |
| Blocco dell'IP del capo | Ritmo, tetti, stop al primo blocco; rischio accettato dal capo |
