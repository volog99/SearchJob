# Funzioni utili prima del collaudo — Specifica

Data: 07/12/2026. Stato: **bozza, da approvare**. Ricerca di partenza (fonti, licenze, cose non verificate):
`docs/riuso/2026-12-07-ricerca-funzioni-utili.md`. Spec principale: `2026-11-08-searchjob-design.md` (§5 privacy,
§6.5 preferenze, §7.4 anti-truffa, §8.5 candidature). Regole: `AGENTS.md` (regole non negoziabili).

## 1. Scopo

Il capo ha approvato alle 09:07 del 07/12/2026 le funzioni consigliate da Carlo, da fare **prima del collaudo**;
alle 09:12 ha tolto la banca delle domande e aggiunto «Corsi e concorsi su misura». Restano 8 funzioni. Ognuna
**estende un modulo che esiste**: niente moduli doppi, niente dipendenze nuove, nessun campo del profilo obbligatorio
(un dato che manca dà «non verificabile» o un ripiego, mai un errore). Dato per dato, con i percorsi reali nel codice, in §5bis. Verso l'esterno escono solo dati non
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
| A | Andamento: imbuto, metriche, confronto ogni 14 giorni (richiesta di Carlo, 07/12/2026: il capo vuole più dati) | `insights/`, pagina `/statistiche` | T10a, T10b |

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
  `import_connections(session, profile_id, rows, scope) -> ImportSummary(created, merged, skipped)`.
- **L'invariante cambia (oggi non è vero):** `upsert_contact` (`contacts/service.py:84-85`) solleva
  `ValueError("Serve almeno un'email o un telefono")` e `Contact` lo dichiara (`contacts/models.py:15`); quasi nessuna
  connessione ha l'email e il telefono non c'è mai. La regola nuova: **un contatto con `origin=linkedin` è valido
  con l'URL del profilo, oppure con nome più azienda, anche senza email né telefono**; per ogni altra origine resta
  «email o telefono». La modifica sta in `contacts/service.py` (il controllo diventa una funzione `is_valid(values,
  origin)`); **migrazione esplicita**: `Contact` non ha il campo `origin` (esiste solo in `ContactLink`, `contacts/models.py:47`), quindi T1 aggiunge `Contact.origin` (str, default `manuale`) con una migrazione, nella fila delle migrazioni (§5 Attese). I campi
  `email` e `phone` sono già facoltativi nel modello. I chiamanti che presuppongono un recapito (invio,
  `blocked_reason`, `draft_email`) devono dire «nessun recapito» invece di fallire: si controllano uno a uno nella
  tappa.
- **Doppioni (regola nuova per `origin=linkedin`):** `find()` oggi usa solo email e telefono
  (`contacts/service.py:60-71`) e nome con azienda è solo una proposta di unione (`service.py:109-122`). Per l'import
  si aggiunge `find_linkedin`: stesso `linkedin_url` (normalizzato), poi stessa email, poi stesso nome e azienda;
  gli altri percorsi non cambiano.
- **Scadenza:** le connessioni importate hanno `expires_at=None` (permanenti, come i contatti inseriti a mano) e si
  cancellano in blocco con «Rimuovi la rete LinkedIn»; non valgono le scadenze dei contatti di annuncio.
- **Dati e privacy:** dati di terzi caricati dall'utente: restano nel database locale e non escono in un export; valgono
  `status=do_not_contact` e la cancellazione in blocco. Il commento del campo `linkedin_url` («mai letto») diventa
  «inserito dall'utente o dal suo export». **La regola, scritta giusta:** **nome e cognome di un contatto non vanno
  mai al cloud** (si pseudonimizzano sempre: oltre ai `known_values` del profilo, il nome del contatto scelto entra
  nei valori noti della chiamata, così anche un `motivo` che lo cita esce mascherato); **azienda e ruolo vanno al
  Copywriter solo quando il capo sceglie quel contatto** (`actions.draft_email`, `crm.referral_draft`) e solo dopo
  `pseudonymize` in `run_role`; l'email del contatto non entra mai nel payload. Quello è l'uso previsto
  della «segnalazione», quindi non si dice «mai verso l'AI cloud». Tabella completa in §5bis.
