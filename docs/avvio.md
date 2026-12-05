# Avviare SearchJob

## Windows: doppio clic (senza Docker)

1. Scarica o clona SearchJob in una cartella **corta e fuori da OneDrive**, ad esempio `C:\SearchJob`.
2. Doppio clic su **`Avvia SearchJob.bat`**. Il primo avvio richiede qualche minuto e fa tutto da solo:
   - installa, solo per il tuo utente e senza permessi di amministratore, `uv` (Python), `bun`
     (interfaccia) e Chromium (PDF dei CV);
   - crea `.env` con segreti casuali e l'account interno. Non serve accedere: SearchJob entra da solo
     (la password in `data\primo-accesso.txt` serve solo con l'interruttore «Più utenti»);
   - prepara l'interfaccia e il database, poi apre il browser su `http://localhost:8000`, oppure sulla
     prima porta libera;
   - crea il collegamento **SearchJob** sul Desktop.
3. Nella procedura guidata inserisci le **chiavi dei provider AI** (niente master password: la cassaforte
   si apre da sola con una chiave legata al tuo account Windows, in `data\vault.key`).

**Ogni avvio successivo:**
- fa il backup dei dati in `data\backup`, tenendo le ultime 5 copie e, per ogni versione precedente del
  database, l'ultima copia fatta prima dell'aggiornamento (non sparisce mai con i backup successivi);
- se la cartella è un clone git, l'app controlla da sola (all'avvio e ogni 6 ore) se su GitHub c'è una versione
  nuova: sotto l'intestazione compare **«C'è una versione nuova di SearchJob»** e in Impostazioni → Sistema,
  scheda **Aggiornamenti**, ci sono i titoli delle novità e il pulsante **Aggiorna** (il controllo scarica solo
  la storia di git: nessun dato tuo esce dal PC);
- se SearchJob è già acceso, apre solo il browser;
- salta i passi che non servono: le dipendenze del backend (`uv sync`) e dell'interfaccia (`bun install`) solo
  se `uv.lock`/`pyproject.toml` o `bun.lock`/`package.json` (o `uv.toml`, `bunfig.toml`, `.npmrc`) sono cambiati, Chromium solo se manca la versione
  chiesta da Playwright, migrazioni e account solo se il database non è all'ultima versione o l'account manca;
- apre il browser appena il server risponde.

**Tempi dell'avvio.** In `data\logs\avvio.log` ogni passo scrive una riga `[tempo] <passo>: <secondi> s`, con
«(saltato: non è cambiato nulla)» se non serviva, e alla fine `[tempo] pronto: <secondi> s dall'avvio`.
Un passo si salta solo se l'impronta dei suoi file d'ingresso, salvata dentro il risultato (`.venv`,
`node_modules`) **dopo** che il passo è riuscito, è uguale a quella di adesso e il risultato c'è ancora;
con qualunque dubbio il passo si esegue (`scripts/avvio_passi.py`). Per rifare tutto come una volta:
`set AVVIO_COMPLETO=1` in una finestra di comando, poi `Avvia SearchJob.bat` dalla stessa finestra.
La CI misura l'avvio su Windows con `avvia.ps1 -Misura` (niente browser, server spento appena risponde).

**Per spegnerlo:** doppio clic su **`Ferma SearchJob.bat`**.

**Rete di casa.** Di default SearchJob risponde solo da questo PC. Per usarlo da telefono o tablet metti
`ACCESSO_RETE=true` in `.env` e riavvia, poi apri `http://<IP-del-PC>:8000`.

**Tesseract** (lettura dei documenti scansionati) è facoltativo:
`winget install UB-Mannheim.TesseractOCR`.

**Se qualcosa non va,** i registri sono in `data\logs`: `avvio.log` (avvio e spegnimento; oltre 1 MB diventa `avvio.log.old`) e `server.log`
(errori del server con i dettagli, a rotazione: 3 file da 2 MB).
- Se l'interfaccia non si ricompila, SearchJob parte con la versione precedente e mostra sotto l'intestazione
  l'avviso giallo **«Interfaccia non aggiornata»** con la data: i dettagli sono in `avvio.log`, al prossimo
  avvio si riprova e l'avviso sparisce da solo.
- **Aggiorna** chiede conferma, poi SearchJob si chiude e `avvia.ps1` fa backup di `data`, `git pull`,
  dipendenze, migrazioni e interfaccia, poi riparte da capo con la versione nuova. Se un passo non riesce
  (anche la compilazione dell'interfaccia: una build fallita annulla l'aggiornamento) torna da solo alla versione e ai
  dati di prima e l'app mostra **«Aggiornamento non riuscito»** (si chiude con «Chiudi»; dettagli in
  `avvio.log`). Con file di SearchJob modificati a mano l'aggiornamento con un clic non parte.
