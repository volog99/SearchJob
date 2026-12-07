# Funzioni utili prima del collaudo — Specifica

Data: 07/12/2026. Stato: **bozza, da approvare**. Ricerca di partenza (fonti, licenze, cose non verificate):
`docs/riuso/2026-12-07-ricerca-funzioni-utili.md`. Spec principale: `2026-11-08-searchjob-design.md` (§5 privacy,
§6.5 preferenze, §7.4 anti-truffa, §8.5 candidature). Regole: `AGENTS.md` (regole non negoziabili).

## 1. Scopo

Il capo ha approvato alle 09:07 del 07/12/2026 le funzioni consigliate da Carlo, da fare **prima del collaudo**;
alle 09:12 ha tolto la banca delle domande e aggiunto «Corsi e concorsi su misura». Restano 8 funzioni. Ognuna
**estende un modulo che esiste**: niente moduli doppi, niente dipendenze nuove, nessun campo del profilo obbligatorio
(un dato che manca dà «non verificabile» o un ripiego, mai un errore). Verso l'esterno escono solo dati non
personali (codice ISCO, partita IVA di un'azienda, parole di una ricerca); i testi verso l'AI cloud passano da
`privacy.pseudonymize()` tramite `ai.runner.run_role`. Nei test solo provider e connettori finti
(`backend/tests/fakes/`, `httpx.MockTransport`), nessuna chiamata di rete.

Numeri delle funzioni = posto nella classifica della ricerca. La 6 (benessere) non è stata scelta; la 9 è tolta.

| # | Funzione | Modulo esteso | Tappa |
|---|---|---|---|
| 1 | Contatti da `Connections.csv` di LinkedIn | `profiles/imports/`, `contacts/` | T1 |
| 2 | Stipendio di riferimento Eurostat | `offers/market.py`, `classifications/` | T2 |
| 3 | Competenze ESCO con nome e domanda dagli annunci | `affinity/`, `jobs/esco.py`, `courses/` | T3 |
| 4 | Lettura del contratto o dell'offerta | `offers/`, `jobs/ccnl.py` | T4 |
| 5 | Avvisi di sistema (scadenze, colloqui) | `notifications/` | T5 |
| 7 | Feed ICS in abbonamento, in locale | `applications/ics.py` | T6 |
| 8 | Affidabilità dell'azienda: VIES e Albo | `jobs/scam.py` (scudo) | T7 |
| N | Corsi e concorsi su misura | `courses/`, `jobs/requirements_check.py`, fonti `inpa`/`gu_concorsi` | T8, T9 |

## 2. Funzioni

### 2.1 (#1) Contatti da `Connections.csv` di LinkedIn
- **C'è già:** l'import dell'archivio LinkedIn (`profiles/imports/linkedin.py`) legge `Profile`, `Positions`,
  `Education`, `Skills`, `Languages`, `Certifications` e i propri recapiti, non le connessioni. La rubrica
  (`contacts/`, CRM in `contacts/crm.py`) ha `name`, `role`, `company_name`, `email`, `linkedin_url`; «Chi conosco
  qui» (`crm.known_at`) cerca per azienda.
- **Manca:** lettura di `Connections.csv` (dentro lo zip o da solo), anteprima e scelta, scrittura nella rubrica
  senza doppioni.
- **Contratto:** `profiles/imports/linkedin_connections.py` → `read_connections(data: bytes) -> list[LinkedInConnection]`
  (`first_name, last_name, url, email, company, position, connected_on`, tutti facoltativi). Il file ha righe di
  note prima dell'intestazione: si cerca la riga con `First Name`. `contacts/linkedin_import.py` →
  `import_connections(session, profile_id, rows, scope) -> ImportSummary(created, merged, skipped)`. Doppione =
  stesso `linkedin_url`, poi stessa email, poi stesso nome e azienda (le regole di unione dei contatti esistenti).
- **Dati e privacy:** dati di terzi caricati dall'utente: restano nel database locale, mai verso l'AI cloud né in
  un export; valgono `status=do_not_contact` e la scadenza dei contatti (`expires_at`). Il commento del campo
  `linkedin_url` («mai letto») diventa «inserito dall'utente o dal suo export».
- **Il cambio del 20/12/2026:** **non confermato**. Lo riportano siti secondari (Salesdorado, Windows Central,
  Tutkit, un post di un coach su LinkedIn): dal 20/12 l'export perderebbe email, azienda e ruolo. La guida ufficiale
  ([a566336](https://www.linkedin.com/help/linkedin/answer/a566336), letta il 07/12/2026) non ne parla ed elenca
  ancora nome, URL, email (solo se il contatto lo permette), azienda, ruolo, data. Costa zero: **il capo scarichi
  l'archivio prima del 20/12** e lo tenga; l'import funziona su un file scaricato in qualunque giorno. Se dopo il
  20/12 mancano `Company`/`Position`, l'import tiene nome e URL e lo dice nell'anteprima.
- **Test:** CSV finti con e senza righe di note, colonne mancanti, email vuote, doppioni, file vuoto, 5 MB+.

### 2.2 (#2) Stipendio di riferimento Eurostat
- **C'è già:** `offers/market.py` confronta l'offerta con gli annunci raccolti (≥ `MIN_ADS = 5`), altrimenti «non
  basta». Raccordo CP2021 → ISCO-08 in `classifications/`, gruppo ISCO dei mestieri ESCO in `jobs/esco.py`,
  netto da lordo in `jobs.net_monthly`.
- **Manca:** un numero ufficiale che risponde anche senza annunci.
- **Fonte (verificata il 07/12/2026):** API Eurostat senza chiave, tabella `earn_ses22_48`: guadagno lordo mensile
  medio per grande gruppo ISCO (1 cifra, `OC1`…`OC9`), Italia, anno 2022, aggiornata il 09/02/2026 (es. `OC2`,
  imprese ≥ 10 addetti: 3.172 €). Riuso: ammesso anche commerciale **citando la fonte**; se si trasformano i dati
  (netto stimato) va detto e va scritto che Eurostat non ne risponde ([copyright](https://ec.europa.eu/eurostat/help/copyright-notice)).
- **Contratto:** `offers/reference_pay.py` → `reference(isco: str | None) -> ReferencePay | None`
  (`group, label, gross_month, year, updated, source_url`); `Market` ottiene il campo facoltativo `reference`.
  Il codice ISCO viene dal titolo (`jobs/occupation.py` → ESCO) o da CP2021; senza codice: `None`, nessun errore.
- **Dati e privacy (migliore del minimo chiesto):** una sola richiesta scarica la tabella di **tutti** i gruppi per
  l'Italia, quindi non esce neppure il codice ISCO dell'utente. Cache locale in `data/cache/eurostat/` (nuovo
  `core/extcache.py`, file JSON con data, durata 365 giorni o finché `updated` non cambia); senza rete si usa la
  cache, senza cache non si mostra nulla.
- **Interfaccia:** riga sotto il confronto di mercato: «Media ufficiale 2022 in Italia, professioni intellettuali:
  3.172 € lordi al mese (Eurostat). Netto stimato da SearchJob: …». Nota fissa: dato del 2022, non rivalutato.
- **Test:** risposta JSON-stat finta (anche con valori nulli e `OC0` assente), cache fresca e scaduta, rete giù.

### 2.3 (#3) Competenze ESCO con nome e domanda dagli annunci
- **C'è già:** model2vec (`affinity/model.py`, `potion-multilingual-128M`, codificatore finto
  `tests/fakes/fake_encoder.py`); file ESCO facoltativi in `data/esco/` con relazioni mestiere-competenza
  (`esco.load_relations`); lacune ricorrenti con corsi (`jobs/learning.recurring_gaps`); requisiti per regole
  (`jobs/requirements.py`).
- **Manca:** l'elenco deterministico «le competenze più richieste per la tua mansione negli annunci raccolti, quali
  hai, quali no, con il corso».
- **Metodo (idea di esco-skill-extractor e Nesta, MIT, riscritto):** frasi dei requisiti → vettori model2vec →
  coseno con le etichette delle competenze ESCO (vettori calcolati una volta e salvati in `data/esco/vectors/`) →
  sopra soglia (da tarare sui test, di partenza 0,55) la competenza è citata. Le competenze del profilo
  (`sheet.skills`, `attestati`) si mappano allo stesso modo. Niente torch, niente modelli nuovi.
- **Contratto:** `affinity/skills.py` → `skills_in(text) -> list[SkillHit(uri, label, score)]`;
  `skill_demand(session, profile, days=60) -> list[SkillDemand(uri, label, count, have: bool, course_query)]`.
  `course_query` è la stringa che `courses.search` già usa: il collegamento ai corsi non duplica nulla.
- **Dati e privacy:** tutto in locale, nessuna chiamata. Senza file ESCO o senza modello: lista vuota e un avviso
  «scarica ESCO / il modello locale», come oggi.
- **Interfaccia:** scheda «Competenze richieste» accanto alle lacune (`Profile/Gaps.tsx`): barra per competenza,
  «ce l'hai» / «manca» / «Trova un corso».
- **Test:** codificatore finto, mini-file ESCO finti in `tests/`, soglia ai bordi, profilo vuoto, nessun annuncio.

### 2.4 (#4) Lettura del contratto o della lettera d'offerta
- **C'è già:** `offers/` (dati dell'offerta in `OfferDetails`: `ral`, `contratto`, `prova_giorni`, `orario`…;
  trattativa in `negotiate.py`), minimi CCNL (`jobs/ccnl.py`, `jobs/data/minimi.yaml`, `minimum_status`), regole di
  legge (`jobs/data/legal_it.yaml`), lettura dei documenti caricati (`documents/`), verifica di fedeltà.
- **Manca:** leggere il testo del contratto e dire, clausola per clausola, cosa c'è, cosa manca e cosa non torna.
- **Contratto:** ruolo nuovo `roles/lettore_contratto/` (estrae in JSON tipizzato: livello e CCNL, RAL e mensilità,
  prova, preavviso, orario settimanale, sede e trasferte, durata se a termine, non concorrenza con durata, luogo e
  compenso, patto di stabilità, ferie, welfare); `offers/contract.py` → `review(session, app, document_id) ->
  ContractReview(items: list[ClauseCheck(name, found, value, status: ok|attenzione|manca|non_verificabile, rule,
  source)])`. Il confronto è **senza AI**: regole in `offers/data/contratto_regole.yaml`, ognuna con fonte e data
  (es. prova al massimo 6 mesi, D.Lgs. 104/2022 art. 7; non concorrenza scritta e pagata, art. 2125 c.c.; ferie
  almeno 4 settimane e media di 48 ore, D.Lgs. 66/2003; minimo del livello da `minimi.yaml`). Le cifre di legge si
  ricontrollano sulle fonti nella tappa. Un elemento assente si dice «non trovato nel testo: chiedilo», mai «illegale».
- **Dati e privacy:** solo documenti di tipo offerta o contratto; un documento d'identità (MRZ o tipo
  `identita`) è **rifiutato**, mai allegato. Il testo passa da `strip_identity` e poi da `run_role`, che pseudonimizza
  prima del cloud; con il modello locale attivo l'instradamento esistente (`privacy.route`) lo tiene sul PC. Il
  verdetto finisce sempre con «fallo vedere a un CAF, a un sindacato o a un consulente del lavoro».
- **Test:** provider finto con JSON di contratti finti (prova di 8 mesi, non concorrenza senza compenso, RAL sotto
  il minimo, campi vuoti); documento d'identità rifiutato; nessun testo in chiaro verso il provider finto cloud.

### 2.5 (#5) Avvisi di sistema per scadenze e colloqui
- **C'è già:** `notifications.notify` (in app, deduplica 24 ore, interruttore per tipo in `notify_events`), la
  campanella `Notices/NoticesButton.tsx`, le scadenze (`jobs/deadlines.deadline_todo`), `Application.interview_at`,
  i lavori periodici (`core/tasks.register_periodic`). L'app gira sul PC (`uv`, `Avvia SearchJob.bat`).
- **Manca:** avvisi fuori dalla pagina e i promemoria «colloquio domani», «scade tra N giorni».
- **Contratto:** `notifications/reminders.py` (lavoro periodico, una volta l'ora: colloqui entro 24 ore, scadenze di
  annunci salvati, bozze e concorsi seguiti entro N giorni, solleciti) chiama `notify` con i tipi nuovi `colloquio`
  e `scadenza`. `notifications/system.py` → `show(title, body) -> bool`: Windows con un processo PowerShell e le API
  di sistema già installate, macOS `osascript`, Linux `notify-send`; se il comando non c'è, `False` e nulla si rompe.
  `notify_events[kind]` ottiene `sistema: bool` accanto ad `app`. Nel browser: `Notification` di serie, chiesta
  con un clic in Impostazioni › Notifiche, solo a pagina aperta.
- **Dati e privacy:** solo in locale. **Niente ntfy pubblico** né push via server; i testi restano brevi (titolo
  dell'annuncio, ora), mai dati del profilo.
- **Test:** orologio finto; `system.show` con un esecutore finto (nessun processo vero); evento spento = nessun
  avviso; profilo senza candidature.

### 2.6 (#7) Feed ICS in abbonamento, servito in locale
- **C'è già:** `applications/ics.py` scrive a mano un evento RFC 5545 (con `VTIMEZONE` Europa/Roma), esposto da
  `GET …/applications/{id}/interview.ics`.
- **Manca:** un calendario unico che si aggiorna da solo.
- **Contratto:** `applications/calendar_feed.py` → `feed(session, profile) -> str` con colloqui, scadenze di
  annunci salvati e concorsi seguiti, solleciti; `UID` stabile per oggetto, così il calendario aggiorna e non
  duplica. Rotta `GET /calendar/{token}.ics` (file nuovo `api/routes/calendar_feed.py`) senza accesso ma con un
  token lungo e casuale; nel database c'è solo la sua impronta (`settings`), «Rigenera» lo revoca.
- **Dati e privacy:** servito su `localhost`, come il resto dell'app: si abbona un calendario **sul PC** (Outlook,
  Thunderbird). Google Calendar e il telefono non arrivano a `localhost`: resta il «Scarica tutto in .ics».
  Nessun dato del profilo nel feed oltre a titolo, azienda, luogo e link interno.
- **Test:** feed con zero e più eventi, piegatura delle righe, `UID` stabili, token sbagliato = 404, rigenera.

### 2.7 (#8) Affidabilità dell'azienda: VIES e Albo delle agenzie
- **C'è già:** lo scudo a regole (`jobs/scam.py`: stipendio fuori scala, email, marchi, dominio ufficiale), la
  reputazione (`jobs/reputation.py`), l'elenco delle agenzie lette dalle sitemap (`jobs/data/agencies.yaml`).
- **Manca:** il controllo della partita IVA e il rimando all'Albo.
- **Fonte (verificata il 07/12/2026):** `GET https://ec.europa.eu/taxation_customs/vies/rest-api/ms/IT/vat/{numero}`
  risponde senza chiave con `isValid`, `name`, `address`, `userError`. Limiti di traffico non documentati; errori
  `MS_MAX_CONCURRENT_REQ` / `MS_UNAVAILABLE` = «servizio occupato», non un esito.
- **Contratto:** `jobs/vat.py` → `find_vat(text) -> str | None` (11 cifre vicine a «P.IVA», con la cifra di
  controllo italiana verificata in locale, così un numero sbagliato non esce nemmeno); `check_vat(vat) -> VatCheck
  (status: attiva|non_attiva|non_trovata|occupato, name, city, checked_at)`, cache 30 giorni in `core/extcache.py`.
  Nome VIES lontano dall'azienda dell'annuncio → segnale informativo «nome diverso». **«Non trovata» ≠ truffa.**
- **Albo:** se l'annuncio è di un'agenzia (in `agencies.yaml` o testo «agenzia per il lavoro», «somministrazione»),
  link all'Albo informatico del Ministero del Lavoro (`https://politicheattive.lavoro.gov.it/albi-informatici/`,
  indicato da lavoro.gov.it) con il nome dell'agenzia da copiare: la ricerca è un modulo web, non si legge in automatico.
- **Dati e privacy:** a VIES va solo la partita IVA di un'azienda, **al clic** su «Controlla la partita IVA» nella
  scheda dell'annuncio, mai dati dell'utente.
- **Test:** cifra di controllo, testi con più numeri, risposte VIES finte (valida, non valida, occupato, rete giù).

### 2.8 (N) Corsi e concorsi su misura (aggiunta del capo, 07/12/2026 09:12)

**Corsi** — si estende `courses/` (oggi: corsi gratuiti o finanziati per una lacuna, ricerca web al clic con solo
lacuna e regione, cache 30 giorni, riassunto AI al clic con `lettore_corsi`, ripiego `data-static/corsi.yaml`).
- **Manca:** corsi a pagamento; proposte attive per il profilo e gli annunci bersaglio (non solo per una lacuna);
  punteggio; filtro gratis/a pagamento e tetto di spesa.
- **Contratto:** `courses/search.py` cerca anche senza «gratuito» quando il filtro lo permette; `CourseResult`
  ottiene `price_eur`, `hours`, `mode` (online|presenza|misto), `place`, `certificate` (riconosciuto: ITS, IFTS,
  qualifica regionale, ente certificatore noto), `kind` (lacuna|proposta), tutti facoltativi; le cifre vengono da
  regole sul testo e, se il capo ha chiesto il riassunto, dal riassunto. `courses/score.py` → `score(item, ctx) ->
  CourseScore(total, parts)` con pesi in YAML: pertinenza (coseno model2vec tra corso e competenze mancanti di T3),
  prezzo, durata, modalità (online o presenza entro la distanza del profilo), certificato, scadenza delle
  iscrizioni (scaduta = esclusa). Un dato assente vale neutro, mai zero. `courses/suggest.py` → `suggest(session,
  profile) -> list[CourseItem]`: le prime 5 competenze «manca» di `skill_demand` diventano ricerche, al clic su
  «Proponi corsi» o una volta a settimana se l'utente lo accende. Preferenze facoltative in `Preferences`:
  `courses_free_only` e `courses_budget_eur` (vuoto = come deciso nella scelta 1).
- **Fonti (cercate il 07/12/2026):** si riusa il motore di ricerca esistente (`jobs/websearch.py`, ddgs o chiavi
  dell'utente), con le regole di `jobs/webpolicy`. **Coursera:** i termini (in vigore dal 01/01/2026) vietano lo
  scraping senza consenso scritto → solo un link «cerca su Coursera» con la competenza. **edX:** API del catalogo
  solo con credenziali da partner → solo link. **Federica:** nessuna API o feed trovati → solo link. **GOL e
  Regioni:** nessun catalogo nazionale aperto; le Regioni pubblicano PDF o portali → li trova la ricerca web come
  oggi (domini `regione.*.it` preferiti). Esempio di dati aperti: corsi del Comune di Milano (CSV, CC BY 4.0,
  aggiornato il 13/11/2026), utile solo a chi è lì: non si integra ora. **Fondi interprofessionali:** finanziano la
  formazione dei dipendenti tramite l'azienda, non di chi cerca lavoro → fuori.

**Concorsi** — fonti `jobs/sources/inpa.py` e `gu_concorsi.py`; requisiti a regole (`jobs/requirements.py`) e
confronto con la scheda (`jobs/requirements_check.py`: oggi patente, titolo, lingua, con `ok|missing|unknown`).
- **Manca:** una vista dedicata e i requisiti tipici dei bandi.
- **Contratto:** `requirements_rules.yaml` e `check_requirement` ottengono `eta` (limite d'età contro
  `basics.birthDate`), `cittadinanza`, `albo` (iscrizione a un ordine o albo); la scheda ottiene i campi facoltativi
  `basics.citizenship` e `albi: list[Albo(nome, provincia, numero)]`. Esito mostrato: `ok` = «puoi partecipare»,
  `missing` = «manca X», `unknown` = «non verificabile» (anche quando il dato del profilo manca, come il titolo
  di studio di inPA che sta in un PDF chiuso da robots.txt). `jobs/concorsi.py` → `list_concorsi(session, profile,
  filters) -> list[ConcorsoRow(job_id, ente, titolo, scadenza, requisiti, esito)]`. Se le regole non trovano requisiti,
  «Leggi i requisiti con l'AI» al clic: il testo del bando va al ruolo `estrattore` con `pseudonymize`; il
  confronto con il profilo resta in locale.
- **Interfaccia:** scheda «Concorsi» nella pagina Annunci (filtro per scadenza ed esito); «Segui» = salva
  l'annuncio, così le scadenze entrano negli avvisi (T5) e nel feed ICS (T6) senza codice in più. Prima della tappa
  Carlo aggiunge la scheda al mockup collegato allo spec principale.
- **Test:** bandi finti con età massima, cittadinanza UE, albo; profilo vuoto = tutto «non verificabile».

## 3. Rischi

| Rischio | Cosa si fa |
|---|---|
| LinkedIn toglie azienda e ruolo dall'export | Scaricare ora l'archivio; l'import regge colonne mancanti |
| Eurostat 2022 e solo 9 gruppi: numero vecchio e grossolano | Anno e gruppo sempre scritti; resta un riferimento, non il verdetto |
| Soglia ESCO sbagliata: competenze false o perse | Soglia in YAML, tarata su 20 annunci veri nel collaudo; si mostra il punteggio |
| Il contratto letto male dall'AI | Confronto a regole, valori citati dal testo, fedeltà, rimando a CAF o sindacato |
| Cifre di legge sbagliate o cambiate | Ogni regola con fonte e data; ricontrollo nella tappa; `legal_it.yaml` come modello |
| Notifiche di Windows diverse tra versioni | `show` torna `False` senza errore; resta l'avviso in app |
| VIES occupato o lento | Al clic, cache 30 giorni, esito «occupato» separato |
| Prezzi e durate dei corsi non scritti nei risultati | Valore neutro nel punteggio, «non indicato» a schermo |
| Coursera/edX: termini che vietano la lettura automatica | Solo link precompilati, nessuna lettura |
| Migrazioni 0114 doppie nelle PR aperte #212 e #209 | Le tappe con migrazione partono dopo le loro unioni, una alla volta |

## 4. Riuso e licenze

| Pezzo | Origine | Licenza | Come |
|---|---|---|---|
| Frase → vettore → coseno con ESCO | esco-skill-extractor (KonstantinosPetrakis), Nesta ojd_daps_skills | MIT | idea riscritta con model2vec; nessuna riga copiata, quindi niente in `third_party/` |
| Etichette e relazioni ESCO | Commissione europea | uso libero con citazione (già in `data/esco/`) | file facoltativi, non nel repo |
| Tabella `earn_ses22_48` | Eurostat | riuso con citazione della fonte, modifiche dichiarate | dati scaricati a runtime in cache |
| VIES REST | Commissione europea | servizio pubblico | chiamata diretta, una partita IVA alla volta |
| Writer ICS | `applications/ics.py` (nostro) | AGPL-3.0 | esteso |
| Colonne di `Connections.csv` | guida LinkedIn | — | formato, nessun codice |
| Regole su contratti | c.c., D.Lgs. 104/2022, D.Lgs. 66/2003, CCNL | norme pubbliche | YAML con fonte |

Nessun codice da copiare: se in una tappa serve copiarne, va in `third_party/<progetto>/` con `LICENSE` e
`SOURCE.md`, e il file adattato porta in cima `# Adattato da <progetto>/<percorso>`. Nessuna dipendenza nuova.

## 5. Tappe

Una PR per tappa, subagent `esecutore-tappa` in un worktree, revisione indipendente prima di unire. Ore = lavoro
stimato + 30 minuti per giro del critico previsto. File generati del client (`frontend/src/client/*.gen.ts`,
`index.ts`) si rigenerano dopo l'unione di `main`: non contano come conflitto.

| Tappa | Cosa | File toccati (principali) | Ore (lavoro + critico) |
|---|---|---|---|
| T1 | #1 Connections.csv | `profiles/imports/linkedin.py`, `profiles/imports/linkedin_connections.py` (nuovo), `contacts/linkedin_import.py` (nuovo), `api/routes/profile_import.py`, `Profile/ImportDialog.tsx` | 4 + 0,5 = 4,5 |
| T2 | #2 Eurostat + cache esterna | `core/extcache.py` (nuovo), `offers/reference_pay.py` (nuovo), `offers/market.py`, `Offers/OfferPage.tsx` | 4 + 0,5 = 4,5 |
| T3 | #3 Competenze ESCO | `affinity/skills.py` (nuovo), `affinity/api.py`, `jobs/esco.py`, `Profile/SkillDemand.tsx` (nuovo), `Profile/Gaps.tsx` | 6 + 1 = 7 |
| T4 | #4 Contratto | `roles/lettore_contratto/` (nuovo), `offers/contract.py` (nuovo), `offers/data/contratto_regole.yaml` (nuovo), `offers/models.py`, migrazione, `api/routes/offers.py`, `Offers/ContractReview.tsx` (nuovo) | 7 + 1 = 8 |
| T5 | #5 Avvisi di sistema | `notifications/reminders.py`, `notifications/system.py` (nuovi), `notifications/service.py`, `Notices/NoticesButton.tsx`, `Settings/fields/notifiche.ts` | 5 + 0,5 = 5,5 |
| T6 | #7 Feed ICS | `applications/calendar_feed.py` (nuovo), `applications/ics.py`, `api/routes/calendar_feed.py` (nuovo), `api/main.py`, `settings/models.py`, migrazione, `Settings/fields/generale.ts` | 4 + 0,5 = 4,5 |
| T7 | #8 VIES e Albo | `jobs/vat.py` (nuovo), `jobs/data/agencies.yaml`, `api/routes/jobs.py`, `Jobs/JobDetail.tsx` | 3,5 + 0,5 = 4 |
| T8 | N Corsi su misura | `courses/search.py`, `courses/models.py`, `courses/score.py`, `courses/suggest.py` (nuovi), `courses/data/pesi.yaml` (nuovo), migrazione, `profiles/preferences.py`, `api/routes/courses.py`, componenti dei corsi in `Profile/` | 7 + 1 = 8 |
| T9 | N Concorsi | `jobs/concorsi.py` (nuovo), `jobs/requirements_check.py`, `jobs/data/requirements_rules.yaml`, `profiles/sheet.py`, `api/routes/concorsi.py` (nuovo), `api/main.py`, `routes/_layout/annunci.tsx`, `Jobs/Concorsi.tsx` (nuovo) | 6 + 1 = 7 |
| | **Totale** | | **53 ore** |

**Attese (controllate con `gh pr list` il 07/12/2026, PR aperte #206, #207, #209–#212, #214, #215):**
- **T1** aspetta **#207** (cambia `contacts/service.py` e `ingest.py`: l'import usa le stesse regole di unione).
- **T4, T6, T8** hanno una migrazione: aspettano **#212** e **#209** (tutte e due creano `0114_…`), poi vanno una
  alla volta, ciascuna con il numero libero dopo l'unione della precedente.
- **T6** aspetta anche **#212** (`settings/models.py`) e **#211** (`api/main.py`); **T9** aspetta **#211**
  (`api/main.py`); T6 e T9 toccano entrambe `api/main.py`: una dopo l'altra.
- **T7** aspetta **T2** (`core/extcache.py`); **T8** aspetta **T3** (`skill_demand`) e la migrazione di T4.
- Si possono fare subito e in parallelo, su file disgiunti: **T2, T3, T5**; poi T1 (dopo #207) e T7 (dopo T2).
- Ordine proposto: ondata 1 T2, T3, T5 · ondata 2 T1, T7, T9, T4 · ondata 3 T8, T6.

## 6. Scelte per il capo

1. **Tetto di spesa per i corsi a pagamento.** (a) nessun tetto; **(b) tetto impostabile in Preferenze, vuoto =
   nessun tetto (consigliata)**: chi paga sceglie quanto, chi non lo imposta vede tutto con il prezzo; (c) solo
   corsi gratuiti di serie, quelli a pagamento con un interruttore.
2. **Quali connessioni LinkedIn entrano nella rubrica.** (a) tutte; **(b) tutte, ma marcate «Rete LinkedIn» e
   nascoste dalla vista normale finché non servono a «Chi conosco qui» (consigliata)**: la rubrica resta pulita e
   nessun contatto si perde; (c) solo quelle che lavorano in aziende già presenti tra annunci e candidature.
3. **Avvisi fuori dall'app.** (a) solo notifiche del browser a pagina aperta; **(b) browser e notifiche del sistema
   operativo, ognuna spegnibile per tipo (consigliata)**: avvisano anche a browser chiuso, senza server esterni;
   (c) tutto spento di serie, si accende in Impostazioni.

## 7. Scartate

- **#9 Banca delle domande di colloquio:** tolta dal capo il 07/12/2026.
- Lettura automatica dei cataloghi Coursera, edX e Federica: termini d'uso o assenza di API (§2.8); solo link.
- Server ntfy pubblico per gli avvisi: escluso dall'incarico (i testi uscirebbero dal PC).

Idea approvata dal capo il 07/12/2026 (le 8 funzioni consigliate da Carlo)