- **Strumento MCP `contatti`:** `api/mcp_server/read_tools.py:155-165` restituisce a un client MCP esterno (un'AI) nome, ruolo, azienda, email e telefono dei contatti (`list_contacts`, `api/routes/contacts.py:139-147`): contro la regola di `contacts/models.py:1` («mai al provider AI») e la scelta 2(b). **Regola di T1:** **prima correzione di T1, difetto già in `main`:** di serie, per tutti i contatti, `contatti` non restituisce `email` né `telefono` (solo `ha_email`/`ha_telefono`); si includono solo con `con_recapiti=true`, che segue lo schema di `appunti(..., confirm)`: vale solo dopo la conferma esplicita del capo nel client MCP (descrizione dello strumento e test), mai decisa dall'AI da sola; senza conferma, solo `ha_email`/`ha_telefono`. Inoltre di serie `contatti` e `list_contacts` **escludono** i contatti `origin=linkedin` nascosti; si includono solo con un parametro esplicito (`rete_linkedin=true`) e anche allora nome e cognome escono **pseudonimizzati**. Riga in §5bis.
- **Scelta 2(b):** il segno «Rete LinkedIn» è un valore `origin="linkedin"` del contatto (e di `ContactLink`) e
  nasconde la riga dalla vista normale: T1 tocca la vista dei contatti (vedi Attese).
- **Il cambio del 20/12/2026:** **non confermato**. Lo riportano siti secondari (Salesdorado, Windows Central,
  Tutkit, un post di un coach su LinkedIn): dal 20/12 l'export perderebbe email, azienda e ruolo. La guida ufficiale
  ([a566336](https://www.linkedin.com/help/linkedin/answer/a566336), letta il 07/12/2026) non ne parla ed elenca
  ancora nome, URL, email (solo se il contatto lo permette), azienda, ruolo, data. Costa zero: **il capo scarichi
  l'archivio prima del 20/12** e lo tenga; l'import funziona su un file scaricato in qualunque giorno. Se dopo il
  20/12 mancano `Company`/`Position`, l'import tiene nome e URL e lo dice nell'anteprima.
- **Test:** CSV finti con e senza righe di note, colonne mancanti, email vuote, doppioni, file vuoto, 5 MB+;
  connessione senza email né telefono importata; **profilo vuoto** (senza URL e senza azienda) scartato e contato in
  `skipped`; contatto non LinkedIn senza recapiti ancora rifiutato; migrazione di `Contact.origin` (default `manuale` sui contatti esistenti); **MCP:** `contatti()` di serie senza `email` né `telefono` per tutti i contatti, con `con_recapiti=true` senza la conferma esplicita del capo resta senza recapiti (come `appunti` senza `confirm`), con la conferma li restituisce; contatto LinkedIn importato, `contatti()` di serie non lo restituisce; con il parametro esplicito lo restituisce con nome e cognome pseudonimizzati; provider finto: il payload della segnalazione non
  contiene nome, cognome né email del contatto, e un `motivo` che cita il nome esce mascherato.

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
  **Conversione al netto:** il dato è il guadagno del mese di ottobre, senza mensilità aggiuntive, mentre
  `net_monthly` (`jobs/salary.py:114`) vuole la RAL: si usa RAL = lordo mese × 12 con `months=12`, e lo si scrive a
  schermo («stima: lordo del mese × 12»). Test della conversione.
- **Da ricontrollare nella tappa:** contenuto e dimensioni di `earn_ses22_48` (`OC0`…`OC9`, `sizeclas`) non sono
  stati riaperti dopo la ricerca.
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
  coseno con le etichette delle competenze ESCO (vettori calcolati in un task in background al primo uso e salvati
  in `data/esco/vectors/<impronta dei file ESCO>/`: se i file cambiano, cambia la cartella e si ricalcola) →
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
  ContractReview(items: list[ClauseCheck(name, found, value, quote, status: ok|attenzione|manca|non_verificabile,
  rule, source)])`. **Fedeltà verificabile:** `quote` è la citazione del testo; in locale, ripristinata dai
  pseudonimi, deve comparire nel testo del documento, altrimenti la voce passa a `non_verificabile`. **Perché un
  ruolo nuovo:** `roles/analista_documenti` (`documents/ingest.py:28`) legge ogni documento caricato e propone
  modifiche alla scheda; `lettore_contratto` non tocca la scheda e produce solo il JSON per il confronto. Il
  caricamento di un documento scelto per la lettura del contratto **salta `analista_documenti`** (da verificare
  nella tappa che non resti una seconda chiamata AI né patch sulla scheda). Il confronto è **senza AI**: regole in `offers/data/contratto_regole.yaml`, ognuna con fonte e data
  (es. prova al massimo 6 mesi, D.Lgs. 104/2022 art. 7; non concorrenza scritta e pagata, art. 2125 c.c.; ferie
  almeno 4 settimane e media di 48 ore, D.Lgs. 66/2003; minimo del livello da `minimi.yaml`). Le cifre di legge si
  ricontrollano sulle fonti nella tappa. Un elemento assente si dice «non trovato nel testo: chiedilo», mai «illegale».
- **Dati e privacy:** in `documents/data/tipi.yaml` non c'è un tipo «lettera d'offerta» (solo «Contratto di lavoro
  (UNILAV)», r. 37-40): si aggiunge il tipo «Lettera d'offerta / proposta di assunzione». Si accetta il documento
  scelto dall'utente di tipo contratto, offerta o lettera; un documento d'identità (MRZ o tipo `identita`) e i
  documenti sanitari sono **rifiutati**, mai allegati; il caso `dubbio` di `documents/consent.py` segue il flusso di
  conferma esistente. Il testo va a `run_role`, che pseudonimizza prima del cloud (`pseudonymize` copre il codice
  fiscale e le date di nascita dell'UNILAV): `strip_identity` si usa **solo** se il documento è `dubbio`, perché
  toglie i valori dopo «indirizzo:» e «residenza:» e quindi anche la sede di lavoro che serve all'estrattore. Con il
  modello locale attivo l'instradamento esistente (`privacy.route`) lo tiene sul PC. Il verdetto finisce sempre con
  «fallo vedere a un CAF, a un sindacato o a un consulente del lavoro».
- **Test:** provider finto con JSON di contratti finti (prova di 8 mesi, non concorrenza senza compenso, RAL sotto
  il minimo, campi vuoti); documento d'identità e sanitario rifiutati; lettera d'offerta accettata; citazione
  inventata = `non_verificabile`; nessun testo in chiaro (codice fiscale, nascita) verso il provider finto cloud.

### 2.5 (#5) Avvisi di sistema per scadenze e colloqui
- **C'è già:** `notifications.notify` (in app, deduplica 24 ore, interruttore per tipo in `notify_events`), la
  campanella `Notices/NoticesButton.tsx`, le scadenze (`jobs/deadlines.deadline_todo`), `Application.interview_at`,
  i lavori periodici (`core/tasks.register_periodic`). L'app gira sul PC (`uv`, `Avvia SearchJob.bat`).
- **Manca:** avvisi fuori dalla pagina e i promemoria «colloquio domani», «scade tra N giorni».
- **Contratto:** `notifications/reminders.py` (lavoro periodico, una volta l'ora: colloqui entro 24 ore, scadenze di
  annunci salvati, bozze e concorsi seguiti entro N giorni) chiama `notify` con i tipi nuovi `colloquio` e
  `scadenza`. **I solleciti non entrano** in `reminders.py`: li notifica già `applications/followup.py:92`, e gli
  obblighi `obligations/service.py:84`; doppioni evitati. Il canale `sistema` si aggancia a `notify()`, quindi vale
  per tutti i tipi, vecchi e nuovi. `notifications/system.py` (**non esiste ancora in `main`**: la cartella ha solo
  `models.py` e `service.py`, e nessun file usa PowerShell, `osascript` o `notify-send`) → `show(title, body) ->
  bool`: Windows con un processo PowerShell e le API di sistema già installate, macOS `osascript`, Linux
  `notify-send`; se il comando non c'è, `False` e nulla si rompe. **Sicurezza (regola della tappa):** il titolo
  dell'annuncio è testo esterno non fidato e **non si concatena mai nello script**. Lo script è una costante; titolo
  e testo passano come variabili d'ambiente (PowerShell), come argomenti con `on run argv` (osascript), come lista di
  argomenti senza shell (`notify-send`, con `--` prima del testo). Prima: caratteri di controllo tolti, titolo
  tagliato a 80 caratteri e testo a 200. `notify_events[kind]` ottiene `sistema: bool` accanto ad `app`. Nel browser: `Notification` di serie, chiesta
  con un clic in Impostazioni › Notifiche, solo a pagina aperta.
- **Dati e privacy:** solo in locale. **Niente ntfy pubblico** né push via server; i testi restano brevi (titolo
  dell'annuncio, ora), mai dati del profilo.
- **Test:** orologio finto; `system.show` con un esecutore finto (nessun processo vero); evento spento = nessun
  avviso; profilo senza candidature; **titolo malevolo** (es. `"); Remove-Item x; "` e `' & calc`) sull'esecutore
  finto: lo script e la lista dei comandi restano identici a quelli con un titolo normale, il testo arriva solo
  nell'ambiente o negli argomenti, i caratteri di controllo sono tolti.

### 2.6 (#7) Feed ICS in abbonamento, servito in locale
- **C'è già:** `applications/ics.py` scrive a mano un evento RFC 5545 (con `VTIMEZONE` Europa/Roma), esposto da
  `GET …/applications/{id}/interview.ics`.
- **Manca:** un calendario unico che si aggiorna da solo.
- **Contratto:** `applications/calendar_feed.py` → `feed(session, profile) -> str` con colloqui, scadenze di
  annunci salvati e concorsi seguiti, solleciti; `UID` stabile per oggetto, così il calendario aggiorna e non
  duplica. **Colloqui:** `UID` uguale a quello di `interview_ics` (`{app_id}@searchjob`), così non si duplica con i
  `.ics` già scaricati; fine evento = `interview_at` + la durata che aggiunge #209 (`0114_durata_colloquio`), non i
  60 minuti fissi. Rotta `GET /calendar/{token}.ics` (file nuovo `api/routes/calendar_feed.py`) senza accesso ma
  con un token lungo e casuale. **Un token per profilo** (impronta su `Profile` o tabella `calendar_token`, non in
  `AppSettings` che è una sola riga globale, `settings/service.py:12`): la rotta risolve il token in un profilo;
  nel database c'è solo l'impronta, «Rigenera» lo revoca.
- **Dati e privacy:** servito su `localhost`, come il resto dell'app: si abbona un calendario **sul PC**. App
  supportate: **Outlook classico e Thunderbird**. Il nuovo Outlook per Windows (quello di serie su Win 11) si
  abbona tramite il cloud Microsoft e probabilmente non arriva a `localhost`, e l'URL con il token uscirebbe dal PC
  (non verificato in prova): in Impostazioni si scrive l'avviso. Google Calendar e il telefono non arrivano a
  `localhost`: resta il «Scarica tutto in .ics». **Scelta per il capo (§6.4):** tenere il feed per le sole app
  classiche o fermarsi a «Scarica tutto in .ics».
  Nessun dato del profilo nel feed oltre a titolo, azienda, luogo e link interno.
- **Test:** feed con zero e più eventi, piegatura delle righe, `UID` stabili e uguali a `interview_ics`, durata del
  colloquio, token sbagliato = 404, rigenera, **due profili con due token** (ognuno vede solo il suo).

### 2.7 (#8) Affidabilità dell'azienda: VIES e Albo delle agenzie
- **C'è già:** lo scudo a regole (`jobs/scam.py`: stipendio fuori scala, email, marchi, dominio ufficiale), la
  reputazione (`jobs/reputation.py`), l'elenco delle agenzie lette dalle sitemap (`jobs/data/agencies.yaml`).
- **Manca:** il controllo della partita IVA e il rimando all'Albo.
- **Fonte (verificata il 07/12/2026):** `GET https://ec.europa.eu/taxation_customs/vies/rest-api/ms/IT/vat/{numero}`
  risponde senza chiave con `isValid`, `name`, `address`, `userError`. Limiti di traffico non documentati; errori
  `MS_MAX_CONCURRENT_REQ` / `MS_UNAVAILABLE` = «servizio occupato», non un esito.
- **Contratto:** `jobs/vat.py` → `find_vat(text) -> str | None` (11 cifre vicine a «P.IVA», con la cifra di
  controllo italiana verificata in locale **riusando `_piva_valid` di `privacy/recognizers.py:98`**, resa pubblica
  da `privacy`: niente seconda copia; così un numero sbagliato non esce nemmeno); `check_vat(vat) -> VatCheck
  (status: iscritta_vies|non_iscritta_vies|occupato, name, city, checked_at)`, cache 30 giorni in `core/extcache.py`.
  **In Italia l'iscrizione al VIES è facoltativa** (serve a chi opera con l'estero, art. 35 DPR 633/72): `isValid=false`
  vuol dire «non iscritta al VIES (in Italia è facoltativo)», un **segnale neutro, mai sospetto**, scritto come «non
  dice se l'azienda è attiva». Il segnale negativo dello scudo resta **solo** per la partita IVA con formato o cifra
  di controllo non validi (controllo locale). Il confronto «nome diverso» vale solo con `isValid=true`, ed è
  informativo. **«Non iscritta» e «non trovata» ≠ truffa.**
- **Albo:** se l'annuncio è di un'agenzia (in `agencies.yaml` o testo «agenzia per il lavoro», «somministrazione»),
  link all'Albo informatico del Ministero del Lavoro (`https://politicheattive.lavoro.gov.it/albi-informatici/`,
  indicato da lavoro.gov.it) con il nome dell'agenzia da copiare: la ricerca è un modulo web, non si legge in automatico.
- **Dati e privacy:** a VIES va solo la partita IVA di un'azienda, **al clic** su «Controlla la partita IVA» nella
  scheda dell'annuncio, mai dati dell'utente.
- **Test:** cifra di controllo, testi con più numeri, risposte VIES finte (iscritta, non iscritta, occupato, rete
  giù); `isValid=false` non aggiunge alcun segnale di rischio allo scudo; cifra errata sì.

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
  «Proponi corsi» o una volta a settimana se l'utente lo accende (**interruttore spento di serie**: cambia il
  principio «al clic» di `courses/search.py:1-3`, quindi sta anche in §5bis). Preferenze facoltative in `Preferences`:
  `courses_free_only` e `courses_budget_eur` (vuoto = come deciso nella scelta 1).