- Se il backup dei dati non riesce, l'avvio si ferma con un messaggio e il database **non** viene aggiornato:
  i dati restano come prima.

## Con Docker (consigliato)

1. Installa Docker Desktop (Windows/Mac) oppure Docker Engine (Linux).
2. Nella cartella del progetto copia `.env.example` in `.env` e cambia i valori `changethis`:
   - `SECRET_KEY`: una stringa lunga e casuale;
   - `FIRST_SUPERUSER` e `FIRST_SUPERUSER_PASSWORD`: il tuo account amministratore.
   Togli la riga `FASTAPI_ENV=development` per l'uso normale.
3. Avvia: `docker compose up -d --build`
4. Apri **http://localhost:8000**. Dagli altri dispositivi di casa usa `http://<IP-del-PC>:8000`.

L'immagine include Tesseract (OCR in italiano) e Chromium (PDF dei CV). I dati restano nella cartella
`data/` (database, documenti cifrati): **fai backup regolari** da ⚙ Impostazioni o con `POST /api/v1/backup`.

## Menu
Il menu a sinistra è diviso in gruppi: **Oggi** (Dashboard), **La mia ricerca** (Annunci, Candidature, Aziende),
**Io** (Profilo, Preferenze), **Persone e scadenze** (Contatti, Obblighi) e in fondo Collegamenti, Impostazioni e
Utenti. Risultati e Confronto offerte sono schede della sezione Candidature; gli Errori si aprono dall'icona in
alto.

## Primo avvio

1. SearchJob si apre già dentro, senza schermata di accesso.
2. La procedura guidata ha 4 passi (quello della master password compare solo su installazioni vecchie,
   una volta sola, per passare alla chiave automatica):
   - **Collega l'AI**: chiave API (es. Anthropic) oppure un modello locale (Ollama). Si può saltare;
   - **Il tuo profilo**: basta un nome;
   - **Cosa cerchi e dove**: mansioni e zona, salvate nelle Preferenze. Si può saltare;
   - **Il tuo CV**: trascinalo; puoi saltare e caricarlo dopo.
