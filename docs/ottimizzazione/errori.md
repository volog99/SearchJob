# Registro degli errori e regole per non ripeterli

Da leggere all'inizio di ogni task. Ogni errore commesso va aggiunto qui con la regola applicata.

| # | Errore | Fase/Task | Regola applicata |
|---|---|---|---|
| 1 | Codice scritto prima del test (TDD saltato) | F1 T22, F2 T3, T11 | Prima il test, poi il codice. Se capita, almeno una mutazione: si disattiva il codice e il test deve fallire |
| 2 | Test che usa un'API sbagliata (`is_unlocked()` è una proprietà) | F2 T1 | Prima di scrivere il test, `grep` della firma reale |
| 3 | `check.sh` fallito perché il backend non era avviato | F2 A | `check.sh` avvia e ferma da solo il backend |
| 4 | Migrazione con FK senza nome; colonna NOT NULL senza default | F1 0013, F2 0014 | Ricetta nella skill: FK con nome, `server_default`, up→down→up, `alembic check` |
| 5 | `from x import limiter`: il monkeypatch non lo sostituiva, quindi attese reali nei test | F2 T12 | Nel codice si scrive `modulo.variabile` per tutto ciò che i test sostituiscono |
| 6 | Test dipendenti dallo stato lasciato da altri test (provider, modello fisso, cache ESCO) | F2 T8, T14 | Il fixture che crea uno stato globale lo pulisce (`yield` + teardown); l'atteso si calcola dallo stato reale |
| 7 | Sessione SQLAlchemy condivisa tra thread in un test (instabile 1 volta su 3) | F2 T12 | Mai usare `db` o oggetti legati a una sessione dentro i thread; si passa l'id e si apre una sessione nuova |
| 8 | Test di sicurezza verde per il motivo sbagliato (client finto che rispondeva 404) | F2 C | Ogni test di sicurezza o di guardia va verificato con una mutazione |
| 9 | Date senza fuso orario verso SQLModel (`StatementError`), viste solo nella prova reale | F2 T16 | Date sempre con fuso; fixture con dati «sporchi»; prova reale via API a fine milestone |
| 10 | Errori accumulati su un oggetto scaduto dopo un commit e quindi persi | F2 T9 | Nei processi lunghi i contatori restano locali e si assegnano alla fine |
| 11 | Commit lasciati senza push a fine turno | F2 D | Push subito dopo ogni gruppo di commit, sempre prima di chiudere il turno |
| 12 | Merge di una PR con lo SHA corto (rifiutato) | F2 A | `expectedHeadSha` sempre preso da `git rev-parse HEAD` (40 caratteri) |
| 13 | Lint `ARG001` ripetuto su parametri e fixture non usati | F2 T7, T9, T11 | Parametri di interfaccia con prefisso `_`; fixture usate per l'effetto con `@pytest.mark.usefixtures` |
| 14 | Patch su testo già riformattato da ruff (import spostati, sostituzione mancata) | F2 T14 | Dopo `quick.sh` si rilegge la riga prima di sostituirla; ogni sostituzione verifica `assert old in s` |
| 15 | Problemi di sicurezza trovati solo a fine milestone (casella email di altri utenti, indirizzi privati) | F2 A, C | Checklist nella skill: proprietario su ogni accesso; nessuna lettura di indirizzi privati; testo esterno ripulito prima dell'AI |
| 16 | Pianificazione automatica che faceva ricerche web reali su profili vuoti ed E2E | F2 C | Le funzioni automatiche partono solo con dati sufficienti; `SCHEDULE_SEARCH=false` negli E2E; fixture `_no_real_web` |
| 17 | Stato «running» o «in_corso» mai ripristinato dopo un riavvio: la ricerca giornaliera si bloccava per sempre | F2 revisione | Ogni stato «in corso» ha una via d'uscita: recupero all'avvio (`recover_interrupted`) o scadenza a tempo |
| 18 | Identità di un annuncio costruita da campi non univoci (`name` invece di `value`, URL della pagina elenco, `id` mancante → «…:None»), quindi annunci diversi fusi | F2 revisione | L'identità usa solo campi che identificano davvero l'annuncio; test con 2 annunci simili della stessa azienda e con id mancanti |
| 19 | Algoritmo quadratico che ricalcola valori costosi a ogni confronto (SimHash) | F2 revisione | Si calcola una volta sola e si riusa il valore salvato; un test conta le chiamate |
| 20 | Connessione di rete senza timeout (IMAP): un server bloccato ferma il worker | F2 revisione | Ogni client di rete ha un timeout esplicito |
| 21 | Unità di misura mescolate (RAL, netto mensile, €/ora) negli stipendi appresi e nei confronti | F2 revisione | Prima di salvare o confrontare si porta tutto all'unità di riferimento (netto mensile); le unità non confrontabili si saltano |
| 22 | Regola di dominio applicata solo in parte del codice (robots.txt e portali vietati nella scoperta ma non nel controllo link e in InRecruiting) | F2 revisione | Le regole valgono per tutti tramite un modulo condiviso (`jobs/webpolicy.py`, `fetch_page`, `jsonld.limiter`); `grep` delle chiamate di rete in ogni revisione |
| 23 | «Locale» deciso solo dall'host: un proxy cloud su localhost saltava la pseudonimizzazione | F2 revisione | Per le regole di privacy si sceglie l'interpretazione più prudente (provider locale **e** host locale) |
| 24 | Asserzioni di privacy sempre vere: `json.dumps(...)` trasforma `\u200b` e gli accenti in sequenze ASCII, quindi «non contiene» passava sempre | F3 T2 (dalla F1) | Nei test di privacy e pulizia si usa `json.dumps(..., ensure_ascii=False)`; ogni nuova asserzione «non contiene» va vista fallire |
| 25 | Indice unico aggiunto con una migrazione su dati che potevano già avere doppioni | F3 T2 | Prima di creare un vincolo nuovo la migrazione pulisce i doppioni; si prova su un DB che li contiene |
| 26 | Mutazione «annullata» con `git checkout` su un file nuovo non tracciato: la mutazione era rimasta nel codice | F3 T4 | Le mutazioni si fanno solo con `scripts/mutate.sh` (backup, ripristino garantito, controllo che il file sia identico) |
| 27 | CV e lettera in PDF (dati personali in chiaro) lasciati nella cartella temporanea dopo la compilazione del form | F3 T7 | Ogni file temporaneo con dati personali si cancella in un `finally`, con un test che verifica che non esista più |
| 28 | Ricorrenza della n. 6: test che eseguono tutti i task in coda o iterano su tutti i profili del DB dei test (lenti e con aspettative sbagliate) | F3 T9, T12 | Prima di `run_pending()` si svuota la coda; nelle funzioni «per tutti i profili» si controlla solo il profilo del test |
| 29 | Script di commit con un elenco fisso di cartelle: le modifiche ai file nella radice (CLAUDE.md, README) restavano fuori dal commit | F3 T14 | Gli script di commit includono tutto (`git add -A .`, il .gitignore protegge i segreti); dopo il commit `git status --short` deve essere vuoto |
| 30 | Commit fatto con un test rosso: `pytest … \| tail -1; commit.sh` (il `tail` nasconde l'esito e il `;` non si ferma) | F3 revisione | Test e commit si concatenano solo con `&&` e senza pipe sull'esito; il commit parte solo dopo aver letto «passed» |
| 31 | Data di test costruita con `.replace(month=…)` finita nel passato | F3 revisione | Nei test le date future si scrivono esplicite (`anno + 1`), mai ricavate da `now()` con `replace` |
| 32 | `FakeProvider` creato dentro la lambda di `provider_factory`: una istanza nuova a ogni chiamata, la sequenza di risposte non avanza | F3 revisione | Il provider finto si crea una volta fuori dalla lambda (`fake = FakeProvider([...])`, poi `lambda conn: fake`) |
| 33 | Guardia contro il doppio invio solo sul percorso automatico: «Riprova» e «Conferma» la aggiravano | F3 revisione (critico) | Le guardie di azioni irreversibili stanno nel punto d'ingresso unico (`quick_apply`) e si testano da ogni percorso (automatico, Riprova, conferma) |
| 34 | Classificatori a parole chiave larghe («purtroppo», «colloquio») che cambiano lo stato: le conferme automatiche diventavano rifiuti o colloqui | F3 revisione | Segnali in conflitto → decide l'AI o lo stato non cambia; fixture «quasi uguali» (conferma che cita il colloquio) per ogni regola |
| 35 | Data e ora scritte da una persona trattate come UTC | F3 revisione | Testo umano = ora italiana (`Europe/Rome`); si converte in UTC solo per salvare, e si mostra di nuovo in ora italiana |
| 36 | Stato letto dopo il «claim» atomico: `_claim` aggiorna l'oggetto, quindi lo stato precedente («pronta») era già perso | F3 minori | Ciò che serve dello stato precedente si salva in una variabile **prima** di ogni update atomico |
| 37 | Ricorrenza della n. 28: test che contava le chiamate AI di tutte le candidature nel DB dei test (306 invece di 3) | F3 minori | Nei test con DB condiviso si contano eventi o righe della sola entità del test, mai chiamate globali |
| 38 | E2E instabili: (a) un modulo mostrato prima dei dati veniva sovrascritto al loro arrivo; (b) `e2e.sh` non aspettava lo spegnimento del backend, l'esecuzione dopo trovava un server morente | F3 minori | I moduli si mostrano solo a dati caricati e si inizializzano una volta; gli script che fermano un server aspettano che la porta non risponda più. «Instabile» non è una causa: si ripete 3–4 volte e si cerca il motivo |
| 39 | Schede delle impostazioni scelte per posizione (`slice(0, 6)`): una scheda nuova avrebbe nascosto «Password» all'amministratore | F4 T10 | Le liste di voci si filtrano per nome (`value`), mai per indice |
| 40 | Elemento fisso (icona chat in basso a destra) coperto dai devtools di sviluppo: E2E bloccati | F4 T4 | I devtools non si mostrano quando `navigator.webdriver` è vero; ogni elemento fisso nuovo → E2E completi subito |
| 41 | Messaggio d'errore AI che elencava ogni tentativo (decine di righe con molti collegamenti) | F4 prova reale | I messaggi d'errore per l'utente hanno un limite (primi 3 motivi distinti + «e altri N»); l'elenco completo resta nei dati |
| 42 | Ricorrenza della n. 28 (DB dei test condiviso): plugin con lo stesso nome tra un test e l'altro | F4 T8 | Le fixture svuotano le tabelle con vincoli di unicità che usano |
