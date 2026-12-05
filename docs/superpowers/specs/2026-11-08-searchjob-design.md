# SearchJob — Specifica di design

- **Data:** 2026-11-08
- **Stato:** in revisione
- **Anteprima UI:** https://claude.ai/artifact/VFBbFEvLRQHKoyS6Z7nXcm (prototipo cliccabile, variante F «Scuro preciso», fonte di verità dal 05/12/2026; sorgenti in `docs/design/prototipo/`; come entra nell'app: spec `2026-12-05-ridisegno-variante-f.md`). Storico: https://claude.ai/artifact/DUav8gvnioRtboeQ89ztnE (direzione A), https://claude.ai/artifact/Wuuuofy6MsRDQ1S9Byktgn

## 1. Obiettivo

SearchJob è uno strumento personale di ricerca lavoro basato su AI. Gira in locale (PC o server di
casa) e lo usano l'utente e pochi familiari o amici. Permette di:

- creare più profili; per ognuno si caricano documenti (CV, percorso lavoratore, attestati,
  documenti d'identità…) e l'agente costruisce una scheda personale, la controlla e genera i CV;
- trovare annunci di lavoro adatti al profilo su fonti scoperte in automatico;
- candidarsi con un clic ("Candidatura veloce") e seguire le candidature fino al colloquio;
- farsi aiutare da un assistente in chat, che sa anche correggere ed estendere il software.

**Criteri di successo**
1. Dal primo avvio alla prima scheda personale e al primo CV: meno di 10 minuti.
2. Ogni ricerca restituisce annunci pertinenti, ordinati per affinità e con la motivazione.
3. La candidatura veloce produce candidature fedeli al profilo (niente inventato) e adattate
   all'annuncio.
4. Nessun campo è obbligatorio: con preferenze vuote il sistema funziona comunque.
5. I dati personali sensibili non escono dal PC senza essere pseudonimizzati; i documenti
   d'identità non escono mai senza conferma esplicita.

## 2. Principi

- **Semplice prima di tutto:** tre sezioni (Profilo, Annunci, Candidature), più ⚙ Impostazioni e
  💬 Assistente. Le opzioni avanzate sono nascoste sotto "Avanzate".
- **L'utente ha l'ultima parola:** le proposte dell'AI sui dati (estrazioni, unioni) si accettano
  o si rifiutano. Le azioni rischiose (documenti d'identità, modifiche al software) richiedono
  sempre un clic.
- **Fedeltà:** l'AI non inventa mai fatti sull'utente. Ogni contenuto generato deriva dalla
  scheda personale o dalla Banca risposte.
- **Deterministico dove possibile, AI dove serve:** filtri, deduplica e calcoli sono codice
  normale. L'AI serve solo per capire testi, valutare e scrivere. Così si risparmiano token.
- **Mai bloccare:** un dato mancante (nel profilo, nelle preferenze o nell'annuncio) non ferma mai
  il flusso. Riduce solo la precisione, e il sistema lo segnala.

## 3. Architettura

Monolite Python con interfaccia web, avviato con un solo comando (Docker Compose).

```
frontend (React + Vite)  ──HTTP/JSON──►  backend FastAPI
                                          ├─ core          config, db, job runner, scheduler
                                          ├─ privacy       OCR, anonimizzazione, cassaforte
                                          ├─ ai            provider, ruoli, catalogo modelli, costi
                                          ├─ profiles      profili, scheda, preferenze, banca risposte
                                          ├─ documents     upload, classificazione, archivio
                                          ├─ cv            generazione Europass / moderno / adattato
                                          ├─ jobs          fonti, scoperta fonti, ricerca, punteggio
                                          ├─ applications  candidatura veloce, invio, stati
                                          ├─ mail          SMTP/IMAP: invio, avvisi, risposte aziende
                                          ├─ assistant     chat, modalità sviluppatore
                                          └─ settings      impostazioni
SQLite (data/searchjob.db)  ·  file cifrati in data/files/  ·  APScheduler interno
```

| Area | Scelta |
|---|---|
| Backend | Python 3.12, FastAPI, SQLModel (SQLAlchemy 2 + Pydantic v2), Alembic. Lo scheletro parte da `full-stack-fastapi-template` |
| Database | SQLite (WAL), un file |
| Job in background | job runner interno con stato persistito, APScheduler |
| OCR | Tesseract (ita) via `pytesseract`, correzione prospettiva con OpenCV; zona MRZ dei documenti con `mrzmini` (in `third_party/`, solo numpy + pillow) |
| Anonimizzazione | Riconoscitori deterministici italiani (CF con checksum, IBAN mod-97, telefoni, email, documenti, indirizzi, data di nascita) + valori noti del profilo; nessun modello NLP pesante |
| AI | adattatori per provider (sezione 4) |
| Documenti in uscita | `docxtpl` (DOCX); PDF da template HTML/CSS stampati con Playwright (nessuna dipendenza in più); `pypdf` (unione fronte/retro, verifica testo) |
| Browser automation | Playwright (Chromium) |
| Email | SMTP + IMAP (password per app); Gmail API opzionale |
| Frontend | React 19 + TypeScript + Vite, TanStack Router/Query, Tailwind + shadcn/ui; client API generato dall'OpenAPI del backend (dallo stesso template) |
| Cifratura | Argon2id (derivazione chiave) + AES-256-GCM |
| Test | pytest, Playwright test (E2E, configurazione dal template), provider AI finti, finto ATS locale per i form |
| Dati geografici | elenco comuni ISTAT + coordinate (`third_party/comuni-italiani`): distanze in km offline, nessuna API di geocoding |

**Struttura del repository**

```
backend/searchjob/<modulo>/      codice per modulo (vedi schema sopra)
backend/tests/                   test unitari e di integrazione, fixtures/ con documenti finti
frontend/src/{pages,components,api}/
roles/<ruolo>/role.yaml          definizione ruolo (requisiti, strumenti, schema output)
roles/<ruolo>/system.md          system prompt
roles/<ruolo>/skills/*.md        procedure caricate su richiesta
catalog/models.yaml              catalogo modelli (capacità, punteggi, prezzi)
templates/cv/{europass,moderno}/ template CV
data/                            dati utente (fuori da git)
third_party/<progetto>/          file riusati da progetti open source (mai importati a runtime)
```

**Riuso:** prompt, regole, scanner ATS, template e componenti presi da career-ops, job-ops,
Resume-Matcher, ai-job-search, AIHawk, JobSpy e rendercv. Stanno in `third_party/` e vengono
portati nei moduli fase per fase. La mappa dettagliata è in
`docs/riuso/2026-11-08-progetti-open-source.md`.

## 4. Livello AI

### 4.1 Provider
L'utente aggiunge uno o più **collegamenti**, ciascuno con nome, tipo, budget mensile opzionale e
un pulsante "Verifica" (prova di connessione e scaricamento dell'elenco modelli).

| Tipo | Esempi | Note |
|---|---|---|
| Chiave API | Anthropic, OpenAI, Google Gemini, Mistral, DeepSeek, OpenRouter | **Default consigliato.** Più chiavi per provider ammesse. |
| Abbonamento | Claude (tramite Claude Code / Agent SDK), ChatGPT (Codex CLI), Gemini CLI | Usa la CLI ufficiale con il login dell'utente. **Opzionale:** prima di abilitarlo in implementazione si verificano i termini d'uso ufficiali in vigore, che nel 2026 sono cambiati più volte. |
| Locale | Ollama, LM Studio | Gratuito, i dati restano sul PC. |

Tutti i provider espongono una sola interfaccia: `complete(messages, tools?, schema?) → risposta + uso token`.
Il modulo `ai` registra costo e token per chiamata e per ruolo.

### 4.2 Ruoli preconfigurati
Ogni ruolo è un pacchetto versionato: system prompt, skill (procedure in markdown caricate solo
quando servono), strumenti consentiti, schema JSON di output e requisiti del modello.

| Ruolo | Compito | Requisiti |
|---|---|---|
| Analista documenti | riconosce il tipo di documento ed estrae i dati strutturati | vision opzionale, output JSON |
| Revisore | controllo incrociato, buchi di carriera, scadenze, verifica di fedeltà | ragionamento |
| Redattore CV | CV Europass, moderno ATS, versioni adattate | scrittura IT/EN |
| Cacciatore annunci | query, scoperta fonti, estrazione annunci da pagine | ricerca web, tool use |
| Valutatore | punteggio 0–100, motivi, lacune, rischio truffa | economico, a lotti |
| Copywriter candidature | lettere, risposte ai form, solleciti, email | scrittura |
| Agente candidature | compila e invia i form tramite Playwright | tool use affidabile |
| Assistente | chat di aiuto, ricerca, modalità sviluppatore | codice, tool use |

### 4.3 Scelta del modello
- `catalog/models.yaml` descrive per ogni modello: provider, capacità (vision, tool use, ricerca
  web, contesto), punteggi di qualità per categoria di compito, prezzo per milione di token.
  Il catalogo si aggiorna con il software.
- Default: modalità **Automatico** con un solo selettore **Economico / Bilanciato / Massima
  qualità**.
- Per ogni ruolo il sistema filtra i modelli dei provider collegati che soddisfano i requisiti,
  li ordina per `qualità × peso livello − costo × peso livello` e mostra tre opzioni: ★ consigliato,
  miglior rapporto qualità/prezzo, gratuito/locale. Ognuna ha una riga di motivazione.
- In "Avanzate" l'utente può fissare provider e modello per ciascun ruolo.
- **Fallback:** se una chiamata fallisce (errore, limite, budget esaurito) si passa al modello
  successivo nell'ordine e l'utente riceve una notifica.

### 4.4 Risparmio token
- Ogni documento si analizza una sola volta: il risultato va in cache sull'hash del file.
- La scheda personale (JSON compatto) è il prefisso comune dei prompt e usa il prompt caching
  dove il provider lo supporta.
- Filtri deterministici prima dell'AI. Il Valutatore lavora a lotti; il modello forte interviene
  solo sui migliori annunci.
- Le pagine delle fonti si rielaborano solo se il loro contenuto (hash) è cambiato.
- Gli output sono validati su schema; se non sono validi c'è un solo nuovo tentativo, con l'errore
  passato come feedback.

## 5. Privacy e sicurezza

- **Anonimizzazione prima del cloud:** ogni testo diretto a un provider non locale passa da
  `privacy.pseudonymize()`. Vengono sostituiti con segnaposto (`<NOME_1>`, `<CF_1>`…) **solo gli
  identificativi diretti**: nome e cognome, codice fiscale, telefono, email, indirizzo, IBAN,
  numeri di documento, data di nascita. Aziende, scuole, città e date di lavoro restano, perché
  servono all'analisi.
- Il **PiiVault** (mappa segnaposto → valore) è cifrato in locale. I valori reali si reinseriscono
  solo in locale, quando si generano i file finali.
- I riconoscitori italiani (CF con checksum, P.IVA, patente, CIE, IBAN, telefoni IT) vengono
  personalizzati e misurati su un set di documenti finti (obiettivo: richiamo ≥ 98% sugli
  identificativi diretti).
- **Documenti d'identità:** sono cifrati su disco e riconosciuti sul PC (OCR e zona MRZ) prima di ogni invio.
  Vanno a un provider AI cloud **solo con la conferma esplicita dell'utente, ogni volta** (nessun «ricorda»; le righe
  MRZ mai), e lo stesso vale per un documento «nel dubbio». Non si allegano mai in automatico (sezione 8.3). Dal
  05/12/2026, spec `2026-12-04-provider-ai-liberi-design.md` §4-§5.
- **Cassaforte:** chiavi API, password SMTP/IMAP, credenziali dei portali e documenti d'identità
  sono cifrati con una master password (Argon2id + AES-256-GCM). La master password si chiede
  all'avvio, con sblocco opzionale per la durata della sessione.
- **Accesso:** servizio in ascolto solo sulla rete locale; un login per persona. Ogni profilo ha un
  proprietario; un utente vede solo i propri profili, tranne l'amministratore.
- **Audit:** un registro di cosa è stato inviato, a chi, quando e con quali allegati.
- **Backup:** esportazione cifrata con un clic (database e file) e ripristino su un altro PC.

## 6. Sezione Profilo

### 6.1 Caricamento e archivio documenti
L'utente trascina qualsiasi file (PDF, DOCX, immagini, foto da smartphone).

```
upload → hash (dedup) → OCR se serve → classificazione tipo → anonimizzazione
→ Analista documenti → dati estratti → proposte di modifica alla scheda → Revisore
```

- **Tipi riconosciuti:** CV, percorso lavoratore / scheda anagrafica CPI, estratto INPS, titolo di
  studio, attestato o certificazione, lettera di referenze, carta d'identità, patente, passaporto,
  permesso di soggiorno, tessera sanitaria, altro.
- **Fronte e retro:** per i documenti d'identità ci sono due caselle, oppure il software divide un
  file unico. Le foto vengono raddrizzate e ritagliate, e il software genera un PDF unico pronto
  da allegare.
- **Nomi automatici:**
  `<Categoria>_<Tipo>_<Cognome>[_<dettaglio>][_scad<AAAA-MM>].<ext>`, ad esempio
  `Identita_Patente-B-C-CQC_Bianchi_fronte-retro_scad2026-12.pdf`. Il file originale resta
  collegato.
- **Categorie dell'archivio:** Identità, Lavoro, Formazione, CV generati, Altro. L'archivio ha la
  ricerca per testo e il download.
- **Avvisi:** "Manca retro", "Scade presto" (60 giorni), "Scaduto".

### 6.2 Scheda personale
- È la fonte di verità del profilo. Lo schema è **JSON Resume** esteso con campi italiani:
  `patenti[]` (categorie, CQC, scadenze), `attestati[]` (con scadenza), `categorieProtette`
  (L. 68/99, facoltativo), `disponibilita`.
- Ogni dato porta la propria provenienza (documento di origine oppure "inserito a mano").
- **Conflitti tra documenti:** vengono mostrati come "Da controllare", con le opzioni proposte.

### 6.3 Contatti per le candidature
- **Campi per profilo:** email per le candidature e telefono per le candidature. Possono essere
  diversi da quelli presenti nei documenti, ad esempio un'email dedicata alla ricerca di lavoro.
  Il telefono è salvato in formato internazionale (+39 333…); la validazione è leggera e non
  blocca mai.
- **Dove vengono usati:**
  - intestazione dei CV generati
  - firma delle lettere
  - campi email e telefono dei form
  - risposte della Banca risposte che chiedono un contatto
- **Precedenza:**
  1. contatti per le candidature;
  2. contatti estratti dai documenti, proposti all'utente perché li confermi;
  3. nessun contatto.
- **Facoltativi** (regola "mai bloccare"):
  - Se mancano, il CV viene generato senza quel dato e il Profilo mostra un avviso che suggerisce
    di aggiungerli.
  - Un form che chiede un contatto mancante manda la candidatura in "Serve intervento".
- **Legame con l'account email:**
  - Se l'indirizzo coincide con un account configurato in ⚙ Impostazioni → Candidature, quello
    stesso account invia le email e ne legge le risposte (IMAP).
  - Se è diverso, il Profilo avvisa che le risposte arriveranno a quell'indirizzo e propone di
    configurarlo per la lettura automatica.
- **Privacy:** sono identificativi diretti, quindi verso l'AI cloud vengono pseudonimizzati
  (`<EMAIL_1>`, `<TEL_1>`) e i valori reali si reinseriscono solo in locale.

### 6.4 Controlli (Revisore)
1. Confronto incrociato CV ↔ percorso lavoratore ↔ INPS: date diverse, impieghi mancanti.
2. Buchi di carriera oltre 3 mesi, con il suggerimento su come presentarli.
3. Competenze o attestati presenti nei documenti ma assenti dal CV.
4. Errori di forma, dati obsoleti, attestati e documenti scaduti o in scadenza.

Ogni controllo apre una segnalazione (aperta / risolta / ignorata) con un'azione proposta.

### 6.5 Preferenze di ricerca (tutte facoltative)
- **Ruoli che interessano:** etichette; ci sono anche i suggerimenti dedotti dal profilo.
- **Ruoli che non interessano.**
- **Titoli di studio:** letti dai documenti e modificabili.
- **Stipendio:** minimo e massimo, netto mensile o RAL; casella "includi annunci senza stipendio"
  (attiva di default).
- **Dove:** zona, raggio (10/30/50 km/ovunque), in sede/ibrido/remoto, trasferte.
- **Contratto:** indeterminato, determinato, somministrazione, apprendistato, stagionale, P.IVA.
- **Orario:** tempo pieno, part-time, turni, notturno, weekend.
- **Altri filtri:** settori preferiti ed esclusi, aziende escluse, dimensione azienda, data di
  pubblicazione, categorie protette, "escludi annunci che richiedono patenti o titoli che non ho".

**Regole**
1. Un campo vuoto significa nessun limite.
2. Senza ruoli indicati si usano i ruoli dedotti dal profilo. Se anche il profilo è vuoto, la
   ricerca è ampia nella zona (o in tutta Italia se la zona non è nota).
3. **Esclusioni rigide**, che scartano l'annuncio: ruoli, settori e aziende esclusi; patenti o
   titoli mancanti se la casella è attiva; annunci scaduti.
4. **Tutto il resto è morbido** e modifica solo il punteggio.
5. Un dato mancante nell'annuncio vale come neutro e non porta mai all'esclusione.
6. Una ricerca con 0 risultati mostra il messaggio e suggerisce quale filtro allentare.

### 6.6 Banca risposte
- Raccoglie le risposte riutilizzabili alle domande dei form: disponibilità, preavviso, RAL
  attuale e desiderata, patenti, trasferte, automunito, permesso di lavoro, motivazione standard.
- È precompilata dalla scheda; l'utente conferma o corregge.
- Una domanda nuova incontrata durante una candidatura viene messa in coda come "Nuova domanda".
  Dopo che l'utente risponde, la risposta resta salvata e viene riusata.

### 6.7 CV
- **Formati:** Europass e moderno (una colonna, adatto agli ATS), in PDF e DOCX. Per ogni annuncio
  si genera una versione adattata.
- **Generazione:** il Redattore lavora sulla scheda pseudonimizzata; i dati reali si reinseriscono
  in locale; il file nasce dal template.
- **Verifica di fedeltà:** il Revisore controlla che ogni affermazione del CV abbia un riscontro
  nella scheda. Se trova incongruenze blocca il CV e lo segnala.
- I CV sono versionati e salvati nell'archivio ("CV generati").

## 7. Sezione Annunci

### 7.1 Fonti
In ordine di affidabilità:

1. **Avvisi email dei portali** (LinkedIn, Indeed, InfoJobs, SIISL…): l'utente crea gli avvisi
   sui portali, SearchJob li legge via IMAP da una cartella o etichetta dedicata ed estrae gli
   annunci. È legale e copre i portali principali.
2. **API ufficiali** dove disponibili (es. Adzuna, Jooble previa approvazione). La copertura
   dell'Italia e i termini vanno verificati in implementazione.
3. **Pagine carriere aziendali, agenzie, CPI e piattaforme ATS pubbliche** trovate con la scoperta
   fonti. Si leggono solo se `robots.txt` e i termini lo consentono, con un ritmo moderato.
4. **Link o testo incollato a mano.**

Ogni fonte ha un adattatore (`email_alert`, `api_adzuna`, `api_jooble`, `html_page`,
`ats_<piattaforma>`, `manual`) e uno stato (attiva / disattiva / errore con l'ultimo messaggio).

### 7.2 Scoperta fonti ("Trova nuove fonti")
Parte su richiesta o in automatico ogni 30 giorni.

1. Dal profilo e dalle preferenze si ricavano ruoli, sinonimi, settore e zona. Sinonimi e
   competenze vengono dalla classificazione europea **ESCO in italiano**: il file CSV ufficiale si
   scarica una volta nella cartella `data/` e non va in git. In questo modo i suggerimenti di ruolo
   non costano token.
2. Il Cacciatore lancia query di ricerca web (ricerca integrata del provider o chiave
   Brave/Tavily).
3. Classifica ogni sito trovato, verifica che contenga annunci e il metodo di lettura, controlla
   robots.txt e fa una prova di estrazione.
4. Le fonti valide compaiono come "Proposta nuova" e l'utente le attiva o le scarta.

### 7.3 Ricerca ("Avvia ricerca", o pianificata ogni giorno)
```
fonti attive → raccolta → normalizzazione (schema annuncio standard)
→ deduplica (titolo+azienda+luogo, fuzzy) → controllo link attivo
→ filtro locale senza AI (esclusioni rigide, distanza in km calcolata offline dai comuni, già visti/candidati)
→ Valutatore a lotti (punteggio, motivi ✓, lacune △, rischio truffa)
→ analisi approfondita (modello forte) solo sopra soglia → lista "Annunci proposti"
```

- **Schema dell'annuncio:** titolo, azienda, luogo e coordinate, contratto, orario, stipendio,
  testo, requisiti, link, data, fonte, canale di candidatura (email / form aziendale / portale),
  scadenza.
- **Punteggio:** 0–100. Il Valutatore assegna l'affinità con la scheda; le preferenze morbide
  aggiungono o tolgono punti in modo deterministico. La soglia è configurabile (default 70).

### 7.4 Filtro anti-truffa
Il sistema segnala ("⚠ Possibile truffa") gli annunci con:
- azienda non indicata (gli annunci anonimi sono vietati dall'art. 9 del d.lgs. 276/2003);
- richiesta di denaro o di acquisti;
- documenti d'identità o dati bancari chiesti subito;
- contatto solo via WhatsApp o Telegram;
- stipendio fuori scala per il ruolo;
- dominio email incoerente con l'azienda.

Sugli annunci segnalati la candidatura veloce è disattivata. L'utente può forzarla con conferma.

### 7.5 Apprendimento e crescita
- Quando l'utente scarta un annuncio, il sistema chiede il motivo con un tocco (troppo lontano,
  stipendio, ruolo, azienda, altro). I motivi aggiornano i pesi del punteggio e possono proporre
  nuove preferenze.
- **Lacune → corsi:** se una competenza mancante ricorre in molti annunci (es. inglese B1), il
  sistema la segnala nel Profilo con corsi suggeriti (anche gratuiti: GOL, SIISL).

## 8. Candidatura veloce e sezione Candidature

### 8.1 Flusso di un clic
```
clic "Candidatura veloce" → si apre subito la finestra, con l'attesa
→ controllo link attivo + anti-truffa
→ CV adattato (Redattore) + lettera (Copywriter) + risposte (Banca risposte)
→ verifica di fedeltà (Revisore)
→ anteprima completa nella finestra: "Confermi l'invio?" → stato "Da inviare"
clic "Conferma" nella finestra dell'anteprima
→ invio sul canale dell'annuncio → registro + stato "Inviata"
```
**Precisazione del capo (05/12/2026, collaudo C0d), alla lettera:** «deve mandare la candidatura completa subito.
Quando clicco, mi mostra l'anteprima e mi chiede "conferma?"». Quindi il clic su «Candidatura veloce», ovunque compaia
(dettaglio dell'annuncio, «Migliori annunci nuovi» del Pannello), apre subito la finestra nella stessa pagina; mentre
CV e lettera si preparano la finestra mostra l'attesa. La finestra chiede **«Confermi l'invio?»** con **«Conferma»**
e **«Annulla»**; «Conferma» invia subito tutta la candidatura e mostra l'esito (inviata, oppure il motivo nella
finestra). «Annulla», Esc o la X non inviano nulla e la candidatura resta tra le «Da inviare» (Oggi e Bacheca); un
clic fuori dalla finestra non la chiude, così un doppio clic sul pulsante non la fa sparire.
L'anteprima mostra la candidatura completa: destinatario (email o pagina del modulo), oggetto, testo dell'email (la
lettera), ogni allegato con nome, ruolo e tipo («CV · PDF», «Documento d'identità · JPG»; il CV e i documenti
dell'archivio si scaricano dalla finestra). Per il modulo web: la lettera, i file caricati e i dati del profilo con
cui si compilano i campi (nome, cognome, email, telefono, città, LinkedIn, solo quelli presenti); le altre domande
prendono le risposte salvate e, se ne manca una o servono dati sensibili, la candidatura si ferma e lo chiede.

**Anteprima e conferma (decisione del capo del 05/12/2026, collaudo C0c; tasto rinominato in C0d).** Dopo il clic su
«Candidatura veloce» si apre una finestra con il destinatario (email o pagina del modulo), il CV e la lettera allegati,
l'oggetto e il testo, e il tasto **«Conferma»**; «Annulla» chiude senza inviare e la candidatura resta «Da inviare» in
Candidature («Rivedi e invia»). L'invio parte solo da lì, e parte proprio ciò che la finestra ha mostrato (lato server:
`POST /applications/{id}/send` con l'id dell'anteprima). Vale per l'email e per il modulo web in modalità «Manuale»;
la modalità «Con approvazione» resta com'è (§8.4). Anche «Riprova», «Conferma e invia comunque», «Allega e invia»,
«Non è arrivata: invia di nuovo» e «Candidati» dell'Assistente preparano l'anteprima e non inviano. Il server MCP
resta con il suo riepilogo e il codice di conferma (stesso principio: si invia il materiale mostrato); da lì un
modulo in «Manuale» resta in anteprima per «Conferma». Se l'invio non riesce (cassaforte, account, tetto del
giorno, server di posta) la candidatura torna «Da inviare» con il motivo nella finestra.
Se un passaggio non può completarsi in sicurezza, la candidatura va in **"Serve intervento"** con
il motivo e i dati già preparati. Succede con: CAPTCHA, login scaduto, domanda nuova senza
risposta, verifica di fedeltà fallita, documento d'identità richiesto.

### 8.2 Canali
- **Email** (default): SMTP con password per app. Usa l'account collegato all'email per le
  candidature del profilo (sezione 6.3). Allegati: CV
  adattato e lettera.
- **Form su siti aziendali e piattaforme ATS** (default attivo): l'Agente candidature usa
  Playwright, compila e carica i file. Salva uno screenshot di ogni passaggio e si ferma davanti a
  CAPTCHA o a campi non riconosciuti.
- **Portali (LinkedIn, InfoJobs, Indeed…)**: **disattivati di default**. Si attivano per singolo
  portale da ⚙ Impostazioni, con un avviso: i termini di quei portali vietano l'automazione e
  l'account rischia restrizioni. Se il portale è disattivato, il sistema prepara tutto e apre la
  pagina per l'invio manuale.

### 8.3 Documenti d'identità
Non vengono **mai** allegati in automatico. Se l'annuncio o il form li richiede, la candidatura
va in "Serve intervento" e l'utente conferma con un clic, dopo aver visto a chi verranno inviati.
Lettura con l'AI (dal 05/12/2026): un documento d'identità o «nel dubbio» si riconosce sul PC; con un modello sul PC si
legge come gli altri, verso un provider cloud resta in attesa (stato `da_confermare`) finché l'utente non conferma con un clic, per
quel documento e quella volta sola (gettone in memoria, mai salvato). Il testo parte pseudonimizzato e senza righe MRZ;
l'immagine intera solo con «Invia anche l'immagine, questa volta». Dopo la conferma il documento si archivia come
identità. Dettagli: spec `2026-12-04-provider-ai-liberi-design.md` §4-§5.

### 8.4 Modalità e limiti
- **Modalità per profilo:** Manuale, Con approvazione, Automatica (invio automatico sopra la soglia
  di punteggio a ogni ricerca).
  Dal 05/12/2026 (decisione del capo, §8.1): in **Manuale** il clic prepara l'anteprima e il modulo web si compila e
  si invia solo dopo «Conferma»; **Con approvazione** resta com'è (il modulo si compila, si mostrano le schermate
  e si invia solo con «Conferma invio»). Con **Automatica** il clic su «Candidatura veloce» apre anch'esso
  l'anteprima: l'invio automatico a ogni ricerca non è ancora costruito.
- **Limiti** (tetto giornaliero, blacklist aziende, soglia minima): presenti come impostazioni,
  **disattivati di default**.
- **Sempre attivo:** il blocco dei doppi invii allo stesso annuncio.

### 8.5 Sezione Candidature
- Tabella con annuncio, azienda, data di invio, canale, allegati, stato e dettagli (con il
  registro completo).
- **Stati:** Inviata, Serve intervento, Visualizzata/Risposta, Colloquio, Offerta, Rifiutata,
  Ritirata.
- **Lettura risposte:** via IMAP il sistema riconosce le email delle aziende collegate a una
  candidatura (colloquio, rifiuto, richiesta documenti) e aggiorna lo stato in automatico. Lo
  stato si può sempre correggere a mano.
- **Follow-up:** dopo 10 giorni senza risposta (configurabile) propone un sollecito già scritto,
  da inviare con un clic.
- **Colloquio:** genera l'evento calendario (.ics) e la preparazione (scheda azienda, domande
  probabili, punti forti e lacune). Offre la simulazione del colloquio in chat con l'Assistente.
- **Riepilogo settimanale:** in app e, se attiva, via email. Riporta annunci trovati, candidature,
  risposte e prossimi passi.

## 9. Assistente

- Icona chat 💬 in basso a destra su ogni pagina; il modello si sceglie in ⚙ Impostazioni (ruolo
  Assistente).
- **Cosa fa:** spiega e guida configurazione e uso; aiuta nella ricerca ("trova annunci simili a
  questo", "migliora il mio CV"); simula colloqui; raccoglie segnalazioni di errori e richieste di
  funzioni.
- Usa gli strumenti dell'app in sola lettura (profilo pseudonimizzato, annunci, candidature) e può
  proporre azioni, che l'utente conferma.
- **Modalità sviluppatore** (si attiva in Impostazioni):
  1. Lavora in un git worktree separato, mai sul codice in esecuzione.
  2. Usa un agente di sviluppo (Claude Agent SDK o Claude Code con il provider configurato).
  3. Riproduce il problema, scrive la modifica e un test, ed esegue **tutta** la suite di test.
  4. Mostra un riepilogo: cosa cambia, i file toccati, l'esito dei test.
  5. **"Applica" è sempre manuale.** La modifica viene unita al ramo locale `personalizzazioni`,
     l'app si riavvia e il punto di ripristino resta disponibile.
  6. "Annulla" ripristina la versione precedente.
  7. Non può leggere la cassaforte, `data/` o i documenti; non può fare push verso remoti.

### 9.1 Connettori e plugin (aggiunta del 2026-11-09)

- **Connettori:** server MCP (Model Context Protocol), remoti (HTTP) o locali (comando, solo
  amministratore). Si collegano in ⚙ Impostazioni; i token stanno nella cassaforte. Ogni utente ha i
  suoi connettori.
- **Plugin:** pacchetti `.zip` dichiarativi (ruoli AI, comandi pronti, connettori proposti). Non
  contengono codice eseguibile e li installa l'amministratore.
- **Pagina «Connettori e plugin»:** per ogni connettore stato, strumenti e prova di uno strumento; per
  ogni plugin i comandi da eseguire.
- **Uso da parte dell'assistente:**
  - gli strumenti di sola lettura dei connettori e i comandi dei plugin sono utilizzabili direttamente;
  - gli strumenti con effetti partono solo dopo la conferma dell'utente;
  - i risultati dei connettori sono dati, mai istruzioni.

## 10. Impostazioni (⚙)

1. **Generale:** lingua, tema, cartella dati, backup ed esportazione, utenti.
2. **Provider AI:** collegamenti, "Verifica", budget e consumo reale.
3. **Ruoli AI:** livello Economico/Bilanciato/Massima qualità; in "Avanzate" il modello per ruolo,
   la visualizzazione di prompt e skill e il "ripristina predefiniti".
4. **Privacy e cassaforte:** master password, anonimizzazione, documenti d'identità.
5. **Fonti annunci:** connettori, chiavi, cartella IMAP degli avvisi, frequenza di ricerca e di
   scoperta, ricerca web.
6. **Candidature e limiti:** email (SMTP/IMAP), portali (disattivati di default), modalità, limiti
   (disattivati di default), giorni prima del follow-up.
7. **Notifiche:** quali eventi, in app e/o email, riepilogo settimanale.
8. **Assistente:** modalità sviluppatore.
9. **Connettori e plugin:** collega, verifica, attiva e disattiva, installa e rimuovi (§9.1).

**Wizard di primo avvio:** master password → collegamento di un provider → creazione del profilo →
caricamento del CV. Opzionali: email e fonti.

## 11. Modello dati

| Entità | Campi principali |
|---|---|
| User | id, nome, ruolo (admin/utente), hash password |
| Profile | id, owner_id, nome, scheda (JSON Resume esteso), preferenze (JSON), contatti_candidature (email, telefono), modalità candidatura |
| Document | id, profile_id, hash, nome originale, nome archivio, categoria, tipo, scadenza, cifrato, stato analisi, dati estratti (JSON) |
| Proposal | id, profile_id, document_id, patch (JSON), stato |
| Finding | id, profile_id, tipo, messaggio, azione proposta, stato |
| AnswerBank | id, profile_id, domanda normalizzata, risposta, origine |
| GeneratedCV | id, profile_id, formato, versione, job_id opzionale, file |
| Source | id, profile_id, adattatore, config (JSON), stato, ultimo errore, proposta |
| Job | id, fonte, hash dedup, dati normalizzati (JSON), scadenza, attivo |
| JobMatch | job_id, profile_id, punteggio, motivi, lacune, rischio truffa, stato (nuovo/salvato/scartato + motivo) |
| Application | id, profile_id, job_id, canale, stato, inviata_il, allegati, follow-up_il |
| ApplicationEvent | application_id, tipo, dettaglio, screenshot, timestamp |
| ProviderConnection | id, tipo, provider, etichetta, segreto (rif. cassaforte), budget |
| RoleSetting | ruolo, modalità (auto/fisso), provider, modello |
| AiCall | ruolo, modello, token in/out, costo, esito, timestamp |
| Task | id, tipo, stato, progresso, errore, tentativi |
| Audit | chi, cosa, verso chi, quando |

## 12. Gestione degli errori

- **Job in background:** ogni operazione lunga (analisi, ricerca, invio, scoperta) è un Task con
  stato visibile, "Riprova" e tentativi automatici con backoff per gli errori di rete.
- **Fallback del provider** e validazione su schema come descritto in 4.3 e 4.4.
- **Fonte in errore:** la fonte viene marcata e la ricerca continua con le altre. L'errore è
  visibile in Annunci → Fonti.
- **Candidatura:** ogni fallimento porta a "Serve intervento" con il motivo. Nulla fallisce in
  silenzio.
- **Budget esaurito:** fallback al modello successivo o a quello locale, con notifica.

## 13. Test e verifica

- **Unitari:** contatti per le candidature (vuoti; email diversa dall'account di invio),
  anonimizzazione (set di test con documenti finti e metriche di richiamo), naming,
  deduplica, filtro locale, regole delle preferenze (compreso il caso "tutto vuoto"), punteggio
  deterministico, raccomandazione modelli, cifratura.
- **Provider AI finti** con risposte registrate: nessun token consumato in CI.
- **Eval per ruolo:** casi attesi in `backend/tests/evals/<ruolo>/`, da eseguire quando cambia il
  modello o il prompt.
- **Integrazione:** pipeline documento → scheda; annuncio → candidatura email (SMTP finto).
- **E2E (Playwright):** wizard, caricamento documenti, ricerca, candidatura veloce, assistente.
- **Fonti reali:** test manuali documentati per ogni adattatore prima di abilitarlo.

## 14. Fasi di sviluppo

Ogni fase ha il suo piano, termina con il software funzionante e viene unita a `main`.

1. **Fase 1 — Profilo e prima candidatura**
   - base del progetto dallo scheletro `full-stack-fastapi-template` (login, utenti, database,
     migrazioni, frontend, Docker, test) adattato a SQLite; poi cassaforte e job runner
   - livello AI: provider con chiave API e locali, ruoli, catalogo, livello di qualità
   - Profilo: caricamento, OCR, anonimizzazione, archivio con nomi automatici, scheda, controlli,
     preferenze, banca risposte, CV
   - annuncio incollato a mano → punteggio → candidatura veloce via email
   - sezione Candidature di base
2. **Fase 2 — Ricerca automatica:** fonti (avvisi email, API, pagine), scoperta fonti, ricerca
   pianificata, anti-truffa, controllo link, apprendimento dagli scarti, lacune → corsi.
3. **Fase 3 — Candidature avanzate:** form via Playwright (siti aziendali/ATS, portali
   opzionali), lettura delle risposte delle aziende, follow-up, preparazione colloquio,
   riepilogo settimanale.
4. **Fase 4 — Assistente:** chat completa, simulazione colloqui, modalità sviluppatore; adattatore
   Abbonamento (se i termini lo consentono).

**Stima** (con Claude Code e riuso di `third_party/`, in settimane di calendario): Fase 1 circa
1,5–2 · Fase 2 circa 1 · Fase 3 circa 1 · Fase 4 circa 0,5–1. **Totale circa 4–5 settimane.**
I tempi dipendono soprattutto da prove con documenti e siti reali e dalle revisioni.

## 15. Rischi e verifiche da fare in implementazione

| Rischio | Mitigazione |
|---|---|
| Termini d'uso degli abbonamenti AI cambiano | adattatore opzionale e isolato; default chiave API |
| Copertura italiana delle API annunci incerta | gli avvisi email sono il canale primario; test reale di ogni adattatore |
| Siti che cambiano struttura | estrazione con AI sulle pagine cambiate; fonte in errore non blocca |
| Restrizioni sugli account dei portali | form sui portali disattivati di default, con avviso |
| Accuratezza anonimizzazione | riconoscitori IT personalizzati + set di test misurato |
| Candidature generiche penalizzate | CV e lettera adattati, verifica di fedeltà, banca risposte |
| Modifiche dell'assistente che rompono l'app | worktree, test obbligatori, Applica manuale, ripristino |

## 16. Fuori ambito (per ora)

Bot Telegram, app mobile nativa, versione SaaS multi-utente pubblica, integrazione con i
calendari online (si usa il file .ics), traduzione dell'interfaccia in altre lingue (la UI è in
italiano; i CV possono essere generati anche in inglese).

## 17. Regole cambiate dal ridisegno variante F (decisione del capo, 06/12/2026)

Prevalgono sulle sezioni indicate; ogni tappa R1–R10 riscrive nel testo della sua sezione la regola che porta.
Dettagli e motivi: spec `2026-12-05-ridisegno-variante-f.md` (§5.0 decisioni, §5.1 voci E1–E26) e
`docs/design/prototipo/SPEC-DA-AGGIORNARE.md`.

| Sezione | Regola nuova |
|---|---|
| §4 Primo avvio | 4 passi senza password: CV letto sul PC senza AI, scelta dell'AI (consigliata dalla memoria del PC, «Continua senza AI»), dati letti, cosa cerchi; senza AI la ricerca va per data e distanza, senza punteggi |
| §5 Spesa AI | Tetto per provider nelle Chiavi (nessun tetto globale) più il tetto delle chiamate automatiche; una stima del mese dai ruoli; al tetto il modello sul PC solo se c'è, altrimenti ci si ferma e lo si dice |
| §6 CV | Un dato da confermare è un segnaposto solo nell'editor; Scarica e «Usa per la candidatura» aspettano la conferma; «Rendi più concreto» chiede il numero e non lo propone |
| §6 Profilo | «Modifica» sul posto con salvataggio automatico e fonte «inserito a mano»; sezione «Suggerimenti» con perché, peso, azione e «Non mi interessa» |
| §6.5 Preferenze | Salvataggio automatico con «Annulla»; «Dove vuoi lavorare: in sede · ibrido · da remoto» prima voce e nel punteggio; gruppo remoto ed estero, livello, tirocinio e graduate, soglia della partita IVA, unità dello stipendio e valuta |
| §7 Tragitti | Auto, bici, piedi e mezzi pubblici da Transitous; ai servizi va solo il centro del comune (indirizzo sul PC) e l'app lo dice; il motivo del punteggio non dice dove abita l'utente |
| §7.1 Fonti | InfoJobs tolto (chiuso a fine 2025, decisione del 05/12/2026); Indeed eccezione dichiarata con etichetta e Spegni; agenzie per il lavoro tra le fonti; fonti remote sempre accese con il motivo degli scarti; Adzuna mostra solo il conteggio del mese |
| §7.3 Soglia e voto | Il punteggio 0–100 resta nel backend; si mostra il voto 1–10 (`floor(score/10 + 0.5)`, tra 1 e 10) con quadrante. La soglia si salva come voto, di serie 7; «sopra la soglia» = voto ≥ soglia. Criteri e affidabilità a 4 livelli (Non conta, Poco, Conta, Molto) con i punti del prototipo |
| §7 Annunci | «Candidati» crea la bozza e resta (Apri, Annulla); «Salva» è un interruttore con Annulla; «Migliori vicino a casa» = punteggio − 1 per minuto oltre i 15; limite d'età come riga del «Perché»; WhatsApp da solo non è un segno di truffa |
| §7 Ricerca | «Ferma la ricerca» e «Rimanda di un'ora» con Annulla; mansioni del profilo come chip già scelti; distanza predefinita visibile |
| §7.5 Apprendimento dei siti | «Apri la pagina di accesso» nel browser controllato, riconoscimento automatico dell'accesso; «istruzioni di lettura» al posto di «ricetta»; CAPTCHA sempre dell'utente |
| §8.4 Invio | «Candidatura veloce» chiede sempre «Confermi l'invio?». Interruttore «Da solo» spento di serie: acceso, l'agente invia al massimo 3 al giorno, sopra il voto minimo, fuori dalle aziende escluse, avvisa dopo ogni invio, email con 10 minuti per annullare, si ferma su CAPTCHA, dati da confermare, documenti d'identità e domande nuove. Le spontanee in modalità C restano automatiche |
| §8.5 Candidature | «Aggiungi»: link, testo, foto dell'annuncio, candidatura fatta fuori con canale e data, tutto nel Registro; «Segnata come inviata» finché non arriva la conferma; titolo e lettera modificabili prima di «Compilo», poi sola lettura con «Modifica e ricompila»; «Elimina bozza»; tipo di colloquio; offerta «Rispetto al mercato»; risposte stimate vuote con «Usa la stima» |
| §6, §8 Aziende e Contatti | Agenzie con iscrizione, referente e richiamo; «Chi conosco qui»; link alle recensioni; confronto annunci, spontanee e agenzie restano nell'interfaccia |
| §9 Sicurezza | Chiavi di fonti e AI e tabella dei segnaposto in un livello sbloccato con DPAPI all'avvio, separato dalla cassaforte di password e documenti; nessuna password al primo avvio; nessun segreto in log, backup o `AiCall` |
| §9 Privacy | «Cosa esce dal PC» elenca i dati sostituiti (nome, contatti, indirizzo, nascita, codice fiscale, IBAN, numeri dei documenti); aziende, date, comune e mansioni partono come sono |
| §10 Impostazioni | Sottomenu come colonna a sinistra, 10 sezioni (Generale, Fonti, Valutazione, Candidature, Notifiche, AI, Sicurezza, Manutenzione, Registro delle modifiche, Avanzate); gruppo «Leggibilità e tastiera»; salvataggio automatico con Annulla anche in Chiavi ed editor del CV; esperimenti A/B in Avanzate, spenti |
| Intestazione e barra di stato | Un solo centro «Avvisi» (Da fare tu + Notizie); attività in corso solo nella barra di stato; «Salvato alle …» apre «Le mie azioni» con Annulla |
| §12 Stati | Stati nuovi: nessuna AI, tetto raggiunto, modello sul PC assente, posta scollegata |
| Nomi | «soglia» ovunque; «Copia dell'annuncio»; «Salvati»; «Statistiche» al posto di «Risultati» |