3. Dopo un riavvio non serve sbloccare nulla: la cassaforte si apre da sola. Copia `data\vault.key` insieme ai
   backup di `data\`, perché senza di essa documenti e chiavi salvati non si leggono.

## Email per le candidature

Pagina **Collegamenti** (menu in basso), sezione Email: indirizzo e **password per le app** (non la password normale):
- Gmail: Account Google → Sicurezza → Verifica in due passaggi → Password per le app;
- Outlook/Hotmail: account Microsoft → Sicurezza → Password per le app.
Usa "Invia prova" per controllare.

## Ricerca automatica (pagina Annunci)
SearchJob cerca da solo una volta al giorno; con **Avvia ricerca**, accanto al titolo della pagina, parte subito.
Sotto compare la barra con la fonte che sta leggendo, gli annunci raccolti e quelli valutati (anche per la
ricerca partita da sola). Le fonti sono nella
scheda **Fonti** della pagina Annunci:
- **Cerca nuove fonti** (gratis, senza AI): mansioni e zona sono già compilate dalle Preferenze e si possono
  cambiare; la barra mostra le ricerche fatte e i siti controllati. I siti trovati restano in «Proposte».
- **Aggiungi a mano**: incolli un sito o una pagina «lavora con noi» e SearchJob la classifica.
- **Proposte**: «Attiva» (annunci letti direttamente), «Impara» (sito da imparare con l'AI, una volta: chiede
  prima il costo), «Usa gli avvisi email» (accende anche la fonte degli avvisi), «Scarta».
- **Da sistemare**: chiave mancante, sito cambiato («Reimpara» o «Smetti di leggerlo»), errori.
- **Fonti attive**: interruttore per leggerla o no, «Elimina» per i siti aggiunti.
- **Avvisi email** (LinkedIn, Indeed, InfoJobs…): i portali non si leggono direttamente, ma i loro avvisi sì.
  1. Sui portali crea gli avvisi di lavoro, cioè le ricerche salvate con notifica via email.
  2. Nella tua email crea un filtro che sposta quegli avvisi nella cartella o etichetta **Annunci**.
  3. In **Collegamenti** › Email controlla il nome della cartella. Il server IMAP si ricava
     da quello SMTP.
  4. In Annunci → Fonti attiva **Avvisi email**. SearchJob legge la cartella senza segnare niente come
     letto e non conserva il testo delle email.
- **Adzuna** e **Jooble**: chiavi gratuite (developer.adzuna.com, jooble.org/api/about) da inserire in
  Fonti → *Chiavi API delle fonti*, poi spunta la fonte.
- **Trova nuove fonti**: cerca sul web pagine "lavora con noi", agenzie e siti di selezione della tua zona.
  - Quelle trovate compaiono come **Proposta nuova**: le attivi tu.
  - Per la ricerca web basta il motore gratuito; con una chiave **Tavily** i risultati sono più completi
    (facoltativa).
- **Scarta**: scegli il motivo (troppo lontano, stipendio, ruolo, azienda, altro). SearchJob abbassa il
  punteggio degli annunci simili e, dopo qualche scarto, nel Profilo propone di aggiornare le preferenze.
  Non cambia mai niente da solo.
- Una fonte con un problema (chiave mancante, sito irraggiungibile) mostra l'errore e non blocca le altre.

## Candidature avanzate (pagina Candidature)
- **Moduli dei siti aziendali e dei siti di selezione:** «Candidatura veloce» compila il modulo da solo,
  con CV e lettera allegati e uno screenshot di ogni passaggio, che trovi nei Dettagli.
  - Si ferma e chiede a te («Serve intervento») davanti a CAPTCHA, login, documenti d'identità, domande
    sensibili (categorie protette, stato civile, figli, data di nascita, codice fiscale) o domande nuove.
    Le domande nuove finiscono nella banca risposte: rispondi una volta e verranno riusate.
  - In modalità «Con approvazione» il modulo viene compilato ma non inviato: premi **Conferma invio**.
  - LinkedIn, Indeed e InfoJobs non vengono mai automatizzati: SearchJob prepara tutto, l'invio lo fai tu
    dal portale.
- **Risposte delle aziende:** SearchJob legge la casella in sola lettura, una volta l'ora (la cartella è in
  ⚙ Impostazioni → Email candidature, predefinita INBOX). Riconosce colloqui, rifiuti e richieste di
  documenti e aggiorna lo stato.
  - Nel dubbio non cambia nulla e ti avvisa.
  - Lo stato si corregge a mano dai Dettagli; da quel momento non viene più cambiato in automatico.
- **Solleciti:** dopo 10 giorni senza risposta (modificabile) trovi una bozza nei Dettagli. La puoi
  modificare e la invii con un clic, una sola volta. Non parte mai da sola.
- **Colloquio:**
  - indica data e luogo nei Dettagli;
  - **Scarica evento calendario** crea il file `.ics` per il calendario del telefono;
  - **Prepara** crea la scheda con le domande probabili, i punti forti e le lacune, solo dai tuoi dati.
- **Notifiche (🔔 in alto) e riepilogo settimanale:**
  - annunci sopra soglia, risposte, solleciti pronti e candidature che hanno bisogno di te;
  - il lunedì arriva il riepilogo, anche via email se lo attivi.
- ⚙ Impostazioni → **Ricerca e candidature**: soglia, frequenze, giorni prima del sollecito, limiti
  (disattivati di default), portali (con l'avviso sui termini d'uso) e riepilogo via email.

## Assistente (icona in basso a destra)

- Chiedi aiuto sull'uso dell'app, sui tuoi annunci e sulle candidature. L'assistente legge i tuoi dati
  in **sola lettura** e ti mostra cosa sta consultando.
- Può proporre un'azione: candidarti, aprire una pagina, inviare una segnalazione. Non parte nulla
  finché non premi il pulsante.
- Segnalazioni di errori e richieste di nuove funzioni: l'amministratore le legge con `GET /api/v1/feedback`.
- **Simulazione di colloquio:** in Candidature → Dettagli → «Simula il colloquio». Ricevi 8 domande e
  una valutazione dopo ogni risposta. Le risposte d'esempio usano solo fatti del tuo profilo.
- Il modello si sceglie in ⚙ Impostazioni → Ruoli AI (ruoli «assistente» e «intervistatore»).

## Collegamenti (connettori e plugin)
Una sola pagina, **Collegamenti**, per email, servizi, strumenti AI e plugin. Scegli il servizio, compila solo i
campi richiesti e premi **Collega**: SearchJob prima verifica che funzioni e solo allora lo salva e lo accende.
La scheda **Usa** prova gli strumenti dei servizi collegati e i comandi dei plugin.

- **Connettori (MCP):** collegano servizi esterni come posta, calendario o documenti. Si aggiungono in
  Collegamenti:
  - indirizzo `https://…` (o `http://localhost`) più un token facoltativo, che resta nella cassaforte;
  - per l'amministratore anche un comando locale, ad esempio
    `npx -y @modelcontextprotocol/server-filesystem /cartella`.

  «Verifica» elenca gli strumenti.
- Nella pagina **Connettori e plugin** provi ogni strumento. Quelli «con effetti», che inviano o
  modificano qualcosa, chiedono sempre conferma. L'assistente usa da solo solo gli strumenti di sola
  lettura che hai autorizzato tu, con la casella «L'assistente può usarlo senza chiedere»; gli altri te
  li propone, mostrando servizio, strumento e dati prima della conferma.