- **Fonti (cercate il 07/12/2026):** si riusa il motore di ricerca esistente (`jobs/websearch.py`, ddgs o chiavi
  dell'utente), con le regole di `jobs/webpolicy`. **Coursera:** i termini (in vigore dal 01/01/2026) vietano lo
  scraping senza consenso scritto → solo un link «cerca su Coursera» con la competenza. **edX:** API del catalogo
  solo con credenziali da partner → solo link. **Federica:** nessuna API o feed trovati → solo link. **GOL e
  Regioni:** nessun catalogo nazionale aperto; le Regioni pubblicano PDF o portali → li trova la ricerca web come
  oggi (domini `regione.*.it` preferiti). Esempio di dati aperti: corsi del Comune di Milano (CSV, CC BY 4.0,
  aggiornato il 13/11/2026), utile solo a chi è lì: non si integra ora. **Fondi interprofessionali:** finanziano la
  formazione dei dipendenti tramite l'azienda, non di chi cerca lavoro → fuori.
- **Coursera ed edX: il divieto va nel codice, non solo nella spec.** `coursera.org` ed `edx.org` oggi **non** sono
  in `jobs/data/blocked_portals.yaml` (0 occorrenze); T8 li aggiunge a `blocked_portals.yaml` come voci `solo_link: true` (chiave nuova letta da `blocked_domains`; non voci di `lista`, che sono portali di annunci mostrati in Limiti e che l'utente può spegnere riaprendo la lettura) (e `federica.eu` se i termini lo
  vietano, da verificare). Così `never_read` li ferma: `courses/search.py:81` li scarta dai risultati e
  `courses/summary.py:41` rifiuta il «Riassunto» **prima** di `safe_get` (riga 46). Questi portali si mostrano
  come **link precompilati a parte** («Cerca su Coursera/edX»), costruiti dalla competenza, mai come `CourseResult`.
  **Test:** un risultato Coursera/edX non viene mai scaricato (`httpx.MockTransport` senza chiamate) e il riassunto
  risponde solo con il link.

**Concorsi** — fonti `jobs/sources/inpa.py` e `gu_concorsi.py`; requisiti a regole (`jobs/requirements.py`) e
confronto con la scheda (`jobs/requirements_check.py`: oggi patente, titolo, lingua, con `ok|missing|unknown`).
- **Manca:** una vista dedicata e i requisiti tipici dei bandi.
- **Contratto:** `requirements_rules.yaml` e `check_requirement` ottengono `eta` (limite d'età contro
  `basics.birthDate`; **riusa `jobs/age_limit.py:32` `age_limit_note`**, già usato da `jobs/score.py:86`, niente
  modulo doppio), `cittadinanza`, `albo` (iscrizione a un ordine o albo); la scheda ottiene i campi facoltativi
  `basics.citizenship` e `albi: list[Albo(nome, provincia, numero)]`. **Il controllo dei requisiti è solo
  locale**, e questi due campi **non vanno al cloud**: `basics` intero oggi parte verso il Copywriter
  (`contacts/actions.py:36`, `contacts/crm.py:75`: `sheet.basics.model_dump(exclude_none=True)`) e
  `privacy/recognizers.py` non riconosce cittadinanza né albo. Quindi il filtro sta in **un solo punto obbligato**: `ai/runner.run_role`, prima di `_mask`, toglie da ogni payload, a qualunque profondità, i campi sensibili di `basics` (cittadinanza, albi, data di nascita, indirizzo e simili) con un elenco unico tipizzato `CLOUD_EXCLUDED_BASICS`. Una funzione `cloud_basics` chiamata a mano in due punti non basta: la scheda intera parte da altri 12 percorsi (§5bis). Come seconda difesa, in `known_values` (`ai/runner.py:358-383`) entrano solo il numero d'albo e il nome dell'albo con la provincia; **non** la cittadinanza (mascherare «italiana» rovinerebbe «lingua italiana» e i testi dei bandi), protetta solo dall'esclusione. **Dipendenza da I0:** il filtro unico e `known_values` stanno nella tappa I0 «Privacy: pseudonimizzazione completa» della specifica dell'invio (`docs/superpowers/specs/2026-12-07-invio-automatico-avanzato.md`, PR #214, non ancora in `main`): **I0 include il filtro unico**: scritto nella spec #214 (commit `8ac1730f`, riga I0, 6 ore con il filtro, `known_values` per albo e provincia e il test su tutti i ruoli). Fino all'unione di I0 la tappa T9 non parte. T9 e le altre tappe che mandano testi o scheda al cloud (T1, T4) **dipendono da I0**, senza duplicarlo. **Nessun ripiego:** T9 aspetta l'unione di I0 e non duplica il filtro. Esito mostrato: `ok` = «puoi partecipare»,
  `missing` = «manca X», `unknown` = «non verificabile» (anche quando il dato del profilo manca, come il titolo
  di studio di inPA che sta in un PDF chiuso da robots.txt). `jobs/concorsi.py` → `list_concorsi(session, profile,
  filters) -> list[ConcorsoRow(job_id, ente, titolo, scadenza, requisiti, esito)]`. Se le regole non trovano requisiti,
  «Leggi i requisiti con l'AI» al clic: il testo del bando va al ruolo `estrattore` con `pseudonymize`; il
  confronto con il profilo resta in locale. **Copertura attesa:** per inPA il titolo di studio sta nel PDF del
  bando, chiuso da robots (`jobs/sources/inpa.py:4-5`), e la pagina HTML non lo contiene: per la fonte principale
  l'esito resta quasi sempre «non verificabile» su titolo e simili. Per questo c'è «Carica il PDF del bando»
  (scaricato a mano dall'utente), letto in locale con le regole; età, cittadinanza e albo si verificano anche dalla
  pagina.
- **Interfaccia:** scheda «Concorsi» nella pagina Annunci (filtro per scadenza ed esito); «Segui» = salva
  l'annuncio, così le scadenze entrano negli avvisi (T5) e nel feed ICS (T6) senza codice in più. Prima della tappa
  Carlo aggiunge la scheda al mockup collegato allo spec principale.
- **Test:** bandi finti con età massima, cittadinanza UE, albo; profilo vuoto = tutto «non verificabile»; PDF del
  bando caricato; **nessun payload AI contiene cittadinanza o numero d'albo** (provider finto cloud, anche per
  `draft_email` e `referral_draft`); **nessun payload della vista Concorsi contiene la data di nascita**; il test sul filtro unico (di I0) passa da tutti i ruoli e ha come casi i 12 percorsi di §5bis.

### 2.9 (A) Andamento della ricerca (richiesta di Carlo, 07/12/2026)
Ricerca di riuso: `docs/riuso/2026-12-07-ricerca-andamento.md`. Si estende `/statistiche`, nessuna dipendenza nuova.
- **C'è già** (grep su `main`): `insights/metrics.py` con `group_rates` per fonte, canale (email, modulo, portale, a
  mano), fascia di voto (`punteggio`), `variante` (esperimento attivo: lettera, oggetto, sommario del CV), giorno,
  distanza, tipo, età dell'annuncio, con giorni **medi** di risposta (r.147-167); `outcome` conta un invio solo con
  risposta o dopo `WAIT_DAYS=30` (r.21, 68). `proposals.py` (`MIN_N=15`, fonti da spegnere, soglia del voto, con
  Applica/Annulla), `stats.decide` (`prob_better`≥0,9). Imbuto in `api/routes/insights.py` (`InsightFunnel`:
  inviate → offerte, senza trovati e analizzati). `AiCall.cost_eur`, `role`, `profile_id`, `auto`, `created_at`
  (`ai/models.py:64-84`). `OfferDetails.ral` (`offers/models.py:15`). Commento settimanale `insights/weekly.py:41`
  (`run_role("assistente", skills=["risultati"])`, oggi l'AI sceglie le osservazioni). Grafici `Dashboard/Funnel.tsx`,
  `Trend.tsx` (la scheda del cruscotto si chiama già «Andamento»: diventa «Attività»).
- **Manca, e oggi non esiste nei dati:** (1) **chi ha inviato**: `Application` non ha un campo (r.27-50 di
  `applications/models.py`), `auto_apply` è solo un'impostazione (`settings/models.py:26`) e l'evento `preparata_da_solo` è della
  PR #212; (2) **motivo della fermata come codice**: `_stop` (`quick_apply.py:68`) e le chiamate
  `forms/run._set(..., "serve_intervento", ...)` (r.60) scrivono testo libero in `app.reason`; (3) **minuti del capo**: non misurati da nessuna parte; (4) trovati e analizzati
  nell'imbuto, mediana e p75 dei tempi, costo per settimana, confronto fra periodi.
- **I dati vengono dal contratto C0 «Contratti» della spec dell'invio** (`2026-12-07-invio-automatico-avanzato.md`
  §11; decisione di Carlo e del capo del 07/12/2026: l'invio **non** aspetta T10a; la regia «invio» conferma i nomi).
  C0 fissa: `Application.sent_by` (`SentBy` = `capo` | `da_solo`; vuoto nelle candidature di prima = «non noto»,
  mostrato a parte, nessun valore di serie); `Application.stop_code` con l'elenco tipizzato `STOP_CODES` in
  `applications/stops.py`; `Application.capo_seconds: int = 0`; `stop(session, app, code, reason)`, che rifiuta un
  codice sconosciuto e sostituisce `_stop` di `quick_apply.py` e le chiamate `forms/run._set(..., "serve_intervento",
  ...)` (`_set` resta per gli altri stati: `in_compilazione` r.97, `inviata` r.270, `pronta` r.272); la variante A/B
  di ogni invio sta già in `insights.models.ApplicationVariant` (`insights/models.py:19-25`), nessun campo nuovo. Le
  colonne e la migrazione aspettano l'unione di **#217** (tocca `applications/models.py`); se C0 (PR #232) si unisce
  prima, le porta una PR piccola dei contratti, insieme al passaggio dei chiamanti a `stop`. **T10a li legge e
  basta**: nessuna migrazione in T10a.
- **`STOP_CODES`** (elenco di C0): `captcha`, `accesso`, `domanda_senza_risposta`, `azienda_preferita`,
  `selezionatore`, `esito_incerto`, `truffa`, `fedelta`, `limite`, `senza_canale`, `portale_bloccato`, `cassaforte`,
  `ai_non_disponibile`, `annuncio_sparito`, `documento_identita`, `errore`, `altro`. I motivi scritti oggi da `main`:
  `quick_apply.py` r.148 (`MAYBE_SENT`) e `forms/run.py` r.229 (interrotto durante l'invio) → `esito_incerto`; r.199
  → `truffa`; r.201 (`_limit_reason`: punteggio sotto soglia r.181, limite giornaliero r.188) → `limite`; r.209
  (annuncio senza email), r.213 e r.238 (account o password dell'email) → `senza_canale`; r.215 → `documento_identita`;
  r.217 e `forms/run.py` r.227 → `annuncio_sparito`; r.232, `forms/run.py` r.114 e r.234 → `cassaforte`; r.234,
  `forms/run.py` r.116 e r.236 → `fedelta`; r.236, `forms/run.py` r.118 e r.238 → `ai_non_disponibile`;
  `forms/run.py` r.96 e r.110 (`_blocked`) → `portale_bloccato`; r.174, r.229 (`CV_GONE`), `forms/run.py` r.273 e
  r.286 → `errore`. Test (nella PR dei contratti): ogni chiamata di oggi ha un codice diverso da `altro`.
- **Minuti del capo, come si misurano** (scelta 5a): in pagina, un contatore di tempo **attivo** (pagina visibile e un
  input negli ultimi 60 s) sul dettaglio, sull'anteprima e sul modulo della candidatura; all'uscita `POST
  /applications/{id}/active-time` somma i secondi in `capo_seconds`: 404 se la candidatura non è del profilo attivo;
  al massimo 2 ore per richiesta e 8 ore al giorno per candidatura (oltre, si taglia). **Non si può misurare** il
  lavoro fuori dall'app (sito dell'azienda in un'altra scheda, telefonate): l'interfaccia scrive «minuti nell'app,
  stima per difetto».
- **Contratto:** `insights/report.py` → `report(session, profile, start, end) -> Report` (tipizzato, solo numeri):
  `funnel` trovati (`Job.created_at` nel periodo) → analizzati (gli stessi annunci, con `Job.created_at` nel periodo,
  che hanno un `JobMatch`: `JobMatch` non ha una data di creazione, `jobs/models.py:133-152`) → candidati (`sent_at`) → risposte → colloqui →
  offerte, con la conversione sul passo precedente e la nota «per periodo, non per coorte»; `groups` = `group_rates`
  più `mediana` e `p75` dei giorni (almeno 3 misure, idea di career-ops `funnel-velocity`, MIT); `auto` =
  partite da sole (`sent_by`), fermate per `stop_code`, «non noto» a parte; `capo_minutes` medi per candidatura; `ai_cost` in euro per settimana e
  per ruolo, più costo per inviata (le chiamate senza `profile_id` a parte); `pay` = `OfferDetails.ral` rispetto a
  Eurostat (`offers/reference_pay.py` di T2, con anno e gruppo ISCO); `skills` = prime 5 competenze richieste che
  mancano (`skill_demand` di T3) con i corsi di T8; `concorsi` = compatibili di T9 con la scadenza più vicina.
  `insights/compare.py` → `compare(session, profile, end)`: attività sugli ultimi 14 giorni contro i 14 prima;
  risposte e colloqui sulle coorti inviate 14–28 e 28–42 giorni fa, contati entro 14 giorni dall'invio (le risposte
  recenti sono ancora in attesa). Periodico (`core/tasks.register_periodic`): ogni 14 giorni `notify(kind="andamento")`,
  che con T5 diventa anche avviso di sistema, spegnibile per tipo; come `send_weekly_summaries`
  (`applications/summary.py:70-74`), si salta il profilo che ha già una `Notification` `kind="andamento"` negli
  ultimi 13 giorni.
- **Consigli a regole fisse** (`insights/advice.py`, soglie in `insights/data/soglie.yaml`, **unica fonte**: anche
  `proposals.py` legge `MIN_N` dal YAML al posto di `MIN_N = 15` di r.22; test che le due coincidano): un gruppo si
  confronta solo con almeno 15 invii conclusi per lato (`MIN_N`); varianti solo con
  `stats.decide(..., min_n=settings.exp_min_n, cap=settings.exp_cap)` come `insights/experiments.py:139`
  (`stats.decide` ha `min_n=15` e `cap=40` di serie, `insights/stats.py:26`). **`exp_min_n` = 30** (decisione del
  07/12/2026): oggi vale 15 (`settings/models.py:71`) e la riga già salvata in `app_settings` (riga unica, `id=1`) non
  cambia con il valore di serie, quindi **I9** della spec dell'invio porta il valore di serie a 30 con una migrazione
  che lo cambia da 15 a 30 solo se è ancora 15, e valuta `exp_cap` a 60 (oggi 40, `settings/models.py:73`: con 30
  restano 10 invii di finestra); T10 legge l'impostazione, senza un numero suo; canale peggiore se ≥10 punti sotto gli altri; tempo «oltre la finestra tipica» oltre il p75;
  benchmark Huntr (T3 2026, non Italia) solo come nota con fonte da 20 invii in su. Sotto soglia: «dati
  insufficienti (n su 15)». L'AI **scrive solo il testo** dei consigli già decisi: `run_role("assistente",
  skills=["andamento"])` riceve i consigli e i numeri aggregati, mai dati del profilo; `weekly_comment` passa allo
  stesso schema. AI spenta o in errore = testo a modello, senza AI.
- **Dati e privacy:** tutto in locale. Verso l'AI parte solo una **lista consentita** di campi del `Report` (`funnel`,
  `groups`, `consigli`), costruita per nome in `insights/advice.py`; `pay`, `skills`, `concorsi`, `capo_minutes`
  non partono mai. `pseudonymize` non basta (non maschera la RAL né un elenco di competenze): conta la lista. Il
  tempo attivo resta nel database locale. Righe in §5bis. **I numeri nei consigli** (approvato da Carlo, 07/12/2026):
  RAL, competenze e concorsi compaiono nel testo del consiglio solo come segnaposto tipizzati (`{ral}`,
  `{competenze}`, `{concorsi}`) che l'AI lascia intatti e che `advice.py` riempie **in locale, dopo** la risposta
  dell'AI; test: il payload verso il provider finto non contiene i valori, il testo mostrato sì.
- **Interfaccia** (scheda «Andamento» in `/statistiche`, da aggiungere al mockup dello spec principale prima di
  T10b): in alto confronto 14 giorni (frecce e differenze); imbuto a barre con le percentuali; tabelle per fonte,
  canale, voto, variante con mediana; riquadro «Da solo» (partite, fermate per motivo, minuti tuoi per candidatura;
  le candidature precedenti a T10 sono «non noto», con una riga che spiega perché: «inviate prima che SearchJob
  registrasse chi invia»);
  costo AI per settimana; «Stipendio offerto e riferimento»; «Competenze che mancano» con i corsi; «Concorsi
  compatibili»; consigli in testo con Applica/Annulla per quelli che cambiano un'impostazione (scelta 6b). Ogni
  riquadro senza dati dice perché, mai vuoto.
- **Test:** profilo vuoto e zero dati (ogni riquadro «dati insufficienti», nessun errore, nessuna chiamata AI);
  orologio finto per i 14 giorni e la notifica unica (seconda esecuzione entro 13 giorni: nessuna notifica); soglie al
  limite (14 e 15 invii; 29 e 30 invii per variante); `MIN_N` di `proposals.py` uguale a quello del YAML; mediana con
  2 e 3 misure; candidature di prima con `sent_by` vuoto contate come «non noto»; provider finto che non riceve RAL,
  nomi di competenze, titoli di concorsi né campi del profilo (anche da `weekly_comment`); `active-time`: 404 su una
  candidatura di un altro profilo, taglio a 2 ore per richiesta e a 8 ore al giorno.

## 3. Rischi

| Rischio | Cosa si fa |
|---|---|
| LinkedIn toglie azienda e ruolo dall'export | Scaricare ora l'archivio; l'import regge colonne mancanti |
| Eurostat 2022 e solo 9 gruppi: numero vecchio e grossolano | Anno e gruppo sempre scritti; resta un riferimento, non il verdetto |
| Soglia ESCO sbagliata: competenze false o perse | Soglia in YAML, tarata su 20 annunci veri nel collaudo; si mostra il punteggio |
| Il contratto letto male dall'AI | Confronto a regole, citazione verificata in locale (`quote`), rimando a CAF o sindacato |
| Titolo di un annuncio con codice nei comandi di sistema | Testo mai nello script: variabili d'ambiente o argomenti, test con titolo malevolo (T5) |
| VIES: azienda reale non iscritta (facoltativo in Italia) | `isValid=false` = segnale neutro, mai sospetto (T7) |
| Cittadinanza e albi nel payload verso il cloud | Filtro unico `CLOUD_EXCLUDED_BASICS` in `run_role` (I0 della spec #214, commit `8ac1730f`), test sui 12 percorsi, `known_values` per l'albo, test della vista Concorsi (T9) |
| Cifre di legge sbagliate o cambiate | Ogni regola con fonte e data; ricontrollo nella tappa; `legal_it.yaml` come modello |
| Notifiche di Windows diverse tra versioni | `show` torna `False` senza errore; resta l'avviso in app |
| VIES occupato o lento | Al clic, cache 30 giorni, esito «occupato» separato |
| Prezzi e durate dei corsi non scritti nei risultati | Valore neutro nel punteggio, «non indicato» a schermo |
| Coursera/edX: termini che vietano la lettura automatica | In `blocked_portals.yaml` (`never_read`), solo link precompilati, test senza chiamate (T8) |
| Conclusioni da pochi dati (Andamento) | Soglie scritte in YAML, «dati insufficienti» sotto il campione minimo, benchmark esteri solo come nota (T10) |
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
| Mediana e p75 per passaggio, soglie di campione, regola del canale | career-ops `funnel-velocity.mjs`, `analyze-patterns.mjs` | MIT | pochi calcoli riscritti in Python con `# Adattato da` (T10a) |
| Benchmark di risposta e tempi | Huntr, ricerca T3 2026 | dati pubblicati, citati | solo nota con fonte e anno (T10b); cifre da ricontrollare sulla pagina |

Nessun codice da copiare: se in una tappa serve copiarne, va in `third_party/<progetto>/` con `LICENSE` e
`SOURCE.md`, e il file adattato porta in cima `# Adattato da <progetto>/<percorso>`. Nessuna dipendenza nuova.

## 5. Tappe

Una PR per tappa, subagent `esecutore-tappa` in un worktree, revisione indipendente prima di unire. Ore = lavoro
stimato + 30 minuti per giro del critico previsto. File generati del client (`frontend/src/client/*.gen.ts`,
`index.ts`) si rigenerano dopo l'unione di `main`: non contano come conflitto.

| Tappa | Cosa | File toccati (principali) | Ore (lavoro + critico) |
|---|---|---|---|
| T1 | #1 Connections.csv | `profiles/imports/linkedin.py`, `profiles/imports/linkedin_connections.py` (nuovo), `contacts/linkedin_import.py` (nuovo), `contacts/service.py` (validità e `find_linkedin`), `contacts/models.py`, `contacts/actions.py`, `contacts/crm.py` (nome del contatto nei valori noti), migrazione (`Contact.origin`), `api/routes/contacts.py` (`list_contacts`), `api/mcp_server/read_tools.py` (`contatti`), `api/routes/profile_import.py`, `Profile/ImportDialog.tsx`, `Contacts/ContactsTable.tsx`, `contactRows.ts`, `contatti.tsx`, `Jobs/KnownContacts.tsx` (segno «Rete LinkedIn») | 8 |
| T2 | #2 Eurostat + cache esterna | `core/extcache.py` (nuovo), `offers/reference_pay.py` (nuovo), `offers/market.py`, `Offers/OfferPage.tsx` | 4 + 0,5 = 4,5 |
| T3 | #3 Competenze ESCO | `affinity/skills.py` (nuovo), `affinity/api.py`, `jobs/esco.py`, `Profile/SkillDemand.tsx` (nuovo), `Profile/Gaps.tsx` | 6 + 1 = 7 |
| T4 | #4 Contratto | `roles/lettore_contratto/` (nuovo), `offers/contract.py` (nuovo), `offers/data/contratto_regole.yaml` (nuovo), `offers/models.py`, migrazione, `api/routes/offers.py`, `documents/data/tipi.yaml`, `documents/ingest.py`, `Offers/ContractReview.tsx` (nuovo) | 8 + 1 = 9 |
| T5 | #5 Avvisi di sistema | `notifications/reminders.py`, `notifications/system.py` (nuovi), `notifications/service.py`, `Notices/NoticesButton.tsx`, `Settings/fields/notifiche.ts` (`system.py` con la regola di sicurezza e il test del titolo malevolo) | 5,5 + 0,5 = 6 |
| T6 | #7 Feed ICS | `applications/calendar_feed.py` (nuovo), `applications/ics.py`, `api/routes/calendar_feed.py` (nuovo), `api/main.py`, `settings/models.py`, migrazione, `Settings/fields/generale.ts`, token per profilo (`profiles/models.py`) | 4,5 + 0,5 = 5 |
| T7 | #8 VIES e Albo | `jobs/vat.py` (nuovo), `jobs/data/agencies.yaml`, `api/routes/jobs.py`, `Jobs/JobDetail.tsx`, `jobs/scam.py`, `privacy/recognizers.py` (`_piva_valid` pubblica) | 4 + 0,5 = 4,5 |
| T8 | N Corsi su misura | `courses/search.py`, `courses/models.py`, `courses/score.py`, `courses/suggest.py` (nuovi), `courses/data/pesi.yaml` (nuovo), migrazione, `jobs/data/blocked_portals.yaml` (Coursera, edX), `courses/summary.py`, `profiles/preferences.py`, `api/routes/courses.py`, componenti dei corsi in `Profile/` | 8 + 1 = 9 |
| T9 | N Concorsi | `jobs/concorsi.py` (nuovo), `jobs/requirements_check.py`, `jobs/data/requirements_rules.yaml`, `profiles/sheet.py`, `api/routes/concorsi.py` (nuovo), `api/main.py`, `jobs/age_limit.py` (riuso), `ai/runner.py` (`known_values` per l'albo, estende I0; il filtro unico è di I0), editor della scheda per cittadinanza e albi (`Profile/`), caricamento del PDF del bando, scheda «Concorsi» nel mockup, `routes/_layout/annunci.tsx`, `Jobs/Concorsi.tsx` (nuovo) | 9 + 1 = 10 |
| T10a | A Andamento: dati e conti (legge i campi di C0, nessuna migrazione) | `insights/report.py` (nuovo), `insights/metrics.py` (mediana, p75), `api/routes/insights.py`, `api/routes/applications.py` (`active-time` con 404 e limiti), contatore del tempo attivo nel frontend | 5,5 + 0,5 = 6 |
| T10b | A Andamento: confronto, consigli, scheda | `insights/compare.py`, `insights/advice.py` (lista consentita del payload AI), `insights/data/soglie.yaml` (nuovi), `insights/proposals.py` (`MIN_N` dal YAML), `insights/weekly.py`, `roles/assistente/skills/andamento.md` (nuovo), `Insights/Andamento.tsx` (nuovo), `Insights/InsightsView.tsx`, `Dashboard/Trend.tsx` (titolo «Attività»), scheda nel mockup | 7,5 + 0,5 = 8 |
| | Giri del critico sulla specifica (1 e 2) | questo documento | 1 |
| | **Totale** | | **79,5 ore** (65,5 + 14 di T10; più I0 e C0, che stanno nella spec dell'invio) |

**Ore:** 53 nella bozza; dopo il giro 1 del critico 63,5 (più lavoro per T1, T4, T5, T6, T7, T8, T9, più 0,5 per il giro sulla specifica); dopo il giro 2 sono 65 (T1 +1 per la migrazione di `Contact.origin`, il filtro MCP e i test; +0,5 per il giro 2; il filtro unico in `run_role` è lavoro di I0, ora scritto in #214 con le sue 6 ore, non di queste tappe; giro 3: T1 +0,5 per la correzione di `contatti`, totale 65,5).

**Attese (controllate con `gh pr list` il 07/12/2026, PR aperte #206, #207, #209–#212, #214, #215):**
- **T1** ha ora una migrazione (`Contact.origin`) e aspetta **I0** (dipendono da I0 anche T4 e T9); aspetta **#207** (cambia `contacts/service.py` e `ingest.py`), **#209** (cambia `Contacts/ContactsTable.tsx`, `contactRows.ts`, `contatti.tsx`, proprio la vista dei contatti toccata dalla scelta 2(b)) e **#206** (`Jobs/KnownContacts.tsx`, «Chi conosco qui»).
- **T1, T4, T6, T8** hanno una migrazione: aspettano **#212** e **#209** (tutte e due creano `0114_…`), poi vanno una
  alla volta, ciascuna con il numero libero dopo l'unione della precedente.
- **T6** aspetta anche **#212** (`settings/models.py`) e **#211** (`api/main.py`); **T9** aspetta **#211**
  (`api/main.py`); T6 e T9 toccano entrambe `api/main.py`: una dopo l'altra. **T9 aspetta anche I0** («Privacy: pseudonimizzazione completa» della specifica dell'invio, `known_values` in `ai/runner.py:358-383` e il filtro unico `CLOUD_EXCLUDED_BASICS` in `run_role`) e la estende, senza duplicarla; ripiego in §2.8. **T6** usa la durata del colloquio di #209.
- **T1 e T4 non vanno nella stessa ondata** (due `0115_…` in conflitto): prima T1, poi T4, poi T8 e T6, una alla volta.
- **T7** aspetta **T2** (`core/extcache.py`); **T8** aspetta **T3** (`skill_demand`) e la migrazione di T4.
- Si possono fare subito e in parallelo, su file disgiunti: **T2, T3, T5**; poi T1 (dopo #207, #209, #206 e I0) e T7 (dopo T2).
- **T10a aspetta C0** (spec dell'invio, §11: `sent_by`, `stop_code`, `capo_seconds`, `stops.stop`; le colonne dopo
  #217) e T1; non ha migrazione. **Nessuna tappa I aspetta T10a**: I1a, I1b, I1c, I7, I8 scrivono i campi di C0
  (scritto anche lì, §11). **T10b** aspetta T10a, T2, T3, T5, T8, T9 (si sviluppa prima sulle loro interfacce);
  prima Carlo aggiunge la scheda al mockup.
- Ordine proposto: I0 (spec dell'invio) prima · ondata 1 T2, T3, T5 · ondata 2 T1, T7, T9 · ondata 3 T10a (dopo le colonne di C0), T4 · ondata 4 T8, T6 · poi T10b (migrazioni in fila: T1, T4, T8, T6).

## 5bis. Privacy: dato -> percorsi nel codice -> controllo

Righe verificate con grep su `main` il 07/12/2026 (file in `backend/searchjob/`). «Oggi» = vero in `main`; dove non lo è,
la colonna dice in quale tappa diventa vero.

| Dato | Percorsi reali | Controllo (e dove diventa vero) |
|---|---|---|
| Nome, cognome, email del contatto LinkedIn | Non nel payload di `contacts/actions.py:34-36` né `contacts/crm.py:72-75`; solo `motivo` libero (`actions.py:35`) | Oggi: non partono. **T1:** il nome del contatto entra nei valori noti della chiamata; test su `motivo` |
| Azienda e ruolo del contatto | `actions.py:34` (`azienda`, `ruolo`), `crm.py:72-73` (`ruolo_contatto`) → `faithful_draft` → `run_role` | Voluto, solo se il capo sceglie il contatto, dopo `pseudonymize` (`ai/runner.py:398`, `known_values` da :480). Oggi vero; test in **T1** |
| Contatto senza email né telefono | `contacts/service.py:84-85` solleva errore | **T1** cambia il controllo; oggi **non** vero |
| Testo del contratto o dell'offerta (codice fiscale, nascita dell'UNILAV) | Documenti: `documents/ingest.py:28`, `documents/consent.py`; nuovo `lettore_contratto` | `run_role` pseudonimizza prima del cloud (`ai/runner.py:533`); identità e sanitari rifiutati. Vero per i documenti oggi; per il ruolo nuovo in **T4** |
| `basics.birthDate` | `profiles/sheet.py:39`; nei payload via `sheet.basics.model_dump` (`actions.py:36`, `crm.py:75`); usata in `jobs/score.py:86` e `api/routes/obligations.py:61` in locale | La data di nascita **non** è in `known_values` (`ai/runner.py:358-383` ha nome, email, telefono, indirizzo): oggi non è vero che sia mascherata per valore. Chiusa da **I0** (spec dell'invio, `birthDate` in 4 formati, più il filtro `CLOUD_EXCLUDED_BASICS`); **T9** aggiunge un test: nessun payload della vista Concorsi contiene la data di nascita |
| `basics.citizenship`, `albi` | Campi nuovi di **T9**; `basics` intero parte nei payload (`actions.py:36`, `crm.py:75`) | Oggi non esistono. **T9** (dopo I0): li toglie il filtro unico `CLOUD_EXCLUDED_BASICS` in `run_role`; in `known_values` solo albo e provincia, non la cittadinanza; test sui payload |
| Scheda intera verso l'AI (`basics`, `albi`) | I 12 percorsi del critico, oltre a `actions.py:36` e `crm.py:75`: `applications/letter.py:22`, `applications/profile_letter.py:101`, `applications/interview.py:46`, `applications/stories.py:50`, `applications/followup.py:66`, `assistant/interview_sim.py:45`, `assistant/tools.py:54-58` (toglie solo email, telefono, url, indirizzo), `checks/rules.py:118`, `companies/letter.py:95`, `cv/refresh.py:33`, `jobs/manual.py:243`, `jobs/score.py:104` (`api/mcp_server/send_tools.py:76` **non** è un percorso verso l'AI: è `codes.digest(...)`, un'impronta locale; al client MCP va solo `_cv`, r.61-66, quindi non è un caso di test) | Oggi non filtrati. Filtro unico in `run_role` (**I0**); ogni percorso è un caso del test parametrizzato che passa da tutti i ruoli (`copywriter`, `coach_colloquio`, `revisore`, `estrattore`, assistente): il provider finto non riceve cittadinanza, albi, nascita, indirizzo |
| Contatti verso il client MCP | `api/mcp_server/read_tools.py:155-165` (`contatti`), `api/routes/contacts.py:139-147` (`list_contacts`) | Oggi restituisce nome, email e telefono di tutti: **difetto già in `main`** (`read_tools.py:162-163`). **T1, prima correzione:** di serie, per tutti i contatti, email e telefono non si danno all'AI esterna (restano `ha_email`/`ha_telefono` booleani); si includono solo con `con_recapiti=true`, che segue lo schema di `appunti(..., confirm)`: vale solo dopo la conferma esplicita del capo nel client MCP, mai decisa dall'AI da sola; stessa regola per `rete_linkedin=true`. Esclude `origin=linkedin` di serie; con `rete_linkedin`, nome e cognome pseudonimizzati; test: `contatti()` di serie non restituisce `email` né `telefono` di nessun contatto |
| `Contact.origin` | `contacts/models.py:14-36` (non c'è; esiste in `ContactLink`, r.47) | Oggi **non** vero. **T1:** colonna nuova con migrazione, default `manuale` |
| Partita IVA di un'azienda | `jobs/vat.py` (nuovo) → VIES | È un dato dell'azienda, al clic; cifra verificata in locale prima (**T7**) |
| Competenze e regione verso la ricerca web | `courses/search.py:52` (`query_for`) e :79 (`search`) con solo lacuna e regione; nuove proposte settimanali (`suggest`) | Oggi al clic. **T8:** le proposte settimanali sono spente di serie, stesso contenuto |
| Pagine dei corsi | `courses/summary.py:41` (`never_read`) e :46 (`safe_get`), `courses/search.py:81` | Oggi `never_read` ferma solo i portali in `blocked_portals.yaml`; Coursera ed edX non ci sono: **T8** |
| Testi delle notifiche di sistema | `notifications/system.py` | **Non esiste in `main`** (la cartella ha `models.py` e `service.py`, nessun `powershell`/`osascript`/`notify-send` nel codice): nessun difetto oggi; regola e test del titolo malevolo in **T5** |
| Feed ICS | `applications/ics.py`, nuovo `calendar_feed.py` | Su `localhost`, token per profilo, solo titolo, azienda, luogo, link (**T6**) |
| Aggregati di «Andamento» (RAL offerta `OfferDetails.ral`, competenze che mancano, concorsi compatibili, minuti del capo dentro il `Report`) | `insights/report.py` → `insights/advice.py` (nuovi) → `run_role("assistente", skills=["andamento"])`; al cloud `ai/runner.py:533` maschera, ma `pseudonymize` non tocca numeri né elenchi di competenze | **T10b:** lista consentita dei campi del payload per nome (`funnel`, `groups`, `consigli`); `pay`, `skills`, `concorsi`, `capo_minutes` esclusi per nome; i numeri entrano nel consiglio come segnaposto riempiti in locale dopo la risposta dell'AI. Test: provider finto che non riceve RAL, nomi di competenze, titoli di concorsi, e testo finale che li contiene |
| Commento settimanale | `insights/weekly.py:20-31` (`_payload`: `gruppi` da `group_rates`, esperimenti) → `run_role` r.41 | Oggi solo aggregati. **T10b:** stesso filtro a lista consentita di `advice.py`, stesso test |
| Chiave `fonte` delle spontanee | `insights/metrics.py:111`: «spontanea · `Company.found_by[0]`» | `found_by` contiene solo il nome del cercatore (`manual`, `osm`, `places`, `web`: `companies/finders/manual.py:22`, `osm.py:47`, `places.py:66`, `websearch.py:29`; unione in `companies/dedup.py:39` e `exclusions.py:47`), mai il nome dell'azienda: oggi vero. **T10b:** nel payload AI passa solo se è uno di questi quattro, altrimenti «spontanea»; test |
| Tempo attivo del capo | `POST /applications/{id}/active-time` → `Application.capo_seconds` | Solo database locale, nessun ruolo AI; 404 su candidature di altri profili (**T10a**) |

## 6. Scelte per il capo

**Decise dal capo il 07/12/2026 alle 10:27, tutte come consigliate: 1b, 2b, 3b, 4a.**

1. **Tetto di spesa per i corsi a pagamento.** (a) nessun tetto; **(b) tetto impostabile in Preferenze, vuoto =
   nessun tetto (consigliata)**: chi paga sceglie quanto, chi non lo imposta vede tutto con il prezzo; (c) solo
   corsi gratuiti di serie, quelli a pagamento con un interruttore.
2. **Quali connessioni LinkedIn entrano nella rubrica.** (a) tutte; **(b) tutte, ma marcate «Rete LinkedIn» e
   nascoste dalla vista normale finché non servono a «Chi conosco qui» (consigliata)**: la rubrica resta pulita e
   nessun contatto si perde; (c) solo quelle che lavorano in aziende già presenti tra annunci e candidature.
3. **Avvisi fuori dall'app.** (a) solo notifiche del browser a pagina aperta; **(b) browser e notifiche del sistema
   operativo, ognuna spegnibile per tipo (consigliata)**: avvisano anche a browser chiuso, senza server esterni;
   (c) tutto spento di serie, si accende in Impostazioni.
4. **Feed ICS e nuovo Outlook.** (a) **feed per Outlook classico e Thunderbird, con l'avviso per il nuovo Outlook e
   Google (consigliata)**; (b) fermarsi a «Scarica tutto in .ics», senza feed.

**T10, decise dal capo il 07/12/2026: 5a, 6b.**

5. **Minuti del capo per candidatura.** **(a) contatore del tempo attivo nell'app, scritto come stima per difetto
   (consigliata)**: zero fatica, numero onesto sui suoi limiti; (b) contatore più «Aggiungi minuti» a mano per il
   lavoro fuori dall'app; (c) non misurarli.
6. **Cosa fanno i consigli.** (a) solo testo; **(b) testo con Applica/Annulla per quelli che cambiano
   un'impostazione (fonte spenta, soglia del voto), come le proposte di oggi (consigliata)**: decide sempre il capo;
   (c) in «Da solo» applicati da soli, entro i limiti del §7 della spec dell'invio.

## 7. Scartate

- **#9 Banca delle domande di colloquio:** tolta dal capo il 07/12/2026.
- Lettura automatica dei cataloghi Coursera, edX e Federica: termini d'uso o assenza di API (§2.8); solo link.
- Server ntfy pubblico per gli avvisi: escluso dall'incarico (i testi uscirebbero dal PC).

Idea approvata dal capo il 07/12/2026 (le 8 funzioni consigliate da Carlo)

Spec approvata dal capo il 07/12/2026

Tappa T10 approvata dal capo il 07/12/2026 (scelte 5a, 6b)