- **Plugin:** file `.zip` installati dall'amministratore. Contengono:
  - `plugin.yaml` con nome, versione e descrizione;
  - `roles/<ruolo>/` con role.yaml e system.md;
  - `comandi.yaml` con i comandi pronti e i loro campi;
  - `connettori.yaml` con i connettori proposti.

  Si accettano solo file di testo (yaml, md, json, txt): niente codice eseguibile.

## Modalità sviluppatore (solo amministratore)

Requisiti:
- Linux con **bubblewrap** (`sudo apt install bubblewrap`): il codice scritto dall'agente e i suoi test
  girano solo in questo sandbox (sola lettura tranne la copia, niente rete, `data/` e segreti nascosti);
- avvio da sorgente con git, non da Docker;
- `cd backend && uv sync --extra dev-agent`;
- un collegamento Anthropic in Impostazioni;
- l'app avviata con `scripts/avvio.sh`, che la riavvia dopo «Applica».

Come funziona:
1. Attivala in ⚙ Impostazioni → Assistente.
2. Dal pannello dell'assistente, «Modifica l'app»: descrivi la modifica.
3. L'agente lavora in una copia separata (`.devmode/`). Esegue i test del backend, il controllo dei tipi,
   il lint e la build. Poi mostra i file cambiati, le differenze e l'esito dei test.
4. **«Applica» è sempre manuale:** porta la modifica sul ramo locale `personalizzazioni` dopo un punto
   di ripristino (tag `ripristino-…`) e riavvia l'app. **«Annulla la modifica»** torna indietro.

Limiti:
- l'agente non legge `data/`, la cassaforte, i file `.env` o le chiavi, e non crea migrazioni del database;
- non usa la rete e non fa mai push;
- ogni richiesta è limitata a 40 passi e 2 USD.

## Sinonimi dei mestieri (ESCO, facoltativo)
Con la classificazione europea ESCO in italiano la ricerca riconosce i sinonimi dei mestieri (es.
"carrellista" ↔ "mulettista"), raggruppa le competenze per suggerire i corsi e, nel Profilo, mostra i
**ruoli vicini**: i mestieri che chiedono molte competenze che hai già, con quelle che mancano e i corsi noti.
Il calcolo avviene sul PC, senza rete. Senza ESCO tutto funziona lo stesso e il riquadro spiega come installarlo.
1. Su https://esco.ec.europa.eu/it/use-esco/download scegli l'ultima versione, formato **CSV**, lingua
   **italiano**, e scarica lo zip.
2. `python3 scripts/esco_download.py <percorso dello zip>`: copia `occupations_it.csv`, `skills_it.csv` e
   `occupationSkillRelations_it.csv` (relazioni tra mestieri e competenze, per i ruoli vicini) in `data/esco/`.
   Chi aveva installato ESCO prima di T14 rilancia lo script per avere anche le relazioni.
3. Riavvia SearchJob.

## Dashboard, fonti e aziende (Fase 5)

- **Dashboard** (pagina iniziale): totali del periodo, cosa fare oggi, migliori annunci, andamento,
  imbuto, mansioni e requisiti, stato del sistema. Il Profilo è su `/profilo`. Per gli annunci salvati
  prima dell'aggiornamento: `cd backend && uv run python -m searchjob.jobs.backfill` (una volta sola).
- **Trova fonti** (Annunci → Fonti): siti di annunci classificati senza AI. Per i siti «layout da
  imparare» l'AI scrive una ricetta una volta sola, dopo la conferma del costo. Limiti in
  **Impostazioni → Fonti annunci**: spegnere robots o la lista dei portali chiede conferma e resta nel
  registro di audit. La rete di casa resta sempre bloccata.
- **Concorsi e agenzie:** «Concorsi pubblici (inPA)», «Gazzetta Ufficiale» e «Agenzie per il lavoro»
  compaiono tra le fonti, spente: attivale se ti servono.
- **EURES e fonti da remoto:** EURES, Jobicy, Himalayas, We Work Remotely e Hacker News «Who is hiring?» sono
  accese di serie nei profili nuovi. In un profilo creato prima del 03/12/2026 possono essere rimaste spente:
  **Annunci → Fonti**, interruttore «Leggi …» accanto a ciascuna.
- **Netto e addizionali comunali:** per il netto preciso del tuo comune scarica una volta le tabelle
  MEF con `python3 scripts/fisco_download.py` (restano in `data/fisco/`, fuori dal repository).
- **Aziende** (candidature spontanee): «Trova aziende» → «Prepara selezionate» → «Invia selezionate».
  Al massimo 15 al giorno, una volta ogni 6 mesi per azienda; chi chiede di non essere contattato viene
  bloccato per sempre. Google Places è facoltativo: chiave nella cassaforte (`api:google_places`) e un
  tetto di spesa nella console Google; si conserva solo il `place_id`, come chiedono i termini.
- **Risultati:** imbuto, tassi per gruppo, esperimenti A/B e proposte con «Annulla». Soglie in
  **Impostazioni → Ricerca e candidature**.

### Norme di cui tiene conto
- **D.Lgs. 96/2026 (trasparenza salariale):** SearchJob non indica mai la retribuzione attuale e propone
  una risposta con la RAL desiderata.
- **GDPR e D.Lgs. 196/2003:** clausola privacy nel CV solo se l'annuncio la chiede (impostabile).
- **L. 68/99:** l'iscrizione alle categorie protette è cifrata nella cassaforte e non va mai all'AI.
- **Termini dei siti:** robots.txt e i portali che vietano la lettura sono rispettati per impostazione
  predefinita; dai dati di Google Places si conserva solo il `place_id`; i dati OpenStreetMap
  richiedono l'attribuzione «© OpenStreetMap contributors».

## Contatti (rubrica)

Voce **Contatti** nel menu: email, telefoni e referenti in un posto solo. Entrano da soli:
- dagli **annunci**: un referente con la sua email o il suo telefono diventa un contatto;
- dalle **aziende** cercate per le candidature spontanee;
- dalle **risposte** via email abbinate a una candidatura, con l'evento «email ricevuta»;
- **a mano** con «Aggiungi contatto»: basta un'email o un telefono.

**Quanto restano.** I contatti di un annuncio senza candidatura né risposta si cancellano dopo 90 giorni, oppure
subito se scarti l'annuncio. Con una candidatura o una risposta restano finché non li cancelli tu.

**Filtri:** Candidato, Mi ha risposto, Solo annuncio, Non contattare, Con promemoria.

**Scheda del contatto:**
- dati modificabili e la loro origine;
- **Scrivi email**: puoi partire da una bozza dell'AI, che non riceve mai nome, email o telefono del contatto;
- **Chiama** e **Segna chiamata**, con l'esito che va nello storico;
- **promemoria** («Per oggi», «Richiama il…», «Scrivi tra 2 settimane»), che compaiono in «Da fare oggi»
  della Dashboard;
- **Non contattare**: blocca anche l'azienda per le candidature spontanee. Una risposta «non contattatemi»
  lo imposta da sola.

Se due contatti sembrano la stessa persona (stesso nome e azienda), SearchJob propone di unirli, ma non lo
fa mai da solo.

## Appunti

L'icona **Appunti** nell'intestazione apre un bloc note laterale, che resta aperto mentre cambi pagina.
- Si salva da solo. Se la connessione cade, il testo resta nel browser e viene inviato appena torna.
- Ha **grassetto** e **liste di controllo**: si spuntano con un clic.
- **Collega a…**: seleziona un pezzo di testo e collegalo a un annuncio, una candidatura o un contatto.
  Nella loro scheda comparirà il riquadro «Dagli appunti».
- **Cronologia**: conserva una versione al giorno per 30 giorni e permette di ripristinarla. Il testo
  attuale resta nella cronologia di oggi.
- Con il foglio aperto in due schede, la seconda non sovrascrive la prima: compare il testo non salvato
  da copiare.

Gli appunti restano sul computer e **non vengono mai mandati all'AI**. Sono inclusi nel backup cifrato.

## SIISL e Supporto Formazione e Lavoro

SearchJob non legge SIISL in automatico: è un'app con accesso SPID/CIE senza API.
1. Su `siisl.lavoro.gov.it` attiva le notifiche email delle offerte.
2. In **Impostazioni → Email candidature** collega la casella che le riceve; nella fonte «Avvisi email
   dei portali» indica la cartella dove arrivano. Le offerte entrano negli Annunci come gli altri avvisi.
3. Se ricevi il **Supporto Formazione e Lavoro**, in **Preferenze** spunta la voce e inserisci la data
   dell'ultima conferma: 7 giorni prima della scadenza dei 90 giorni arriva un promemoria con il
   collegamento a SIISL. Dopo la conferma aggiorna la data.

Questi dati restano sul computer e non vengono mai mandati al provider AI.

## Tragitto, offerte, corsi e obblighi (Fase 8)
- **Tragitto reale:** in Preferenze › Tragitto scegli il mezzo, il consumo o l'abbonamento e «Entro N minuti». Nella
  scheda di un annuncio, «Tragitto e netto reale» mostra minuti, km, costo al mese e netto reale. I tempi arrivano dal
  server gratuito di OpenStreetMap (FOSSGIS), al massimo una richiesta al secondo; si inviano solo le coordinate dei
  comuni. Un tuo server OSRM si indica in Impostazioni › Ricerca annunci › Tragitto. Se lasci vuoto il prezzo del
  carburante si usa la media nazionale della settimana (MASE, scaricata da sola una volta a settimana).
- **Confronto offerte:** con almeno un'offerta, in Candidature compare «Confronta offerte». La tabella mostra netto,
  minimi CCNL, welfare, tragitto e netto reale; il migliore di ogni riga è evidenziato. «Prepara risposta» scrive una
  bozza per trattare: mai la retribuzione attuale, le altre offerte solo come cifra e solo se lo spunti. «Scrivi
  email» la invia a un contatto della rubrica legato alla candidatura.
- **Bacheca:** in Candidature, «Bacheca» mostra le colonne per fase; trascina una scheda o usa «Sposta in…».
- **Corsi gratuiti:** nel Profilo, sotto le competenze richieste spesso, «Cerca corsi gratuiti» fa una ricerca web
  (solo lacuna e regione) e salva i risultati 30 giorni. «Riassumi con l'AI» (al clic, con il tetto di token)
  legge la pagina del corso e dice requisiti, durata, sede e costo. «Segna come seguito» lo aggiunge al registro.
- **Obblighi NASpI e ADI:** pagina Obblighi (nel menu quando un sostegno è attivo, sempre dalle Preferenze): date dei
  sostegni, scadenze con la fonte ufficiale, convocazioni e registro delle attività da scaricare in PDF o CSV. I valori
  segnati «stima» vanno confermati con il CPI o il CAF. Questi dati non vanno mai all'AI.
- **Chiavi API:** «Verifica» mostra i modelli con icone e leggenda e cosa userebbe SearchJob; una chiave incollata nel
  campo sbagliato viene riconosciuta. Le chiavi gratuite (OpenRouter, Ollama, LM Studio, Reddit) si ricontrollano da
  sole ogni giorno; una chiave che non funziona più compare in «Da fare oggi».

## Quando qualcosa non va: «Indaga»
Ogni azione (un clic che salva, invia, cerca, verifica…) viene registrata con il suo esito. Se non dà il risultato
atteso, anche quando un lavoro in background finisce in errore o una ricerca non raccoglie annunci, compare subito un
avviso «Non riuscito: …» con due pulsanti:
- **Indaga:** l'Assistente spiega in parole semplici perché è successo e cosa fare. Se il problema è di un servizio
  esterno (es. Gmail), cerca anche la soluzione sul web e ti dà i link. Costa circa un centesimo e si paga una volta
  sola.
- **Ignora:** chiude l'avviso.

Il registro resta solo su questo computer per 30 giorni, senza password né email. Gli errori compaiono anche nella
pagina Errori.

## Avanzamento dei lavori: «Attività»
Quando SearchJob lavora in background (ricerca annunci, analisi di un documento, scoperta delle fonti,
compilazione di un modulo, controllo del profilo) compare una barra con la percentuale, la fase attuale
(es. «Fonte 2 di 5: leggo Indeed») e le fasi già fatte. L'icona «Attività» in alto elenca tutti i lavori in
corso e quelli finiti negli ultimi minuti, così l'avanzamento si vede anche cambiando pagina.

## Preferenze e Supporto Formazione e Lavoro
- Le Preferenze si salvano da sole poco dopo ogni modifica: in alto «Salvataggio…» e poi «Salvato ✓» (in errore
  «Riprova»). Con il minimo oltre il massimo non si salva finché il campo non torna valido.
- Il Supporto Formazione e Lavoro (promemoria SIISL ogni 90 giorni) è nella pagina Obblighi, con la data
  dell'ultima conferma e la prossima scadenza.

## Lingue e patenti nel Profilo
- La lingua si sceglie dal catalogo (circa 45 lingue con i nomi italiani di CLDR; si trova anche scrivendo
  «English» o «Romeno») o si scrive a mano; il livello va da A1 a C2 o «Madrelingua».
- Le patenti hanno tutte le categorie dell'art. 116 del Codice della Strada (AM, A1, A2, A, B1, B, BE, C1, C1E, C,
  CE, D1, D1E, D, DE), con la descrizione passando sopra la sigla; la CQC è a parte.

## Documenti: vedere, eliminare, seguire l'analisi
- **Formati:** PDF (anche misti con pagine scansionate e protetti solo contro la modifica), foto e immagini
  (JPG, PNG, HEIC del telefono, TIFF su più pagine), Word (DOCX; DOC se è installato LibreOffice), OpenOffice
  (ODT), RTF, testo, pagine web salvate, email `.eml` (gli allegati diventano documenti a sé) e archivi ZIP (un
  documento per file, con i limiti di sicurezza).
- **Foto e scansioni:** prima della lettura vengono raddrizzate, ritagliate e pulite sul PC (OCR Tesseract in
  italiano); si tiene la lettura più sicura e se ne salva la qualità. Se la foto si legge male e sul PC c'è un
  modello AI con la visione (es. `ollama pull qwen3-vl:8b`), la legge lui: le immagini non vanno mai al cloud.
  Con lo stesso modello, ogni pagina scansionata di un PDF viene riletta dall'AI sul PC (al massimo 50 per
  documento, anche senza Tesseract); senza modello locale resta l'OCR.
- **Catalogo:** il tipo si riconosce sul PC, senza AI: cedolini, CU, estratto INPS (Previdenza); scheda SAP, DID,
  patto di servizio (Centro per l'Impiego); contratti e UNILAV; attestati (sicurezza, HACCP, carrelli), diplomi,
  CV. La scadenza si legge vicino a «Scadenza» o «Valido fino al». I verbali di invalidità e L. 68/99 vanno in
  «Salute»: dati sensibili, restano sul PC e non vanno all'AI cloud.
- **Fronte e retro** di un documento d'identità caricati a breve distanza (15 minuti) si uniscono da soli: il retro
  è quello con la zona MRZ. Si possono separare a mano.
- **Dati trovati:** a fine analisi di un caricamento si apre una finestra con un riquadro per documento: tipo,
  categoria, nome nell'archivio, scadenza, qualità della lettura e i dati entrati nella scheda («aggiunto» con
  «Annulla», «da confermare» con «Accetta»/«Rifiuta», «già presente»). I file già in archivio lo dicono. Si
  riapre con «Ultimo caricamento» nell'Archivio.
- **Più foto dello stesso documento:** con l'interruttore «uniscile in un solo PDF» le foto scelte insieme
  diventano un unico documento, una pagina per foto.
- Nel Profilo, «Archivio documenti»: ogni file ha «Visualizza» (occhio), «Scarica» ed «Elimina» (cestino).
- **Visualizza** apre un pannello con l'anteprima (PDF, immagini, testo di DOCX/TXT) e i «Dati estratti nel
  profilo» venuti da quel file. Il file decifrato resta nel browser e non va mai all'AI.
- **Elimina** mostra i dati del profilo venuti da quel file e chiede ogni volta: «Tieni i dati nel profilo» oppure
  «Togli anche questi dati». Un CV allegato a una candidatura spontanea ancora da inviare non si può eliminare.
- I dati nuovi letti da un documento entrano da soli nel profilo e compaiono in «Ultimi dati aggiunti dai
  documenti», ognuno con «Annulla». Restano «da confermare» i dati in conflitto con quelli già presenti, il nome
  e la data di nascita; un dato identico a uno già presente non si ripete. Si spegne in Impostazioni › Generale ›
  «Dati dei documenti nel profilo da soli».
- La scheda del Profilo mostra tutte le sezioni (dati personali, esperienze, istruzione, competenze, lingue,
  patenti, attestati, certificazioni, disponibilità); ogni voce dice da dove viene («da: CV.pdf», che apre
  l'anteprima, oppure «inserito da te»).
- Durante il caricamento si vede l'invio di ogni file in percentuale; poi, accanto al documento, la fase
  dell'analisi (lettura del testo → analisi AI → fatto) con la barra.

## CV per i filtri online (ATS)
- **Stili:** «ATS essenziale» (consigliato: una colonna, solo testo, titoli standard, competenze con virgole),
  «Moderno» (competenze in testo, non in riquadri) ed «Europass» (due colonne: meno adatto ai filtri, avvisa).
- **Controllo finale:** ogni CV generato viene riletto come fa un filtro. Il punteggio scende se manca il testo
  (10), se il testo è su due colonne (55), se nome, email o telefono non si leggono (50) o se le esperienze non hanno
  date (60). Avvisi: trattini lunghi nelle date, caratteri rotti, corpo piccolo, troppe pagine, nome del file.
- **Studio «Crea CV»** (menu «Io» → «Crea CV»): a sinistra titolo, profilo, competenze in evidenza (max 12),
  ordine delle sezioni da trascinare con l'interruttore per nasconderle, punti delle esperienze e foto (facoltativa,
  mai nel modello ATS); al centro l'anteprima che segue la bozza; a destra il punteggio ATS. «Salva modifiche»
  scrive nella scheda come «inserito da te»; «Genera PDF e DOCX» salva e mostra il controllo finale del PDF.
- **Rafforza il CV:** nello studio, al clic, l'AI fa al massimo 6 domande sulle esperienze vaghe. Con le
  risposte scrive punti nuovi che usano solo quei fatti: numeri o attestati non scritti da te vengono scartati.
  I punti si accettano o si rifiutano.
- **Costo prima del clic:** ogni pulsante che usa l'AI mostra la stima («gratis, sul PC», «circa 2 centesimi»,
  «incluso nell'abbonamento»): media delle ultime chiamate di quel ruolo o prezzo del catalogo.
- **«Lo so fare»:** su una parola mancante del pannello ATS la aggiunge alle competenze («inserita da te»). Il coach
  dei colloqui propone come dimostrarla.
- **Punteggio per annuncio** (`POST /profiles/{id}/cv/ats`, nello studio «Crea CV»): parole chiave 40%,
  competenze 20%, titolo 15%, sezioni 15%, date 10%, con le parole mancanti e i consigli.

## CV sempre aggiornato
- «Visualizza CV», accanto a «Genera CV» nel Profilo, apre l'anteprima dell'ultimo CV generale.
- Quando entrano dati nuovi nel profilo, il CV risulta «non aggiornato» e si rigenera da solo dopo pochi secondi,
  nello stesso stile dell'ultimo, senza AI (non costa nulla). La versione inglese usa l'AI e si rigenera a mano.
- Si tengono le ultime 5 versioni per stile; le più vecchie si cancellano, tranne quelle allegate a una
  candidatura spontanea ancora da inviare.

## Lettera di presentazione (Profilo)
- In fondo al Profilo c'è la lettera generale: si scrive da sola quando un documento porta dati utili e si
  aggiorna quando il profilo cambia. Contiene solo fatti del profilo (verifica di fedeltà).
- Si può modificare, copiare e scaricare in PDF. Una lettera modificata a mano non si cambia più da sola:
  compare «Ci sono dati nuovi» con «Rigenera».
- «Adatta a un annuncio»: scegli un annuncio salvato e la lettera viene riscritta per quell'annuncio, salvata
  a parte (la lettera generale resta).
- L'AI che lavora da sola ha un tetto mensile (Impostazioni › AI › Spesa, predefinito 2 €). Superato il tetto,
  la lettera aspetta il tuo clic, con il costo stimato.

## Dettagli tecnici (modalità esperta)
Impostazioni › Generale › Aspetto › «Mostra dettagli tecnici» (spenta di default). Spenta, l'app mostra solo le
cose utili e i costi in euro; accesa, compaiono anche i token, la scheda «Sviluppo» della pagina Errori, i
riquadri Errori e «Stato del sistema» della Dashboard.

## Categorie protette (L. 68/99)

Per candidarsi agli annunci riservati serve l'iscrizione al **collocamento mirato** presso il Centro per
l'impiego, dopo la DID (dichiarazione di immediata disponibilità) sul portale della tua regione o su
MyANPAL. In **Preferenze** puoi indicare l'articolo (art. 1 o art. 18): il dato è cifrato nella
cassaforte, non va mai all'AI né nel CV, e serve solo a dare un bonus agli annunci compatibili
(impostabile in **Impostazioni → Ricerca e candidature**) e a segnalare quelli riservati all'altro articolo.

## Altri utenti (famiglia)

Come amministratore: menu **Utenti** → aggiungi utente. Ogni utente vede solo i propri profili.

## Sviluppo

```bash
cd backend && uv sync && uv run alembic upgrade head && uv run python searchjob/initial_data.py
uv run fastapi dev searchjob/main.py          # API su :8000
cd frontend && bun install && bun run dev     # interfaccia su :5173
scripts/check.sh                              # test backend, lint, build e E2E (scripts/e2e.sh)
```

- Gli E2E (`scripts/e2e.sh`) compilano l'interfaccia (`vite build`, in `backend/searchjob/frontend` come
  l'avvio) e avviano un backend proprio sulla porta 8010 che la serve, come l'app vera, con database e `data/`
  in una cartella temporanea: i dati dell'app vera non vengono toccati (la build sì, rifatta dallo stesso codice,
  come fa già `check.sh`). Mentre si scrive un test, `scripts/e2e.sh --dev
  tests/<file>.spec.ts` salta la build e usa il server di sviluppo di Vite su :5180 (su Windows ogni tanto
  rifiuta un modulo e la pagina resta vuota, errore 420: in CI gira la build). La cassaforte di prova usa `E2E_VAULT_PASSWORD`
  (predefinita `password-e2e-123`).
- La verifica completa gira su GitHub Actions a ogni PR verso `main` (`.github/workflows/check.yml`: `check.sh`
  senza E2E e 3 giri di E2E, su Linux e su Windows). In locale si lancia solo il file di test che si sta scrivendo
  e il lint dei file toccati (AGENTS.md, «Ogni task»). Un E2E fallito lascia la schermata negli artefatti del
  job; per capire un rosso raro si lancia un giro con `scripts/e2e.sh --trace retain-on-failure` e si apre la
  traccia con `bunx playwright show-trace <trace.zip>` (sempre accesa appesantisce gli E2E su Windows).
- Dopo una modifica ai modelli: `uv run alembic revision --autogenerate -m <nome>`.

Prova della CI per soli documenti (PR da chiudere).
