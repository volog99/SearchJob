# Collaudo di Carlo — inventario

Generato da `scripts/collaudo_inventario.py` con `voci.json`: non modificare a mano. Totale: 892 righe.

## G01 Avvio e accesso (65 righe)

| id | pagina | elemento | passi | atteso | esterno |
|---|---|---|---|---|---|
| AVV-01 | cartella del programma | Avvia SearchJob.bat | Doppio clic su «Avvia SearchJob.bat» | Il browser apre il Pannello; avvio senza errori | no |
| AVV-02 | cartella del programma | Backup di data/ e log a ogni avvio | Dopo l'avvio cerca la copia dei dati e avvio.log | Copia dei dati e log di avvio presenti | no |
| AVV-03 | cartella del programma | Avvio rapido (passi saltati se nulla cambia) | Riavvia senza modifiche al codice e confronta i tempi | Avvio più veloce; passi saltati nel log | no |
| AVV-04 | cartella del programma | Primo avvio: cassaforte aperta con la chiave protetta | Avvia con dati nuovi e osserva la schermata iniziale | Nessuna password richiesta all'avvio; procedura guidata pronta | no |
| AVV-05 | cartella del programma | Ferma SearchJob.bat | Doppio clic su «Ferma SearchJob.bat» | Il server si ferma; la pagina non risponde più | no |
| AVV-06 | /login | Email (login) | Compila «Email» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| AVV-07 | /login | Password (login) | Compila «Password» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| AVV-08 | /login | Accedi | Premi «Accedi» | Entra con email e password | no |
| AVV-09 | /login | Password dimenticata? | Premi «Password dimenticata?» | Apre il recupero password | no |
| AVV-10 | /login | Registrati (link a /signup) | Premi «Registrati» | Apre la registrazione | no |
| AVV-11 | all'avvio | Accesso automatico (utente unico) | Avvia con un solo utente e nessuna password | Entri nel Pannello senza schermata di accesso | no |
| AVV-12 | /signup | Nome e cognome (registrazione) | Compila «Nome e cognome» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| AVV-13 | /signup | Email (registrazione) | Compila «Email» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| AVV-14 | /signup | Password (registrazione) | Compila «Password» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| AVV-15 | /signup | Conferma password (registrazione) | Compila «Conferma password» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| AVV-16 | /signup | Registrati (invio modulo) | Premi «Registrati» | Crea l'account | no |
| AVV-17 | /signup | Accedi (link da registrazione) | Premi «Accedi» | Torna al login | no |
| AVV-18 | /recover-password | Email (recupero password) | Compila «Email» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| AVV-19 | /recover-password | Invia (recupero password) | Solo multiutente: richiedi il link con SMTP di prova | Email di recupero ricevuta con il link di reimpostazione | INVIO |
| AVV-20 | /recover-password · /reset-password | Torna al login (recupero) | Premi «Torna al login» | Torna al login | no |
| AVV-21 | /reset-password | Nuova password | Compila «Nuova password» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| AVV-22 | /reset-password | Conferma password (reset) | Compila «Conferma password» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| AVV-23 | /reset-password | Reimposta password | Premi «Reimposta password» | Salva la nuova password | no |
| AVV-24 | schermata di blocco | Cassaforte chiusa: Master password + Apri | Inserisci la master password giusta e poi una sbagliata | Giusta apre la cassaforte, sbagliata è rifiutata | no |
| AVV-25 | schermata di blocco | Cassaforte non ancora creata (avviso) | Apri la app senza cassaforte creata | Avviso che rimanda alla procedura guidata | no |
| AVV-26 | API | Verifica del token di accesso | Chiama l'endpoint con un token valido | Risposta con l'utente del token | no |
| AVV-27 | API (multiutente, admin) | Anteprima HTML email di recupero password | Da admin chiama l'endpoint con un'email finta | HTML dell'email mostrato senza inviarla | no |
| AVV-28 | API (admin) | Email di prova del sistema (SMTP da ambiente) | Da admin chiama l'endpoint verso casella di prova | Email di prova ricevuta | INVIO |
| AVV-29 | API (solo sviluppo) | Crea utente privato (solo sviluppo) | Con FASTAPI_ENV=development crea un utente di prova | Utente creato; in produzione la rotta non esiste | no |
| NAV-01 | tutte le pagine | Salta al contenuto | Premi «Salta al contenuto» | Primo Tab: sposta il fuoco sul contenuto | no |
| NAV-02 | tutte le pagine | Pannello (menu) | Premi «Pannello» | Apre / | no |
| NAV-03 | tutte le pagine | Annunci (menu) | Premi «Annunci» | Apre /annunci | no |
| NAV-04 | tutte le pagine | Candidature (menu) | Premi «Candidature» | Apre /candidature (anche /risultati, /offerte) | no |
| NAV-05 | tutte le pagine | Aziende (menu) | Premi «Aziende» | Apre /aziende | no |
| NAV-06 | tutte le pagine | Profilo (menu) | Premi «Profilo» | Apre /profilo | no |
| NAV-07 | tutte le pagine | CV (menu) | Premi «CV» nel gruppo «Io» del menu | Apre la pagina del CV (/cv) | no |
| NAV-08 | tutte le pagine | Preferenze (menu) | Premi «Preferenze» | Apre /preferenze | no |
| NAV-09 | tutte le pagine | Contatti (menu) | Premi «Contatti» | Apre /contatti | no |
| NAV-10 | tutte le pagine | Obblighi (menu) | Premi «Obblighi» | Apre /obblighi | no |
| NAV-11 | tutte le pagine | Collegamenti (menu) | Premi «Collegamenti» | Apre /collegamenti (anche /connettori) | no |
| NAV-12 | tutte le pagine | Impostazioni (menu) | Premi «Impostazioni» nel gruppo «Sistema» del menu (o nel menu utente) | Apre /settings | no |
| NAV-13 | tutte le pagine | Monitor (menu, solo amministratore) | Da amministratore premi «Monitor» nel gruppo «Sistema» del menu | Apre /monitor in finestra a parte | no |
| NAV-14 | tutte le pagine | Admin (menu, solo amministratore) | Da amministratore premi «Admin» nel menu | Apre Admin con le linguette Utenti ed errori degli agenti AI | no |
| NAV-15 | tutte le pagine | Menu bloccato dalla cassaforte (avviso) | Apri la pagina e osserva «Menu bloccato dalla cassaforte» | Link spenti con motivo durante la guida | no |
| NAV-16 | tutte le pagine | Riduci/apri barra laterale | Premi «Riduci/apri barra laterale» | Comprime la sidebar a icone | no |
| NAV-17 | tutte le pagine | Menu utente (piede sidebar) | Apri «Menu utente» | Apre il menu dell'account | no |
| NAV-18 | tutte le pagine | Esci | Premi «Esci» | Chiude la sessione | no |
| NAV-19 | tutte le pagine | Selettore profilo | Scegli un'altra voce in «Selettore profilo» | Scelta applicata; cambia profilo attivo | no |
| NAV-20 | tutte le pagine | Gestisci profili… | Premi «Gestisci profili…» | Apre la finestra di gestione profili | no |
| NAV-21 | tutte le pagine | Cerca o esegui (Ctrl K) | Premi «Cerca o esegui» in cima al menu | Si apre la palette dei comandi | no |
| NAV-22 | palette (Ctrl K) | Ctrl+K / Cmd+K | Premi «Ctrl+K / Cmd+K» | Apre la palette dei comandi | no |
| NAV-23 | tutte le pagine | g poi lettera (h a z c t v p f o i) | Premi g e poi una lettera: h, a, z, c, t, v, p, f, o, i | Vai a Pannello, Annunci, Aziende, Candidature, Contatti, CV, Profilo, Preferenze, Obblighi, Impostazioni | no |
| NAV-24 | tutte le pagine | / | Premi «/» | Fuoco sul campo Cerca della pagina | no |
| NAV-25 | tutte le pagine | ? | Premi «?» | Apre l'elenco delle scorciatoie | no |
| NAV-26 | tutte le pagine | Scorciatoie da tastiera (finestra) | Apri la pagina e osserva «Scorciatoie da tastiera» | Elenco delle scorciatoie | no |
| NAV-27 | palette (Ctrl K) | Palette: comandi pagine (10 pagine) | Apri la palette con Ctrl K e scegli una voce del gruppo «Pagine» | Naviga alle pagine, nello stesso ordine del menu | no |
| NAV-28 | palette (Ctrl K) | Palette: Scorciatoie da tastiera | Premi «Palette: Scorciatoie da tastiera» | Apre l'elenco scorciatoie | no |
| NAV-29 | tutte le pagine | Banner offline: Riprova ora | Premi «Banner offline: Riprova ora» | Ritenta la connessione | no |
| NAV-30 | tutte le pagine | Banner interfaccia non aggiornata | Apri la pagina e osserva «Banner interfaccia non aggiornata» | Avvisa di riavviare dopo il ripristino | no |
| NAV-31 | tutte le pagine | Pagina non trovata: Torna al Pannello | Apri un indirizzo che non esiste e premi il pulsante per tornare | Torna alla home | no |
| NAV-32 | tutte le pagine | Tabelle: Righe per pagina | Scegli un'altra voce in «Tabelle: Righe per pagina» | Scelta applicata; cambia quante righe mostrare | no |
| NAV-33 | tutte le pagine | Tabelle: Prima/Precedente/Successiva/Ultima pagina | Premi «Tabelle: Prima/Precedente/Successiva/Ultima pagina» | Scorrono le pagine | no |
| NAV-34 | tutte le pagine | Finestra di conferma (Annulla / Conferma) | Apri la pagina e osserva «Finestra di conferma» | Chiede conferma alle azioni delicate | no |
| NAV-54 | tutte le pagine | Statistiche (menu) | Premi «Statistiche» nel menu | Apre le linguette «Risultati» e «Andamento» | no |
| NAV-57 | tutte le pagine | Percorso «dove sei» in testata | Apri un annuncio e una candidatura e guarda la testata | La testata mostra il percorso della pagina e i collegamenti tornano indietro | no |

## G02 Onboarding e profilo (58 righe)

| id | pagina | elemento | passi | atteso | esterno |
|---|---|---|---|---|---|
| AVV-30 | / (procedura guidata) | Master password (almeno 8 caratteri) | Scrivi meno di 8 caratteri, poi 8 o più | Meno di 8 rifiutato; 8 o più accettato | no |
| AVV-31 | / (procedura guidata) | Ripeti la master password | Compila «Ripeti la master password» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| AVV-32 | / (procedura guidata) | Continua (passo cassaforte) | Con due password uguali premi Continua | Cassaforte creata e passo successivo | no |
| AVV-33 | / (procedura guidata) | Continua (passo «Come usare l'AI») | Nel passo «Come usare l'AI» scegli un modo e premi «Continua» | Passa avanti dopo aver collegato una chiave AI | no |
| AVV-34 | / (procedura guidata) | Continua senza AI | Nel passo «Come usare l'AI» premi «Continua senza AI» | Si va avanti: annunci ordinati per data e distanza, senza punteggi AI | no |
| AVV-35 | / (procedura guidata) | Chiave AI nel passo guidato (modulo chiavi) | Nel passo «Come usare l'AI» incolla una chiave finta e verificala | La chiave si verifica e si salva; una sbagliata è segnalata | rete |
| AVV-36 | / (procedura guidata) | Lo faccio dopo (passo «I tuoi dati») | Nel passo «I tuoi dati» premi «Lo faccio dopo» | Si va al passo successivo senza compilare | no |
| AVV-37 | / (procedura guidata) | Nome e cognome (passo «I tuoi dati») | Nel passo «I tuoi dati» controlla o scrivi «Nome e cognome», email e telefono (anche vuoti) | I dati letti dal CV sono proposti; i vuoti non bloccano | no |
| AVV-38 | / (procedura guidata) | Giusto, continua (passo «I tuoi dati») | Premi «Giusto, continua» | Crea il profilo con i dati e passa avanti | no |
| AVV-39 | / (procedura guidata) | Mansioni (separate da virgola) | Nel passo «Cosa cerchi e dove» scrivi le «Mansioni (separate da virgola)», anche vuote | Resta salvato; salva i ruoli desiderati | no |
| AVV-40 | / (procedura guidata) | Zona (comune) | Cambia «Zona» (anche vuoto); ricarica la pagina | Resta salvato; salva la zona | no |
| AVV-41 | / (procedura guidata) | Continua (passo desideri) | Premi «Continua» | Salva le preferenze iniziali | no |
| AVV-42 | / (procedura guidata) | Salta (passo «Cosa cerchi e dove») | Nel passo «Cosa cerchi e dove» premi «Salta» | Il primo avvio finisce senza preferenze | no |
| AVV-43 | / (procedura guidata) | Il tuo CV: caricamento e lettura sul PC | Nel passo «Il tuo CV» trascina un CV finto | Nome, email, telefono e patente letti sul PC, senza AI | no |
| AVV-44 | / (procedura guidata) | Fine (passo «Cosa cerchi e dove») | Premi «Fine» | Preferenze salvate, si apre l'app | no |
| AVV-45 | / (procedura guidata) | Salta (passo finale) | Premi «Salta» | Chiude senza caricare | no |
| AVV-50 | / (procedura guidata) | Non ho un CV: lo costruiamo insieme | Nel passo «Il tuo CV» premi «Non ho un CV: lo costruiamo insieme» | Si va avanti con un profilo da compilare a mano | no |
| AVV-51 | / (procedura guidata) | Indietro e avanzamento del primo avvio | Avanza di due passi e premi «Indietro» | Si torna al passo prima senza perdere i dati letti | no |
| PROF-01 | finestra Gestisci profili | Gestisci profili (finestra) | Apri la pagina e osserva «Gestisci profili» | Elenco profili con azioni | no |
| PROF-02 | finestra Gestisci profili | Nome del nuovo profilo + Crea profilo | Cambia «Nome del nuovo profilo + …» (anche vuoto); ricarica la pagina | Resta salvato; crea un profilo | no |
| PROF-03 | finestra Gestisci profili | Rinomina (profilo) | Premi «Rinomina» | Apre la modifica del nome | no |
| PROF-04 | finestra Gestisci profili | Salva nuovo nome / Annulla | Premi «Salva nuovo nome / Annulla» | Salva il nome del profilo | no |
| PROF-05 | /profilo | Duplicazione di un profilo | Cerca nella gestione profili «Duplica» | Un profilo si copia con tutti i suoi dati | no |
| PROF-06 | /profilo | Crea il tuo profilo (Nome e cognome + Crea profilo) | Cambia «Crea il tuo profilo» (anche vuoto); ricarica la pagina | Resta salvato; crea il primo profilo (stato vuoto) | no |
| PROF-07 | /profilo | Ultimi dati aggiunti dai documenti: Annulla | Premi «Ultimi dati aggiunti dai documenti: …» | Toglie un dato aggiunto | no |
| PROF-08 | /profilo | Proposte dai documenti: Accetta | Premi «Proposte dai documenti: Accetta» | Accetta un dato proposto | no |
| PROF-09 | /profilo | Proposte dai documenti: Rifiuta | Premi «Proposte dai documenti: Rifiuta» | Rifiuta un dato proposto | no |
| PROF-10 | /profilo | Conflitti tra documenti «Da controllare» | Carica due documenti finti con date diverse | Il dato in conflitto compare «Da controllare» | no |
| PROF-11 | /profilo | Completezza del profilo (avviso con link) | Apri la pagina e osserva «Completezza del profilo» | Segnala i dati mancanti e porta alla pagina | no |
| PROF-12 | /profilo | Scheda personale: Dati personali (modifica) | Premi «Scheda personale: Dati personali» | Apre il modulo Dati personali | no |
| PROF-13 | /profilo | Scheda: Aggiungi voce (Esperienze, Studi, Competenze, Lingue, Patenti, Attestati, Certificati) | Premi «Scheda: Aggiungi voce» | Apre il modulo di una nuova voce | no |
| PROF-14 | /profilo | Scheda: Modifica voce | Premi «Scheda: Modifica voce» | Apre la modifica di una voce | no |
| PROF-15 | /profilo | Scheda: provenienza dei dati | Apri una voce arrivata da un documento | Indica da quale documento proviene | no |
| PROF-16 | /profilo | Scheda: Disponibilità (modifica) | Premi «Scheda: Disponibilità» | Apre il modulo Disponibilità | no |
| PROF-17 | /profilo | Modulo voce: Salva / Annulla | Premi «Modulo voce: Salva / Annulla» | Salva o chiude la voce | no |
| PROF-18 | /profilo | Modulo voce: Elimina questa voce | Elimina una voce finta della scheda | Voce tolta; nessun annulla disponibile | CANC |
| PROF-19 | /profilo | Modulo voce: Aggiungi/Togli punto (esperienza) | Premi «Modulo voce: Aggiungi/Togli punto» | Gestisce l'elenco «Cosa facevi» | no |
| PROF-20 | /profilo | Modulo dati personali: Salva / Annulla | Premi «Modulo dati personali: Salva / …» | Salva nome, email, telefono, comune, titolo, nascita, presentazione | no |
| PROF-21 | /profilo | Contatti per le candidature: Email, Telefono, Salva contatti | Cambia «Contatti per le candidature: Email, …» (anche vuoto); ricarica la pagina | Resta salvato; salva i recapiti usati per candidarsi | no |
| PROF-22 | /profilo | Avviso: email di candidatura diversa dall'account di posta | Metti un'email diversa dall'account IMAP | Avviso di email diversa dall'account | no |
| PROF-23 | /profilo | Verifiche sul profilo: Fatto | Premi «Verifiche sul profilo: Fatto» | Segna una segnalazione come fatta | no |
| PROF-24 | /profilo | Verifiche sul profilo: Ignora | Premi «Verifiche sul profilo: Ignora» | Ignora una segnalazione | no |
| PROF-25 | /profilo | Controlli del Revisore: date, buchi, scadenze | Inserisci date incoerenti e un buco di 4 mesi | Osservazioni su date e buchi in Verifiche | AI-cloud |
| PROF-26 | /profilo | Preferenze da aggiustare: Applica | Nel riquadro «Preferenze da aggiustare» premi «Applica» su un suggerimento | Le Preferenze cambiano come descritto | no |
| PROF-27 | /profilo | Preferenze da aggiustare: Ignora | Nel riquadro «Preferenze da aggiustare» premi «Ignora» | Il suggerimento sparisce | no |
| PROF-28 | /profilo | Competenze richieste: Trova un corso | In «Competenze richieste» premi «Trova un corso» su una competenza | Si apre la ricerca dei corsi per quella competenza | rete |
| PROF-29 | /profilo | Importa da LinkedIn o Europass | Premi «Importa da LinkedIn o Europass» | Apre l'importazione di un file | no |
| PROF-30 | /profilo | Importazione: scelta file + anteprima + spunte | Carica un file finto con «Importazione: scelta file + anteprima …» | Carica il file ed elenca i dati da portare | no |
| PROF-31 | /profilo | Importazione: Applica | Premi «Importazione: Applica» | Porta i dati scelti nel profilo | no |
| PROF-32 | /profilo | Esporta in formato Europass (XML) | Premi «Esporta in formato Europass» | Scarica il profilo in XML | no |
| PROF-33 | /profilo | Il tuo profilo: Modifica preferenze | Premi «Il tuo profilo: Modifica preferenze» | Porta a /preferenze | no |
| PROF-34 | API | Rilancia i controlli del Revisore | Chiama l'endpoint su profilo finto | Lavoro «profile.checks» in coda; osservazioni aggiornate | AI-cloud |
| PROF-67 | /profilo | Testata: Carica documento e Apri il CV | Premi «Carica documento», poi «Apri il CV» | Si apre la scelta del file; «Apri il CV» porta alla pagina CV | no |
| PROF-68 | /profilo | Banda delle proposte: Vedi la fonte / Conferma | Con proposte in attesa premi «Vedi la fonte» e poi «Conferma» | Si vede il documento di origine; la proposta confermata entra nella scheda | no |
| PROF-69 | /profilo | Suggerimenti: Ce l'ho: caricalo / Apri nella scheda / Non mi interessa | Nel riquadro «Suggerimenti» prova i tre pulsanti | Ogni suggerimento porta all'azione giusta; «Non mi interessa» lo nasconde e si annulla | no |
| PROF-70 | /profilo | Competenze richieste (calcolo sul PC con ESCO) | Guarda «Competenze richieste»; se richiesto premi «Scarica il modello», poi «Mostra tutte» | Elenco delle competenze chieste dagli annunci, calcolato sul PC | rete |
| PROF-71 | /profilo | Scarico dei dati ESCO | Dove compare l'avviso ESCO, avvia lo scarico | Avanzamento visibile; le competenze compaiono con il nome | rete |
| PROF-72 | /profilo | Importa le connessioni di LinkedIn (Connections.csv) | Da «Importa da LinkedIn o Europass» carica un Connections.csv finto, scegli «Quali aggiungere» e premi «Aggiungi alla rubrica» | I contatti entrano solo sul PC, segnati «Rete LinkedIn» | no |

## G03 Documenti e identità (41 righe)

| id | pagina | elemento | passi | atteso | esterno |
|---|---|---|---|---|---|
| DOC-01 | /profilo | Trascina qui i tuoi documenti | Trascina PDF, DOCX e foto finti | Percentuale d'invio, fasi d'analisi e riepilogo dati | AI-cloud |
| DOC-02 | /profilo | Scegli file (documenti) | Scegli un PDF finto dal selettore | Caricamento identico al trascinamento | AI-cloud |
| DOC-03 | /profilo | Deduplica dei documenti per hash | Carica due volte lo stesso file finto | Il secondo è riconosciuto come già presente | no |
| DOC-04 | /profilo | Classificazione dei tipi di documento | Carica documenti finti di tipi diversi | Ogni documento riceve il tipo giusto | AI-cloud |
| DOC-05 | /profilo | Nome automatico Categoria_Tipo_Cognome_scadenza | Guarda il nome file dopo il caricamento | Nome composto da categoria, tipo, cognome e scadenza | no |
| DOC-06 | /profilo | Avvisi «Manca retro», «Scade presto», «Scaduto» | Carica documento finto scaduto, in scadenza, solo fronte | Avviso corretto per ogni caso (soglia 60 giorni) | no |
| DOC-07 | /profilo | Foto storta o HEIC raddrizzata e letta | Carica una foto storta finta e una HEIC | Foto raddrizzata e testo letto | AI |
| DOC-08 | /profilo | PDF misto e ZIP: un riquadro per documento | Carica un PDF misto e uno ZIP finti | Un riquadro per documento con Accetta o Annulla | no |
| DOC-09 | /profilo | Documenti sanitari: categoria Salute, letti dall'AI come gli altri | Carica un referto finto con AI cloud collegata | Categoria Salute; all'AI cloud va il testo senza nome e recapiti (la diagnosi sì), senza conferma | AI-cloud |
| DOC-10 | /profilo | PDF scansionato lungo letto in locale | Carica una scansione finta di 10 pagine | Avanzamento «pagina n di 10» e testo letto | AI |
| DOC-11 | /profilo | Bandi scansionati e locandine (Tesseract) | Carica una locandina scansionata finta | Testo letto in locale e annuncio creato | AI |
| DOC-12 | /profilo | Unisci più foto in un solo PDF | Carica più foto insieme e spunta «Più foto dello stesso documento: uniscile in un solo PDF (una pagina per foto)» | Un solo PDF con le due foto unite | AI-cloud |
| DOC-13 | /profilo | Finestra consenso: È un documento d'identità? | Carica un documento nel dubbio (foto letta male) e premi «Leggi con l'AI» | Chiede se il file è un documento d'identità; un'identità riconosciuta sul PC si archivia senza AI e senza finestra | no |
| DOC-14 | /profilo | Solo il testo (consigliato) | Su attestato finto scegli solo il testo | All'AI cloud va solo testo pseudonimizzato | AI-cloud |
| DOC-15 | /profilo | Immagine, solo questa volta | Su attestato finto scegli «solo questa volta» | Immagine inviata una volta; scelta non ricordata | AI-cloud |
| DOC-16 | /profilo | Immagine, sempre per questo documento | Su attestato finto scegli «sempre» | Scelta ricordata solo per quel documento | AI-cloud |
| DOC-17 | /profilo | Invia solo il testo, questa volta (identità) | Con identità finta scegli solo il testo | Parte solo testo, mai righe MRZ; scelta non ricordata | AI-cloud |
| DOC-18 | /profilo | Invia anche l'immagine, questa volta (identità) | Con identità finta scegli l'immagine una volta | Immagine parte una volta; ogni volta serve conferma | AI-cloud |
| DOC-19 | /profilo | Annulla (consenso) | Premi «Annulla» | La finestra si chiude, nulla parte e il documento resta «Da confermare» | no |
| DOC-20 | /profilo | Documento d'identità: resta sul PC | Carica un'identità finta; se risulta «Da confermare», rifiuta il cloud | Resta sul PC: archiviata come identità senza AI, oppure «Da confermare» | AI-cloud |
| DOC-21 | /profilo | Dati trovati nei documenti (finestra riepilogo) | Apri la pagina e osserva «Dati trovati nei documenti» | Mostra cosa è entrato nel profilo | no |
| DOC-22 | /profilo | Riepilogo: Accetta | Nel riepilogo «Dati trovati nei documenti» premi «Accetta» su un dato e poi «Conferma e aggiungi» | Accetta un dato in attesa | no |
| DOC-23 | /profilo | Riepilogo: Rifiuta | Premi «Riepilogo: Rifiuta» | Scarta un dato in attesa | no |
| DOC-24 | /profilo | Riepilogo: Annulla | Premi «Riepilogo: Annulla» | Toglie un dato già aggiunto | no |
| DOC-25 | /profilo | Riepilogo: Ho capito | Premi «Riepilogo: Ho capito» | Chiude la finestra | no |
| DOC-26 | /profilo | Archivio documenti: Ultimo caricamento | Premi «Archivio documenti: Ultimo caricamento» | Riapre il riepilogo dell'ultimo caricamento | no |
| DOC-27 | /profilo | Cerca documento | Compila «Cerca documento» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| DOC-28 | /profilo | Inserisci i dati a mano (documento illeggibile) | Premi «Inserisci i dati a mano» | Apre la scelta dell'inserimento manuale | no |
| DOC-29 | /profilo | Scelta inserimento manuale (Esperienza, Studi, Attestato, Patente, Lingua, Certificato, Dati personali) | Apri la pagina e osserva «Scelta inserimento manuale» | Apre il modulo della sezione scelta | no |
| DOC-30 | /profilo | Visualizza documento | Premi «Visualizza documento» | Apre l'anteprima | no |
| DOC-31 | /profilo | Scarica documento | Premi «Scarica documento» | Scarica il file | no |
| DOC-32 | /profilo | Elimina documento | Premi «Elimina» su un documento finto | Sparisce subito; per 8 secondi si annulla dall'avviso | no |
| DOC-33 | /profilo | Anteprima documento (finestra) | Apri la pagina e osserva «Anteprima documento» | Mostra testo e dati estratti | no |
| DOC-34 | /profilo | Conferma eliminazione: Togli anche questi dati | Elimina un documento finto togliendo anche i dati | File e dati ricavati spariti; 409 se in uso | CANC |
| DOC-35 | /profilo | Conferma eliminazione: Tieni i dati nel profilo | Nella conferma scegli «Tieni i dati nel profilo» | Si elimina il file, i dati restano | CANC |
| DOC-36 | /profilo | Leggi con l'AI | Su documento finto illeggibile premi e scegli modello | Dati riletti dal modello; costo mostrato prima | AI-cloud |
| DOC-37 | /profilo | Non mandare più l'immagine | Premi «Non mandare più l'immagine» | Revoca l'invio dell'immagine al cloud | no |
| DOC-38 | /profilo | Importazione: Salva nei Documenti | Importa un file Europass finto e salvalo | File presente nell'archivio documenti | AI-cloud |
| DOC-39 | API | Accoppia fronte e retro di un documento | Chiama l'endpoint su due documenti finti | I due file sono accoppiati nello stesso gruppo | no |
| DOC-40 | API | PDF di un gruppo di documenti | Apri il PDF di un gruppo fronte e retro | PDF con fronte e retro uniti | no |
| DOC-41 | /profilo | Lettura animata del documento: Mostra la lettura | Apri l'anteprima di un documento e premi «Mostra la lettura»; cambia pagina | Pagina e dati letti affiancati, con i riquadri sul testo | no |

## G04 Preferenze e banca risposte (31 righe)

| id | pagina | elemento | passi | atteso | esterno |
|---|---|---|---|---|---|
| PROF-35 | /preferenze | Iscrizione alle categorie protette (L. 68/99) | In Preferenze apri «Altri filtri» e imposta «Iscrizione alle categorie protette» (cassaforte aperta); ricarica | Lo stato resta; attiva la categoria protetta | no |
| PROF-36 | /profilo | Banca delle risposte: campo risposta + Salva | Cambia «Banca delle risposte: campo risposta …» (anche vuoto); ricarica la pagina | Resta salvato; salva le risposte alle domande tipiche | no |
| PROF-37 | /candidature | Banca risposte: coda «Nuova domanda» | Durante una candidatura finta, incontra una domanda nuova | La domanda va in coda per la tua risposta | no |
| PROF-38 | /preferenze | Annulla modifiche | Premi «Annulla modifiche» | Ripristina i valori salvati | no |
| PROF-39 | /preferenze | Azzera tutto | Su profilo di prova premi e conferma | Preferenze vuote; nulla si rompe | CANC |
| PROF-40 | /preferenze | Ruoli che mi interessano | Cambia «Ruoli che mi interessano» (anche vuoto); ricarica la pagina | Resta salvato; sceglie i ruoli desiderati | no |
| PROF-41 | /preferenze | Ruoli che NON mi interessano | Cambia «Ruoli che NON mi interessano» (anche vuoto); ricarica la pagina | Resta salvato; esclude ruoli | no |
| PROF-42 | /preferenze | Contratto e orario (tipi di contratto, orario) | Cambia «Contratto e orario» (anche vuoto); ricarica la pagina | Resta salvato; sceglie contratti e orari | no |
| PROF-43 | /preferenze | Minimo € / Massimo € / Unità | Cambia «Minimo € / Massimo € …» (anche vuoto); ricarica la pagina | Resta salvato; stipendio minimo e massimo (netto/mese o RAL) | no |
| PROF-44 | /preferenze | Mostra anche annunci senza stipendio indicato | Attiva e disattiva «Mostra anche annunci senza stipendio …»; ricarica | Lo stato resta; include annunci senza stipendio | no |
| PROF-45 | /preferenze | Zona (comune) | Cambia «Zona» (anche vuoto); ricarica la pagina | Resta salvato; sceglie il comune di casa | no |
| PROF-46 | /preferenze | Togli (zona) | Premi «Togli» | Svuota zona e raggio | no |
| PROF-47 | /preferenze | Raggio | Scegli un'altra voce in «Raggio» | Scelta salvata; raggio di ricerca in km | no |
| PROF-48 | /preferenze | Tragitto: Mezzo abituale | Nel riquadro «Tragitto» scegli il «Mezzo abituale» | Scelta salvata; auto, mezzi, bici, a piedi | no |
| PROF-49 | /preferenze | Tragitto: Entro | Scegli un'altra voce in «Tragitto: Entro» | Scelta salvata; tempo massimo di viaggio | no |
| PROF-50 | /preferenze | Tragitto: Carburante | Scegli un'altra voce in «Tragitto: Carburante» | Scelta applicata; tipo di carburante | rete |
| PROF-51 | /preferenze | Altri filtri (sezione apribile) | Apri la pagina e osserva «Altri filtri» | Apre i filtri aggiuntivi | no |
| PROF-52 | /preferenze | Settori preferiti / Settori esclusi | Cambia «Settori preferiti / Settori esclusi» (anche vuoto); ricarica la pagina | Resta salvato; filtra per settore | no |
| PROF-53 | /preferenze | Aziende escluse / Agenzie escluse | Cambia «Aziende escluse / Agenzie escluse» (anche vuoto); ricarica la pagina | Resta salvato; esclude aziende e agenzie | no |
| PROF-54 | /preferenze | Pubblicati negli ultimi giorni | Scegli un'altra voce in «Pubblicati negli ultimi giorni» | Scelta salvata; limita all'età dell'annuncio | no |
| PROF-55 | /preferenze | Escludi annunci che richiedono patenti o titoli che non ho | Attiva e disattiva «Escludi annunci che richiedono patenti …»; ricarica | Lo stato resta; esclude per requisiti mancanti | no |
| PROF-56 | /preferenze | Sostegni al reddito: Obblighi (link) | Premi «Sostegni al reddito: Obblighi» | Porta a /obblighi | no |
| PROF-57 | /preferenze | Profilo (link) | Premi «Profilo» | Porta a /profilo | no |
| PROF-58 | /preferenze | Salvataggio automatico delle preferenze | Apri la pagina e osserva «Salvataggio automatico delle preferenze» | Salva da solo | no |
| PROF-59 | /preferenze | Preferenze vuote non rompono nulla | Azzera tutto e lancia una ricerca | Nessun errore; ricerca senza filtri | no |
| PROF-73 | /preferenze | Dove vuoi lavorare (In sede, Ibrido, Da remoto) e giorni in ufficio | Scegli in «Dove vuoi lavorare» e il massimo di giorni in ufficio; prova anche tutto vuoto | Resta salvato; con «Da remoto» compaiono fuso, paesi e contratti esteri | no |
| PROF-74 | /preferenze | Lavoro da remoto e all'estero: fuso, paesi, assunzione, soglia partita IVA | Compila «Lavoro da remoto e all'estero» e ricarica | Valori salvati; vuoti non escludono nulla | no |
| PROF-75 | /preferenze | Livello (Junior, Intermedio, Senior) | Scegli un «Livello», poi «Qualsiasi» | Gli annunci di altro livello perdono punti; vuoto non cambia nulla | no |
| PROF-76 | /preferenze | Valuta degli stipendi e cambio | Scegli un'altra «Valuta degli stipendi» e scrivi il cambio | Gli stipendi si convertono al cambio scritto | no |
| PROF-77 | /preferenze | Aziende preferite: Aggiungi ai preferiti | In «Aziende preferite» scrivi un nome finto e premi «Aggiungi» | L'invio verso quell'azienda aspetta sempre la conferma | no |
| PROF-78 | /preferenze | Aziende preferite: Togli dai preferiti | Togli l'azienda finta dai preferiti | Sparisce dall'elenco | CANC |

## G05 CV e lettere (45 righe)

| id | pagina | elemento | passi | atteso | esterno |
|---|---|---|---|---|---|
| CV-01 | /profilo | Stile del CV (ATS / Moderno / Europass) | Scegli un'altra voce in «Stile del CV» | Scelta applicata; sceglie lo stile del CV | no |
| CV-02 | /profilo | Lingua del CV (Italiano / Inglese) | Scegli Inglese e genera il CV | CV in inglese fedele ai dati; usa l'AI | AI-cloud |
| CV-03 | /profilo | Genera CV (profilo) | Con profilo finto premi Genera CV | PDF del CV pronto; fedeltà verificata prima | AI-cloud |
| CV-04 | /profilo | Visualizza CV | Dopo «Genera CV» premi «Visualizza CV» | Apre l'anteprima del CV già fatto | no |
| CV-05 | /profilo | Lettera di presentazione: Scrivi la lettera | Con profilo finto premi Scrivi la lettera | Lettera scritta con soli dati della scheda | AI-cloud |
| CV-06 | /profilo | Lettera: testo modificabile + Salva modifiche | Cambia «Lettera: testo modificabile + Salva …»; ricarica la pagina | Resta salvato; modifica e salva la lettera | no |
| CV-07 | /profilo | Lettera: Riscrivi | Premi Riscrivi sulla lettera | Nuova versione della lettera, testo modificabile | AI-cloud |
| CV-08 | /profilo | Lettera: Copia | Premi «Lettera: Copia» | Copia il testo | no |
| CV-09 | /profilo | Lettera: Scarica PDF | Premi «Lettera: Scarica PDF» | Scarica la lettera in PDF | no |
| CV-10 | /profilo | Lettera: Adatta a un annuncio (scelta annuncio salvato) | Scegli un'altra voce in «Lettera: Adatta a un annuncio» | Scelta applicata; sceglie l'annuncio da adattare | no |
| CV-11 | /profilo | Lettera: Adatta | Scegli un annuncio finto e premi Adatta | Lettera adattata, scaricabile in PDF | AI-cloud |
| CV-12 | /profilo | Lettera adattata: Copia / Scarica PDF | Premi «Lettera adattata: Copia / Scarica …» | Copia o scarica la versione adattata | no |
| CV-13 | /cv | Modello (ATS / Moderno / Europass) | Scegli un'altra voce in «Modello» | Scelta applicata; sceglie il modello del CV | no |
| CV-14 | /cv | Genera PDF e DOCX | Nello studio premi Genera PDF e DOCX | Due file scaricabili; nuova versione in archivio | AI-cloud |
| CV-15 | /cv | Verifica di fedeltà: CV bloccato senza riscontro | Forza un'affermazione senza riscontro nella scheda e genera | CV bloccato con motivo; niente invio | AI-cloud |
| CV-16 | /cv | CV versionati (linguetta «Versioni») | Genera due CV e apri la linguetta «Versioni» | Due versioni elencate con data | no |
| CV-17 | /settings/candidature | Controlli di stile e clausola privacy nel CV | Scegli una clausola privacy e genera il CV | Clausola nel CV; controlli di stile senza token | no |
| CV-18 | /cv | Scarica PDF (CV pronto) | Premi «Scarica PDF» | Scarica il PDF generato | no |
| CV-19 | /cv | Scarica DOCX (CV pronto) | Premi «Scarica DOCX» | Scarica il DOCX generato | no |
| CV-20 | /cv | Titolo del CV | Cambia «Titolo del CV»; ricarica la pagina | Resta salvato; titolo professionale del CV | no |
| CV-21 | /cv | Profilo (testo di presentazione) | Cambia «Profilo»; ricarica la pagina | Resta salvato; testo di presentazione del CV | no |
| CV-22 | /cv | Competenze (vuoto = tutte) | Cambia «Competenze»; ricarica la pagina | Resta salvato; sceglie le competenze del CV | no |
| CV-23 | /cv | Punti di ogni esperienza (campi + Togli il punto + aggiungi) | Cambia «Punti di ogni esperienza»; ricarica la pagina | Resta salvato; modifica i punti elenco | no |
| CV-24 | /cv | Ordine delle sezioni (trascina) | Trascina una sezione del CV in un'altra posizione | Ordine salvato e visibile in anteprima | no |
| CV-25 | /cv | Mostra <sezione> | Attiva e disattiva «Mostra <sezione>»; ricarica | Lo stato resta; mostra/nasconde una sezione del CV | no |
| CV-26 | /cv | Foto nel CV | Nei controlli dell'anteprima attiva «Foto (meglio senza per i filtri online)» | Lo stato resta; include la foto | no |
| CV-27 | /cv | Carica la foto | Premi «Carica la foto» e scegli un'immagine finta | Carica la foto del CV | no |
| CV-28 | /cv | Rafforza il CV (apri) | Con profilo finto premi e leggi le domande | Due domande sui punti vaghi; costo stimato mostrato | AI-cloud |
| CV-29 | /cv | Rafforza il CV: risposte alle domande + Continua | Rispondi con numeri finti e premi Continua | Punti proposti usano solo i numeri dati da te | AI-cloud |
| CV-30 | /cv | Rafforza il CV: Accetta (punto) | Premi «Rafforza il CV: Accetta» | Accetta un punto proposto | no |
| CV-31 | /cv | Rafforza il CV: Rifiuta (punto) | Premi «Rafforza il CV: Rifiuta» | Rifiuta un punto proposto | no |
| CV-32 | /cv | Rafforza il CV: Chiudi | Premi «Rafforza il CV: Chiudi» | Chiude il dialogo | no |
| CV-33 | /cv | Anteprima (si aggiorna mentre scrivi) | Apri la pagina e osserva «Anteprima» | Anteprima live del CV | no |
| CV-34 | /cv | Filtri online (ATS): Confronta con un annuncio (menu) | Nella linguetta «Filtri online (ATS)» scegli un annuncio in «Confronta con un annuncio» | Scelta applicata; sceglie annuncio o «Incolla il testo» | no |
| CV-35 | /cv | ATS: Testo dell'annuncio | Compila «ATS: Testo dell'annuncio» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| CV-36 | /cv | ATS: Calcola la corrispondenza | Premi «Calcola la corrispondenza» | Percentuale con parole presenti e mancanti | no |
| CV-37 | /cv | ATS: Lo so fare | Premi «ATS: Lo so fare» | Aggiunge una competenza mancante | no |
| CV-38 | /cv | Stato non salvato / Salvataggio automatico | Apri la pagina e osserva «Stato non salvato / Salvataggio …» | Salva le modifiche da solo | no |
| CV-39 | /cv | ATS: Controlla la leggibilità del PDF | In «Filtri online (ATS)» premi «Controlla la leggibilità» | Esito della lettura del PDF come fa un filtro | no |
| CV-40 | /cv | Versioni: Duplica | In «Versioni» premi «Duplica» su una versione | Compare una copia della versione | no |
| CV-41 | /cv | Versioni: Elimina | In «Versioni» premi «Elimina» e conferma | Si cancellano la versione con PDF e DOCX | CANC |
| CV-42 | /cv | Scarica il CV in testo (TXT) | Scarica il CV in formato testo | File di testo con il contenuto del CV | no |
| CV-43 | /cv | Lunghezza del CV e modello a due colonne | Cambia «Lunghezza» e «Modello» (anche due colonne) | L'anteprima si aggiorna; con due colonne c'è l'avviso sui filtri online | no |
| CV-44 | /cv | Sezioni nuove (Progetti, Volontariato, Pubblicazioni, Interessi, Referenze, libera) | Compila una sezione nuova e lasciane una vuota | La piena compare nel CV, la vuota no | no |
| CV-45 | /cv | Rendi più concreto (un punto) | Su un punto di un'esperienza premi «Rendi più concreto» e rispondi | Proposta «Prima/Dopo» da accettare o rifiutare, senza fatti inventati | AI-cloud |

## G06 Fonti (57 righe)

| id | pagina | elemento | passi | atteso | esterno |
|---|---|---|---|---|---|
| FON-01 | /annunci › Fonti | Cerca nuove fonti: Mansioni / Zona | Cambia mansione e zona, anche vuote | La scoperta usa i valori scelti; vuoti non rompono | no |
| FON-02 | /annunci › Fonti | Cerca nuove fonti (pulsante) | Con mansione e zona finte premi e attendi | Barra di avanzamento; proposte che restano al ricaricamento | AI-cloud |
| FON-03 | /annunci › Fonti | Aggiungi a mano: sito o pagina «lavora con noi» | Incolla un sito di prova e premi Aggiungi | Sito classificato: ATS, JSON-LD, ricetta o avviso email | AI-cloud |
| FON-04 | /annunci › Fonti | Cerca un'azienda per nome (ATS) | Compila «Cerca un'azienda per nome» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | rete |
| FON-05 | /annunci › Fonti | Risultato azienda ATS (clic) | Cerca un'azienda ATS nota e clicca | Fonte aggiunta e classificata | AI-cloud |
| FON-06 | /annunci › Fonti | Da sistemare: Reimpara | Su fonte da sistemare premi Reimpara | Nuova ricetta con costo e anteprima prima di salvare | AI-cloud |
| FON-07 | /annunci › Fonti | Da sistemare: Spegni la fonte | Su una fonte che va sistemata premi «Spegni la fonte» | La fonte si spegne, con Annulla | no |
| FON-08 | /annunci › Fonti | Apri Chiavi API / Apri Collegamenti (link) | Premi «Apri Chiavi API / Apri …» | Porta ai collegamenti da sistemare | no |
| FON-09 | /annunci › Fonti | Chiavi delle fonti e «Prova la chiave» dentro la scheda Fonti | Cerca nella scheda Fonti il campo chiave con prova | Chiave inseribile e provabile senza uscire dalla scheda | no |
| FON-10 | /annunci › Fonti | Fonti attive: interruttore Leggi <fonte> | Attiva e disattiva «Fonti attive: interruttore Leggi <fonte>»; ricarica | Lo stato resta; attiva/disattiva la fonte | no |
| FON-11 | /annunci › Fonti | Leggi con l'AI invece della ricetta | Accendi su una fonte, poi spegni | La fonte passa alla lettura AI e torna indietro | AI-cloud |
| FON-12 | /annunci › Fonti | Fonti attive: Elimina | In «Altre azioni» di una fonte finta premi «Elimina» | Fonte sparita dall'elenco | CANC |
| FON-13 | /annunci › Fonti | Recensioni (fonte) | Premi «Recensioni» | Apre l'elenco recensioni del dominio | no |
| FON-14 | /annunci › Fonti | Recensioni: Originale | Premi «Recensioni: Originale» | Apre la recensione originale | rete |
| FON-15 | /annunci › Fonti | Valuta recensioni | Premi su una fonte; conferma il costo se chiesto | Voti 1-10 e recensioni salvate per dominio | AI-cloud |
| FON-16 | /annunci › Fonti | Dati grezzi: Scarica JSON | Premi «Dati grezzi: Scarica JSON» | Scarica i dati dell'ultimo giro | no |
| FON-17 | /annunci › Fonti | Dati grezzi: Scarica HAR | Premi «Dati grezzi: Scarica HAR» | Scarica la traccia di rete | no |
| FON-18 | /annunci › Fonti | Dati grezzi: Cancella | Cancella i dati grezzi di una fonte | File grezzi tolti; link di scarico spariti | CANC |
| FON-19 | /annunci › Fonti | Proposte da confermare: Attiva | Premi «Proposte da confermare: Attiva» | Attiva una fonte proposta | rete |
| FON-20 | /annunci › Fonti | Proposte da confermare: Scarta | Scarta una fonte proposta | Proposta sparita e fonte cancellata | CANC |
| FON-21 | /annunci › Fonti | Dal tuo elenco: Mostra il tuo elenco | Nel riquadro «Dal tuo elenco» premi «Mostra il tuo elenco» | Apre l'elenco di siti | no |
| FON-22 | /annunci › Fonti | Elenco siti: Categoria | Scegli un'altra voce in «Elenco siti: Categoria» | Scelta applicata; filtra per categoria | no |
| FON-23 | /annunci › Fonti | Elenco siti: Solo quelli da attivare | Attiva e disattiva «Elenco siti: Solo quelli da …»; ricarica | Lo stato resta; mostra solo siti nuovi | no |
| FON-24 | /annunci › Fonti | Elenco siti: Seleziona <sito> | Attiva e disattiva «Elenco siti: Seleziona <sito>»; ricarica | Lo stato resta; sceglie i siti | no |
| FON-25 | /annunci › Fonti | Elenco siti: Attiva selezionati | Premi «Elenco siti: Attiva selezionati» | Aggiunge e attiva i siti scelti | rete |
| FON-26 | /annunci › Fonti | Fonti annunci - Limiti (interruttori) | Attiva e disattiva «Fonti annunci - Limiti»; ricarica | Lo stato resta; regole di lettura dei siti | no |
| FON-27 | /annunci › Fonti | Limiti: conferma/Annulla (spegnere un limite) | Premi «Limiti: conferma/Annulla» | Conferma disattivazione di un limite | no |
| FON-28 | /annunci › Fonti | Fonte con conferma di rientro (fallback) | Conferma il ripiego AI su una fonte rotta | La fonte usa l'AI invece della ricetta | AI-cloud |
| FON-29 | API | Trova fonti con ricerca web | Chiama l'endpoint con mansione e zona finte | Elenco di siti proposti con costo e classificazione | AI-cloud |
| FON-30 | /annunci › Fonti | Fonte email_alert (avvisi email dei portali via IMAP) | Collega IMAP di prova con un avviso finto e cerca | Avvisi letti dalla casella e annunci importati | rete |
| FON-31 | /annunci › Fonti | Fonte jsonld (pagina con dati strutturati) | Aggiungi una pagina JSON-LD di prova e cerca | Annunci letti dai dati strutturati | rete |
| FON-32 | /annunci › Fonti | Fonte adzuna (API con chiave gratuita) | Salva la chiave Adzuna, attiva e cerca | Annunci dall'API; senza chiave la fonte è da sistemare | rete |
| FON-33 | /annunci › Fonti | Fonte jooble (API con chiave gratuita) | Salva la chiave Jooble, attiva e cerca | Annunci dall'API; senza chiave la fonte è da sistemare | rete |
| FON-34 | /annunci › Fonti | Fonte ats (16 piattaforme di assunzione) | Aggiungi un'azienda su un ATS (es. Greenhouse) e cerca | Annunci dell'azienda letti dal portale | rete |
| FON-35 | /annunci › Fonti | Fonte recipe_page (pagina con ricetta imparata) | Aggiungi un sito, lascia imparare la ricetta e cerca | Annunci estratti dalla pagina con la ricetta | AI-cloud |
| FON-36 | /annunci › Fonti | Fonte public_endpoint (endpoint pubblico JSON) | Aggiungi un sito con endpoint JSON pubblico e cerca | Annunci letti dall'endpoint scoperto | rete |
| FON-37 | /annunci › Fonti | Fonte inpa (concorsi pubblici) | Attiva inPA e avvia la ricerca | Concorsi pubblici in elenco, o errore chiaro nel Monitor | rete |
| FON-38 | /annunci › Fonti | Fonte gu_concorsi (Gazzetta Ufficiale, 4ª serie) | Attiva la Gazzetta Ufficiale e avvia la ricerca | Bandi in elenco, o errore chiaro nel Monitor | rete |
| FON-39 | /annunci › Fonti | Fonte agency (agenzie per il lavoro) | Attiva le agenzie (es. Umana) e avvia la ricerca | Annunci delle agenzie da sitemap e JSON-LD | rete |
| FON-40 | /annunci › Fonti | Fonte jobspy (Indeed, 1 richiesta ogni 2 secondi) | Verifica che non sia attiva di serie; attivala e cerca | Ritmo lento rispettato; portale vietato spento di serie | rete |
| FON-41 | /annunci › Fonti | Fonte arbeitnow (da remoto, Europa) | Attiva e avvia la ricerca | Annunci da remoto in Europa, o errore nel Monitor | rete |
| FON-42 | /annunci › Fonti | Fonte remotive (da remoto) | Attiva e avvia la ricerca | Annunci da remoto, o errore nel Monitor | rete |
| FON-43 | /annunci › Fonti | Fonte remoteok (da remoto) | Attiva e avvia la ricerca | Annunci da remoto, o errore nel Monitor | rete |
| FON-44 | /annunci › Fonti | Fonte eures (centri per l'impiego, attiva di serie) | Verifica che sia attiva e avvia la ricerca | Annunci EURES per mestiere e regione | rete |
| FON-45 | /annunci › Fonti | Fonte jobicy (da remoto, attiva di serie) | Verifica che sia attiva e avvia la ricerca | Annunci Jobicy in elenco | rete |
| FON-46 | /annunci › Fonti | Fonte himalayas (da remoto, attiva di serie) | Verifica che sia attiva e avvia la ricerca | Annunci Himalayas in elenco | rete |
| FON-47 | /annunci › Fonti | Fonte weworkremotely (attiva di serie) | Verifica che sia attiva e avvia la ricerca | Annunci We Work Remotely in elenco | rete |
| FON-48 | /annunci › Fonti | Fonte hn_hiring (Hacker News, attiva di serie) | Verifica che sia attiva e avvia la ricerca | Annunci «Who is hiring?» in elenco | rete |
| FON-49 | /annunci › Fonti | Ricerca web con Tavily o Brave (chiave personale) | Salva una chiave Tavily o Brave e cerca nuove fonti | Risultati web usati per la scoperta | rete |
| FON-50 | /annunci › Fonti | Eccezione per Indeed: Revoca l'eccezione | Accetta l'eccezione di Indeed leggendo l'avviso, poi «Revoca l'eccezione» | Dopo la revoca la fonte è spenta | rete |
| FON-51 | /annunci › Fonti | Guida degli avvisi email: Come si attiva | Premi «Come si attiva» sugli avvisi email | Passi per portale e link per collegare la posta | no |
| FON-52 | /annunci › Fonti | Impara un sito: avvio | Su un sito proprio di prova premi «Impara questo sito» e leggi la domanda sul costo | Parte solo dopo il sì; diario e istruzioni si compilano | AI-cloud |
| FON-53 | /annunci › Fonti | Impara un sito: accesso e CAPTCHA fatti a mano | Quando chiede, accedi o risolvi nella finestra e premi «Ho fatto l'accesso» o «L'ho risolto, riprendi» | Il lavoro riprende; SearchJob non risolve da solo | rete |
| FON-54 | /annunci › Fonti | Impara un sito: Pausa, Avanti un passo, Continua in background | Durante l'apprendimento prova i tre pulsanti | Si mette in pausa, fa un passo, continua con avviso se serve | no |
| FON-55 | /annunci › Fonti | Impara un sito: Usa questo sito / Correggi a mano | Controlla l'anteprima, premi «Correggi a mano», applica, poi «Usa questo sito» | Fonte attivata, letture senza AI | no |
| FON-56 | /annunci › Fonti | Impara un sito: Dimentica la sessione | Premi «Dimentica la sessione» e conferma | L'accesso salvato sparisce dalla cassaforte | CANC |
| FON-57 | /annunci › Fonti | Impara un sito: Rifai accesso e Rivedi le istruzioni | Sulla riga della fonte imparata prova «Rifai accesso» e «Rivedi le istruzioni» | Riapre la finestra o rilegge il sito dopo conferma | AI-cloud |

## G07 Ricerca e annunci (93 righe)

| id | pagina | elemento | passi | atteso | esterno |
|---|---|---|---|---|---|
| ANN-01 | /annunci | Avvia ricerca | Premi con profilo finto e fonti di serie | Barra per fonte; annunci nuovi in cima con punteggio | AI-cloud |
| ANN-02 | /annunci | Aggiungi annuncio (apri) | Premi «Aggiungi annuncio» | Apre il dialogo per aggiungere un annuncio | no |
| ANN-03 | /annunci | Link dell'annuncio | Compila «Link dell'annuncio» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| ANN-04 | /annunci | Oppure incolla il testo | Compila «Oppure incolla il testo» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| ANN-05 | /annunci | Aggiungi (conferma annuncio) | Incolla link finto o testo d'annuncio e premi | Annuncio analizzato e valutato con punteggio | AI-cloud |
| ANN-06 | /annunci | Deduplica fuzzy titolo, azienda e luogo | Aggiungi due annunci quasi uguali | Un solo annuncio, nessun doppione | no |
| ANN-07 | /annunci | Controllo link attivo e annunci scaduti | Aggiungi annuncio finto con link morto | Segnato scaduto o link non attivo | rete |
| ANN-08 | /annunci | Ricerca in corso (stato) | Apri la pagina e osserva «Ricerca in corso» | Mostra l'avanzamento | no |
| ANN-09 | /annunci | Le mie ricerche (finestra delle ricerche salvate) | Premi «Le mie ricerche» e poi «Apri» su una ricerca | Elenco con nuovi, periodicità e ultima volta; «Apri» applica la ricerca | no |
| ANN-10 | /annunci | Le mie ricerche: Ripeti e Duplica | In «Le mie ricerche» premi «Ripeti», poi «Duplica» | Parte la ricerca; compare una copia | AI-cloud |
| ANN-11 | /annunci | Le mie ricerche: Modifica | In «Le mie ricerche» premi «Modifica», cambia il nome e premi «Salva le modifiche» | La ricerca cambia nome e filtri | no |
| ANN-12 | /annunci | Aggiorna con i filtri attuali | Premi «Aggiorna con i filtri attuali» | Sovrascrive i filtri salvati | no |
| ANN-13 | /annunci | Elimina (ricerca salvata) | In «Le mie ricerche» premi «Elimina» su una ricerca finta | La scheda sparisce; gli annunci restano | CANC |
| ANN-14 | /annunci | Rinomina ricerca (finestra: Nome + Salva) | Apri la pagina e osserva «Rinomina ricerca» | Conferma il nuovo nome | no |
| ANN-15 | /annunci | Linguette Annunci / Fonti / Concorsi | Passa tra «Annunci», «Fonti» e «Concorsi» | Alterna elenco annunci e gestione fonti | no |
| ANN-16 | /annunci | Vista Elenco / Mappa | Premi «Vista Elenco / Mappa» | Alterna elenco e mappa | no |
| ANN-17 | /annunci | Filtri di stato: Tutti, Sopra la soglia, Nuovi, Salvati, Scartati | Premi in sequenza i filtri di stato | Filtra per stato (con conteggi) | no |
| ANN-18 | /annunci | Annunci scartati consultabili | Scarta un annuncio e apri il filtro «Scartati» | L'annuncio compare e si può ripristinare | no |
| ANN-19 | /annunci | Scarica Excel | Premi «Scarica» e «Scarica Excel» | File con annunci e colonna «Letto con» | no |
| ANN-20 | /annunci | Scarica CSV | Premi «Scarica» e «Scarica CSV» | File con annunci e colonna «Letto con» | no |
| ANN-21 | /annunci | Filtro Cerca (ruolo, azienda, parola) | Scrivi nel campo «Cerca: ruolo, azienda…» | Il valido è accettato, l'errato segnalato | no |
| ANN-22 | /annunci | Filtro Luogo | Apri «Filtri», imposta «Luogo», poi svuotalo | Il valido è accettato, l'errato segnalato | no |
| ANN-23 | /annunci | Filtro Tragitto max (min) | Apri «Filtri», imposta «Tragitto max (min)», poi svuotalo | Il valido è accettato, l'errato segnalato | no |
| ANN-24 | /annunci | Filtro Stipendio min (€ l'anno) | Apri «Filtri», imposta «Stipendio min (€ l'anno)», poi svuotalo | Il valido è accettato, l'errato segnalato | no |
| ANN-25 | /annunci | Filtro Voto minimo | Apri «Filtri», imposta «Voto minimo», poi «Qualsiasi» | Restano gli annunci con voto uguale o maggiore | no |
| ANN-26 | /annunci | Filtro Fonte | Apri «Filtri», imposta «Fonte», poi svuotalo | Scelta applicata; filtra per fonte | no |
| ANN-27 | /annunci | Filtro Solo remoto | Apri «Filtri», imposta «Solo remoto», poi svuotalo | Lo stato resta; solo annunci da remoto | no |
| ANN-28 | /annunci | Azzera (filtri) | Premi «Azzera» | Toglie i filtri | no |
| ANN-29 | /annunci | 0 risultati: suggerimento del filtro da allentare | Metti filtri troppo stretti | Suggerimento del filtro da allentare | no |
| ANN-30 | /annunci | Salva ricerca | Premi «Salva ricerca» | Apre il dialogo per salvare i filtri | no |
| ANN-31 | /annunci | Salva ricerca (finestra: Nome + Salva) | Apri la pagina e osserva «Salva ricerca» | Salva la ricerca con nome | no |
| ANN-32 | /annunci | Filtri nell'indirizzo della pagina | Applica dei filtri, copia l'indirizzo e aprilo in una scheda nuova | Gli stessi filtri risultano applicati | no |
| ANN-33 | /annunci | Elenco annunci: riga | Premi «Elenco annunci: riga» | Apre il dettaglio (frecce su/giù per scorrere) | no |
| ANN-34 | /annunci | Frecce su/giù nell'elenco | Premi «Frecce su/giù nell'elenco» | Sposta la selezione tra gli annunci | no |
| ANN-35 | /annunci | Confronta «annuncio» (spunta riga) | Attiva e disattiva «Confronta «annuncio»»; ricarica | Lo stato resta; seleziona fino a 3 annunci da confrontare | no |
| ANN-36 | /annunci | Barra Confronto: Confronta | Premi «Barra Confronto: Confronta» | Apre il confronto | no |
| ANN-37 | /annunci | Barra Confronto: Annulla | Premi «Barra Confronto: Annulla» | Svuota la selezione | no |
| ANN-38 | /annunci | Dettaglio annuncio (pannello laterale) | Apri la pagina e osserva «Dettaglio annuncio» | Mostra l'annuncio scelto | no |
| ANN-39 | /annunci | Voto da 1 a 10, punteggio con motivi e lacune | Apri il dettaglio di un annuncio valutato | Voto e soglia coerenti, con «Perché» e lacune | no |
| ANN-40 | /annunci | Chiudi dettaglio / tasto Esc | Premi «Chiudi dettaglio / tasto Esc» | Chiude il pannello | no |
| ANN-41 | /annunci | Candidati (dal dettaglio) | Su un annuncio finto con email di prova premi «Candidati» | Prepara solo la bozza con lettera e CV; nessuna email parte; si invia da Candidature con «Controlla e invia» | AI-cloud |
| ANN-42 | /annunci | Candidati (verifica) (annuncio sospetto) | Su un annuncio finto segnalato truffa premi «Candidati (verifica)» | Avviso di truffa visibile; nessun invio senza «Conferma e invia comunque» e «Conferma» | AI-cloud |
| ANN-43 | /annunci | Apri l'annuncio | Premi «Apri l'annuncio» | Apre il sito originale | rete |
| ANN-44 | /annunci | Salva / Salvato | Premi «Salva / Salvato» | Salva o toglie dai salvati | no |
| ANN-45 | /annunci | Scarta (apri) | Premi «Scarta» | Apre la finestra del motivo | no |
| ANN-46 | /annunci | Scarta annuncio (finestra: motivo + nota) | Apri la pagina e osserva «Scarta annuncio» | Scarta con motivo | no |
| ANN-47 | /annunci | Ripristina (annuncio scartato) | Premi «Ripristina» | Rimette tra i nuovi | no |
| ANN-48 | /annunci | Annulla (avviso dopo scarto o salvataggio) | Premi «Annulla» | Annulla l'ultimo cambio di stato | no |
| ANN-49 | /annunci | Scarto con motivo e apprendimento dei pesi | Scarta 3 annunci simili con motivo e rilancia | La ricerca impara: punteggi diversi dopo gli scarti | no |
| ANN-50 | /annunci | Segnala alla Polizia Postale | Premi «Segnala alla Polizia Postale» | Apre il sito per segnalare la truffa | rete |
| ANN-51 | /annunci | Anti-truffa: «Possibile truffa» | Apri annuncio finto con segnali di truffa | Etichetta truffa; candidatura veloce disattivata | no |
| ANN-52 | /annunci | Etichette fantasma, requisito bloccante, trasparenza salariale | Apri annunci finti vecchi o ripubblicati | Etichette fantasma, requisito bloccante e netto mostrate | no |
| ANN-53 | /annunci | Raccordi ISTAT, ATECO e CCNL indicativo | Apri un annuncio con settore e stipendio noti | CCNL indicativo e stipendio netto mostrati | no |
| ANN-54 | /annunci | Tragitto (riga) / Calcola | Premi «Tragitto / Calcola» | Calcola il tempo di viaggio | rete |
| ANN-55 | /annunci | Allegati: Cerca allegati | Premi «Allegati: Cerca allegati» | Cerca allegati nella pagina dell'annuncio | rete |
| ANN-56 | /annunci | Allegati: Salva nei documenti | Premi «Allegati: Salva nei documenti» | Scarica e salva l'allegato | rete |
| ANN-57 | /annunci | Allegati: Nei documenti (link) | Premi «Allegati: Nei documenti» | Porta ai documenti del profilo | no |
| ANN-58 | /annunci | Chi conosco in questa azienda: Chiedi una segnalazione | Premi «Chi conosco in questa azienda: …» | Apre la bozza di richiesta a un contatto | no |
| ANN-59 | /annunci | Annunci simili (elenco) | Premi «Annunci simili» | Mostra annunci simili e doppioni | no |
| ANN-60 | /annunci | Mappa: legenda e marcatori | Apri la pagina e osserva «Mappa: legenda e marcatori» | Legenda e punti; i punti vicini si raggruppano in un numero e il clic apre il gruppo | rete |
| ANN-61 | /annunci | Mappa: Mostra le aziende | Attiva e disattiva «Mappa: Mostra le aziende»; ricarica | Lo stato resta; aggiunge le aziende alla mappa | rete |
| ANN-62 | /annunci | Mappa: marcatore/annuncio | Premi «Mappa: marcatore/annuncio» | Apre l'annuncio | no |
| ANN-63 | /annunci | Mappa: Apri Aziende | Premi «Mappa: Apri Aziende» | Porta a /aziende | no |
| ANN-64 | /annunci | Confronto annunci (pagina) | Apri il confronto con 2-3 annunci | Tabella di confronto affiancata | AI-cloud |
| ANN-65 | /annunci | Confronto: Chiedi all'AI | Nel confronto premi «Chiedi all'AI quale conviene» | Motivazione dell'AI su quale scegliere | AI-cloud |
| ANN-66 | /annunci | Confronto: titolo annuncio (link) | Premi «Confronto: titolo annuncio» | Torna agli Annunci | no |
| ANN-67 | /annunci | Confronto: Annunci (link) | Premi «Confronto: Annunci» | Torna a /annunci | no |
| ANN-68 | API | Ricerche suggerite e lacune ricorrenti | Chiama suggestions e gaps su profilo finto | Suggerimenti di ricerca e lacune elencati | no |
| ANN-69 | /annunci | Nuova ricerca (finestra) | Premi «Nuova ricerca», scegli cosa, dove ed entro quanto, apri «Altri filtri» e premi «Avvia ricerca» | Si vede la stima degli annunci; parte la ricerca; anche tutto vuoto funziona | AI-cloud |
| ANN-70 | /annunci | Nuova ricerca: Salva per ripeterla | Nella finestra scrivi il «Nome», scegli «Quando ripeterla» e premi «Salva ricerca» | La ricerca compare in «Le mie ricerche» | no |
| ANN-71 | /annunci | Dettagli della ricerca: fasi e fonti lette dal vivo | Durante una ricerca apri «Dettagli della ricerca» | Fasi e fonti si aggiornano mentre va avanti | no |
| ANN-72 | /annunci | Ricerca: Ferma, Rimanda di un'ora, Parti ora | Prova «Ferma la ricerca», «Rimanda di un'ora», «Parti ora» e «Annulla la ricerca» | La ricerca si ferma, si rimanda o parte come detto | no |
| ANN-73 | /annunci | Ordine: migliori / Migliori vicino a casa | Cambia «Ordine» | L'elenco si riordina | no |
| ANN-74 | /annunci | Filtri Contratto ed Escludi le parole; Togli tutti | In «Filtri» scegli «Contratto», scrivi parole da escludere, poi «Togli tutti» | I filtri attivi compaiono come etichette e si tolgono | no |
| ANN-75 | /annunci | Aggiungi: foto dell'annuncio | In «Aggiungi un annuncio o una candidatura», scheda «Foto», scegli un'immagine finta | Letta sul PC; al cloud solo con «Sì, mandala al cloud questa volta» | AI-cloud |
| ANN-77 | /annunci | Concorsi: filtri, Segui / Non seguire più, Apri il bando | Nella linguetta «Concorsi» filtra per esito e scadenza, premi «Segui» e «Apri il bando» | Elenco con esito dei requisiti; il seguito avvisa in scadenza | rete |
| ANN-78 | /annunci | Concorsi: Carica il PDF del bando | Carica un PDF finto con «Carica il PDF del bando» | Requisiti letti sul PC e confrontati con il profilo | no |
| ANN-79 | /annunci | Concorsi: Leggi i requisiti con l'AI | Premi «Leggi i requisiti con l'AI» e conferma | Parte solo dopo la conferma; età, cittadinanza e albi si confrontano sul PC | AI-cloud |
| ANN-80 | /annunci | Concorsi: Aggiungi al calendario | Premi «Aggiungi al calendario» | File .ics con la scadenza | no |
| ANN-81 | /annunci | Indaga su chi assume: Avvia | Nel dettaglio premi «Indaga su chi assume», leggi la stima e premi «Avvia» (persona spenta di serie) | Allarmi, giudizio e prove con le fonti, salvati sul PC | AI-cloud |
| ANN-82 | /annunci | Indagine: Incolla il testo e Rifai il giudizio | Su una fonte che non si apre premi «Incolla il testo», «Aggiungi alle prove», poi «Rifai il giudizio» | Il testo incollato entra nel giudizio | AI-cloud |
| ANN-83 | tutte le pagine | Indagine: avviso del CAPTCHA in tutta l'app | Quando una fonte dell'indagine chiede il controllo «non sono un robot», cambia pagina | L'avviso compare ovunque e porta all'annuncio; fonte segnata «Aspetta te» | rete |
| ANN-85 | /annunci | Controlla l'azienda: partita IVA (VIES) | Su un annuncio con partita IVA finta premi «Controlla la partita IVA» | Esito VIES, o avviso se il servizio non risponde | rete |
| ANN-86 | /annunci | Agenzia per il lavoro: Apri l'Albo | Su un annuncio di agenzia premi «Apri l'Albo» (indirizzo mai verificato a mano) | Si apre la pagina dell'Albo e il nome si copia | rete |
| AVV-46 | /importa | Salva in SearchJob (pagina bookmarklet) | Dal segnalibro salva un annuncio di prova | Annuncio analizzato e presente in Annunci | AI-cloud |
| AVV-47 | /importa | Riprova (importa) | Con salvataggio fallito premi Riprova | Il salvataggio si ripete senza doppioni | AI-cloud |
| AVV-48 | /importa | Apri l'annuncio (importa) | Premi «Apri l'annuncio» | Apre l'annuncio salvato negli Annunci | no |
| AVV-49 | /importa | Chiudi (importa) | Premi «Chiudi» | Chiude la finestra | no |
| IMP-01 | /settings/generale | Salva in SearchJob (segnalibro da trascinare) | In Generale, «Salva da qualunque sito», trascina «Salva in SearchJob» nella barra dei preferiti | Segnalibro da mettere nella barra preferiti | no |
| NAV-35 | palette (Ctrl K) | Ricerca veloce (campo palette) | Digita parte di un annuncio, azienda o contatto | Risultati misti in pochi istanti | no |
| NAV-36 | palette (Ctrl K) | Palette: Ricerca salvata: <nome> | Premi «Palette: Ricerca salvata: <nome>» | Apre Annunci con i filtri salvati | no |
| NAV-37 | palette (Ctrl K) | Palette: Avvia ricerca | Dalla palette lancia «Avvia ricerca» | Si apre Annunci e parte la ricerca | no |
| NAV-38 | palette (Ctrl K) | Palette: risultati annunci/aziende/contatti | Premi «Palette: risultati annunci/aziende/contatti» | Apre il risultato scelto (Invio) | no |

## G08 Aziende e contatti (55 righe)

| id | pagina | elemento | passi | atteso | esterno |
|---|---|---|---|---|---|
| AZI-01 | /aziende | Scheda Trova | Apri la pagina e osserva «Scheda Trova» | Cerca aziende vicine | no |
| AZI-02 | /aziende | Scheda Da inviare | Apri la pagina e osserva «Scheda Da inviare» | Candidature spontanee preparate | no |
| AZI-03 | /aziende | Scheda Da contattare a mano | Apri la pagina e osserva «Scheda Da contattare a mano» | Aziende senza email | no |
| AZI-04 | /aziende | Settore | Scegli un'altra voce in «Settore» | Scelta applicata; sceglie il settore | no |
| AZI-05 | /aziende | Raggio | Compila «Raggio» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| AZI-06 | /aziende | Trova aziende | Premi «Trova aziende» | Cerca aziende vicine | rete |
| AZI-07 | /aziende | Aziende anche da Google Places (chiave personale) | Salva la chiave Places e cerca aziende | Aziende anche da Places; tetto richieste mensile | rete |
| AZI-08 | /aziende | Seleziona <azienda> | Attiva e disattiva «Seleziona <azienda>»; ricarica | Lo stato resta; sceglie le aziende da contattare | no |
| AZI-09 | /aziende | Prepara selezionate | Con modo a conferma, scegli 3 aziende finte e premi | Bozze in «Da inviare»; nulla parte da solo | INVIO |
| AZI-10 | API | Valuta reputazione | Chiama la rotta con un'azienda finta: nell'interfaccia non c'è il pulsante | Voto e recensioni per azienda | AI-cloud |
| AZI-11 | /aziende | Da inviare: Approva <azienda> | Attiva e disattiva «Da inviare: Approva <azienda>»; ricarica | Lo stato resta; approva ogni lettera | no |
| AZI-12 | /aziende | Da inviare: Anteprima della lettera | Apri la pagina e osserva «Da inviare: Anteprima della lettera» | Mostra la lettera | no |
| AZI-13 | /candidature | Spontanee: etichetta «Spontanea» e invii distanziati | Dopo l'invio guarda l'elenco candidature | Etichetta «Spontanea»; un invio per giro, 3-12 minuti | INVIO |
| AZI-14 | /aziende | Da contattare a mano: esito (pulsanti) | Premi «Da contattare a mano: esito» | Segna l'esito del contatto manuale | no |
| AZI-15 | /aziende | Escludi dalle ricerche | Apri un'azienda finta e premi «Escludi dalle ricerche» | L'azienda esce dalle ricerche e dalle spontanee | no |
| AZI-16 | API | Trova contatti dell'azienda | Chiama la rotta con un'azienda finta: nell'interfaccia non c'è il pulsante | Cerca referenti dell'azienda | rete |
| AZI-17 | /aziende | Contatti aziendali solo generici | Trova contatti di un'azienda finta | Solo caselle generiche, mai PEC o persone | rete |
| AZI-18 | /contatti | Aggiungi contatto (apri) | Premi «Aggiungi contatto» | Apre il modulo | no |
| AZI-19 | /contatti | Contatti presi dagli annunci | Aggiungi annuncio finto con referente e apri Contatti | Contatto creato con origine annuncio | no |
| AZI-20 | /contatti | Aggiungi contatto: campi + Salva | Apri la pagina e osserva «Aggiungi contatto: campi + Salva» | Crea un contatto (serve email o telefono) | no |
| AZI-21 | /contatti | Cerca nome, azienda, email… | Compila «Cerca nome, azienda, email…» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| AZI-22 | /contatti | Filtri contatti (pulsanti) | Premi «Filtri contatti» | Filtra per categoria | no |
| AZI-23 | /contatti | Forse sono la stessa persona: scegli quale tenere (2 pulsanti) | Unisci due contatti finti duplicati | Resta quello scelto; l'altro è cancellato | CANC |
| AZI-24 | /contatti | Non sono la stessa persona | Premi «Non sono la stessa persona» | Scarta la proposta di unione | no |
| AZI-25 | /contatti | Tabella contatti: riga | Premi «Tabella contatti: riga» | Apre la scheda del contatto | no |
| AZI-26 | /contatti | Scheda contatto: Scrivi email | Premi «Scheda contatto: Scrivi email» | Apre la finestra email | no |
| AZI-27 | /contatti | Scheda contatto: Chiama | Premi «Scheda contatto: Chiama» | Chiama il numero (tel:) | no |
| AZI-28 | /contatti | Scheda contatto: Segna chiamata | Premi «Scheda contatto: Segna chiamata» | Apre il modulo di registro chiamata | no |
| AZI-29 | /contatti | Scheda contatto: copia valore | Premi «Scheda contatto: copia valore» | Copia email o telefono | no |
| AZI-30 | /contatti | Scheda contatto: campi + Salva modifiche | Cambia «Scheda contatto: campi + Salva …»; ricarica la pagina | Resta salvato; aggiorna il contatto | no |
| AZI-31 | /contatti | Scheda contatto: Non contattare | Attiva e disattiva «Scheda contatto: Non contattare»; ricarica | Lo stato resta; blocca i messaggi a questo contatto | no |
| AZI-32 | /contatti | Scheda contatto: Elimina contatto | Elimina un contatto finto | Contatto, eventi e promemoria cancellati | CANC |
| AZI-33 | /contatti | Segna chiamata: Esito + nota + Salva | Apri la pagina e osserva «Segna chiamata: Esito + nota …» | Registra la chiamata | no |
| AZI-34 | /contatti | Scrivi email: Oggetto / Testo | Scrivi oggetto e testo, poi lasciali vuoti | Campi accettati; vuoto segnalato senza errori | no |
| AZI-35 | /contatti | Scrivi email: Bozza | Premi Bozza su un contatto finto | Bozza senza nome né recapiti reali; modificabile | AI-cloud |
| AZI-36 | /contatti | Scrivi email: Invia | Scrivi a un contatto di prova e premi Invia | Email partita dall'SMTP dell'utente; evento nello storico | INVIO |
| AZI-37 | /contatti | Richiesta di segnalazione (bozza referral) | Da annuncio premi «Chiedi una segnalazione» | Bozza di richiesta, non inviata | AI-cloud |
| AZI-38 | /contatti | Relazione: Forza del legame / Risentirsi ogni (settimane) + Salva frequenza | Cambia «Relazione: Forza del legame / …»; ricarica la pagina | Resta salvato; imposta il legame e la frequenza | no |
| AZI-39 | /contatti | Promemoria: testo + Per oggi | Premi «Promemoria: testo + Per oggi» | Crea un promemoria per oggi | no |
| AZI-40 | /contatti | Promemoria: Scrivi tra 2 settimane | Premi «Promemoria: Scrivi tra 2 settimane» | Promemoria tra 14 giorni | no |
| AZI-41 | /contatti | Promemoria: Richiama il… (data) | Premi «Promemoria: Richiama il…» | Promemoria alla data scelta | no |
| AZI-42 | /contatti | Promemoria: Fatto (casella) | Attiva e disattiva «Promemoria: Fatto»; ricarica | Lo stato resta; segna fatto | no |
| AZI-43 | /contatti | Promemoria: Elimina | Elimina un promemoria di prova | Promemoria sparito | CANC |
| AZI-44 | /contatti | Origine e collegamenti / Storico | Apri la pagina e osserva «Origine e collegamenti / Storico» | Mostra origine e cronologia | no |
| AZI-45 | /aziende | Linguette Tutte, Con annunci aperti, Con candidature, Agenzie | Passa tra le quattro linguette | Elenco delle aziende con contatori coerenti | no |
| AZI-46 | /aziende | Filtra le aziende | Scrivi in «Filtra per nome o comune» | Restano le aziende che corrispondono | no |
| AZI-47 | /aziende | Scheda dell'azienda: Note e cosa hai sentito | Apri un'azienda, scrivi una nota ed esci dal campo | La nota resta dopo il ricarico, solo sul PC | no |
| AZI-48 | /aziende | Riporta nelle ricerche | Su un'azienda esclusa premi «Riporta nelle ricerche» | L'azienda rientra | no |
| AZI-49 | /aziende | Reputazione: recensioni sui siti | Nella scheda dell'azienda, riquadro «Reputazione», apri i collegamenti | Si aprono le recensioni sul sito esterno | rete |
| AZI-50 | /aziende | Scheda: Candidatura spontanea | Premi «Candidatura spontanea» su un'azienda finta | Prepara la lettera; nulla parte senza approvazione | AI-cloud |
| AZI-51 | /aziende | Agenzia: Sono iscritto, Ho chiamato oggi, Modifica | Su un'agenzia finta salva l'iscrizione, premi «Ho chiamato oggi», poi «Modifica» | Richiamo calcolato e visibile in «Da fare» | no |
| AZI-52 | /aziende | Agenzia: Togli l'iscrizione | Premi «Togli l'iscrizione» e conferma | Il richiamo non compare più | CANC |
| AZI-53 | /contatti | Mostra la rete LinkedIn | Premi «Mostra la rete LinkedIn» | Compaiono i contatti importati, nascosti di serie | no |
| CAND-01 | /aziende | Invia selezionate | Approva una bozza verso dominio proprio e premi | Bozza in coda; parte al giro di un minuto | INVIO |
| NAV-39 | palette (Ctrl K) | Palette: Nuovo contatto | Premi «Palette: Nuovo contatto» | Apre Contatti con il modulo nuovo | no |

## G09 Candidature e invii (75 righe)

| id | pagina | elemento | passi | atteso | esterno |
|---|---|---|---|---|---|
| AI-01 | /candidatura/colloquio/<id> | Simula 10 minuti (apri) | Dalla candidatura premi «Prepara il colloquio», poi «Simula 10 minuti» | Apre la simulazione guidata | no |
| AI-02 | /candidatura/colloquio/<id> | Simulazione: Inizia | Su candidatura finta avvia la simulazione | L'intervistatore fa la prima domanda | AI-cloud |
| AI-03 | /candidatura/colloquio/<id> | Simulazione: La tua risposta + invio | Rispondi a 2 domande simulate | Domande successive e riscontro finale | AI-cloud |
| AI-04 | /offerte | Negoziazione: Scrivi con l'AI | Su offerta finta premi Scrivi con l'AI | Bozza di risposta, non inviata | AI-cloud |
| ANN-76 | /annunci | Aggiungi: Candidatura fatta fuori | Nella scheda «Candidatura fatta fuori» scrivi azienda, mansione, canale e data e premi «Salva la candidatura» | Compare in Candidature come segnata da te, senza solleciti; una data futura è rifiutata | no |
| CAND-02 | /candidature | Vista: Elenco / Bacheca | Passa tra «Elenco» e «Bacheca» | Cambia vista delle candidature | no |
| CAND-03 | /candidature | Registro delle attività (link) | Premi «Registro delle attività» | Porta al registro in /obblighi | no |
| CAND-04 | /candidature | Confronta offerte (N) / Vedi l'offerta | Con due offerte finte premi «Confronta offerte», poi «Valuta l'offerta» su una candidatura | Porta a /offerte | no |
| CAND-05 | /candidature | Serve il tuo intervento (banner): Riprova | Con candidatura bloccata di prova, premi Riprova | Prepara di nuovo e si apre «Confermi l'invio?»; nessun invio senza «Conferma»; esito nel registro | INVIO |
| CAND-06 | /candidature | Banner: Non è arrivata: invia di nuovo | Su candidatura di prova «potrebbe essere già stata inviata», premi «Non è arrivata: invia di nuovo» | Si apre «Confermi l'invio?»; il reinvio parte solo con «Conferma», una sola volta | INVIO |
| CAND-07 | /candidature | Banner: Conferma e invia comunque | Con avviso di rischio finto, premi; destinatario di prova | Dopo la conferma del rischio si apre «Confermi l'invio?»; invio solo con «Conferma», registrato; nessun doppio invio | INVIO |
| CAND-08 | /candidature | Banner: Allega e invia (documento d'identità) | Solo con documento finto: conferma ogni volta | Il documento finto compare tra gli allegati dell'anteprima; parte solo con «Conferma», mai senza conferma | INVIO |
| CAND-09 | /candidature | Elenco: Conferma invio | Su candidatura «Da confermare» finta (modalità Con approvazione), premi Conferma invio | Invio una sola volta; stato Inviata (modalità Con approvazione invariata dal 05/12/2026) | INVIO |
| CAND-10 | /candidature | Blocco doppi invii sempre attivo | Premi due volte «Conferma» nella stessa anteprima finta, poi di nuovo «Candidati» sullo stesso annuncio | Un solo invio; il secondo clic non invia; «Candidati» riporta alla stessa candidatura | INVIO |
| CAND-11 | /settings/candidature | Limiti di invio: tetto giornaliero e punteggio minimo | Imposta tetto 1 e prova due invii di prova | Il secondo invio è bloccato dal limite anche da «Conferma»: la finestra mostra il motivo e l'anteprima resta | INVIO |
| CAND-12 | /candidature | «Serve il tuo intervento» con motivo | Provoca un blocco finto (CAPTCHA, domanda nuova, fedeltà) | Banner con motivo chiaro e azione possibile | no |
| CAND-13 | /candidature | Elenco: riga e dettaglio a fianco | Clicca una candidatura nell'elenco | A destra prossimo passo, esito, CV usato, annuncio e cronologia | no |
| CAND-14 | /candidature | Bacheca: Trascina candidatura | Trascina una candidatura finta in un'altra colonna | Stato aggiornato e registrato | no |
| CAND-15 | /candidature | Bacheca: Sposta in… | Scegli un'altra voce in «Bacheca: Sposta in…» | Scelta salvata; cambia lo stato senza trascinare | no |
| CAND-16 | /candidature | Bacheca: Dettagli | Premi «Bacheca: Dettagli» | Apre il pannello | no |
| CAND-17 | /candidature | Bacheca: Mostra (colonna lunga) | Premi «Bacheca: Mostra» | Espande la colonna | no |
| CAND-18 | /candidature | Dettaglio: Stato (menu) | Nel dettaglio apri «Gestisci la candidatura» e cambia «Stato» | Scelta salvata; cambia lo stato | no |
| CAND-19 | /candidature | Dettaglio: data, ora, luogo e durata del colloquio | In «Gestisci la candidatura» scrivi data, ora, «Luogo» e «Durata (minuti)» | Resta salvato; fissa il colloquio | no |
| CAND-20 | /candidature | Dettaglio: Salva colloquio | Premi «Dettaglio: Salva colloquio» | Salva il colloquio | no |
| CAND-21 | /candidature | Dettaglio: Scarica evento calendario | Premi «Dettaglio: Scarica evento calendario» | Scarica il file .ics | no |
| CAND-22 | /candidature | Dettaglio: Registro (voce con schermata) | Premi «Dettaglio: Registro» | Apre la schermata dell'invio | no |
| CAND-23 | /candidature | Cronologia degli invii ed esportazione delle candidature | Dopo un invio di prova guarda la «Cronologia» della candidatura e usa «Esporta» | Destinatario, canale, data ed esito in cronologia e nel file | no |
| CAND-24 | /candidature | Sollecito: testo + Invia sollecito | Su candidatura inviata di prova, premi; destinatario di prova | Sollecito partito una volta; il secondo clic è rifiutato | INVIO |
| CAND-25 | /candidatura/colloquio/<id> | Preparazione al colloquio: Prepara | Su candidatura finta premi Prepara | Domande e risposte preparate, rileggibili dopo | AI-cloud |
| CAND-26 | /candidatura/colloquio/<id> | Riflessione dopo il colloquio: Storie usate + Salva la riflessione | Cambia «Riflessione dopo il colloquio: Storie …»; ricarica la pagina | Resta salvato; registra com'è andato il colloquio | no |
| CAND-27 | /candidature | CV usato: parole chiave aggiunte | Apri la pagina e osserva «CV usato: parole chiave aggiunte» | Mostra il CV della candidatura | no |
| CAND-28 | /offerte | Offerte: Modifica <azienda> | Nel confronto premi «Modifica» sull'offerta di un'azienda finta | Apre il modulo dell'offerta | no |
| CAND-29 | /offerte | Offerta: campi (RAL, benefit, ferie...) + Salva / Annulla | Cambia «Offerta: campi + Salva / …»; ricarica la pagina | Resta salvato; registra le condizioni offerte | no |
| CAND-30 | /offerte | Offerte: Prepara risposta | Premi «Offerte: Prepara risposta» | Apre la bozza di risposta | no |
| CAND-31 | /offerte | Negoziazione: La tua risposta (campo) | Cambia «Negoziazione: La tua risposta»; ricarica la pagina | Resta salvato; scrive o modifica la risposta | no |
| CAND-32 | /offerte | Negoziazione: Copia | Premi «Negoziazione: Copia» | Copia la risposta | no |
| CAND-33 | /offerte | Negoziazione: Chiudi | Premi «Negoziazione: Chiudi» | Chiude il pannello | no |
| CAND-34 | /offerte | Risposta: Oggetto + Scrivi email | In «Prepara risposta» compila l'oggetto e premi «Scrivi email» (destinatario di prova) | Email inviata; nessuna bozza AI parte da sola | INVIO |
| CAND-35 | /offerte | Offerte: calcola tempi di viaggio | Premi «Offerte: calcola tempi di viaggio» | Calcola i tempi su strada | rete |
| CAND-36 | API | Modalità di candidatura Manuale, Con approvazione, Automatica | Cambia apply_mode del profilo via API e premi «Candidati» su un modulo finto, poi «Controlla e invia» | Manuale: bozza, il modulo si invia solo con «Conferma»; Con approvazione: si compila e attende «Conferma invio»; Automatica: anche lei si ferma alla bozza | INVIO |
| CAND-42 | /candidature | Finestra «Confermi l'invio?»: Conferma / Annulla | Su una bozza finta premi «Controlla e invia»: controlla destinatario, oggetto, testo, allegati; premi Annulla, poi Esc, poi riapri e premi «Conferma» | La finestra si apre subito nella stessa pagina; Annulla, Esc e la X non inviano nulla (stato «Da inviare» in Elenco e Bacheca), un clic fuori non la chiude; «Conferma» invia proprio ciò che la finestra mostra, una volta, e mostra l'esito; se non parte, il motivo resta nella finestra | INVIO |
| CAND-43 | /candidature | Elenco: Rivedi e invia (stato Da inviare) | Su candidatura «Da inviare» finta, premi Rivedi e invia | Riapre la stessa anteprima, senza nuovo costo AI; invio solo con «Conferma» | INVIO |
| CAND-44 | /candidature | Linguette Tutte, Da fare entro domani, In attesa, Chiuse, Inviate da solo | Passa tra le linguette | Contatori ed elenco coerenti | no |
| CAND-45 | /candidature | Esporta le candidature in Excel o CSV | Premi «Esporta» e scegli «Excel», poi «CSV» | File con le candidature e gli esiti | no |
| CAND-46 | /candidature | Copia dell'annuncio | Apri «Copia dell'annuncio» e premi «Copia il testo» | Il testo com'era alla preparazione, anche se l'annuncio non c'è più | no |
| CAND-47 | /candidature | Modifica titolo e lettera nell'anteprima | In «Controlla prima di inviare» premi «Modifica titolo e lettera», salva con «Salva le modifiche» | L'anteprima si aggiorna; «Conferma» invierebbe quel testo | no |
| CAND-48 | /candidature | Elimina bozza | In «Gestisci la candidatura» premi «Elimina bozza» e «Sì, elimina la bozza» | La bozza sparisce, l'annuncio resta | CANC |
| CAND-49 | /candidature | Apri il CV inviato | Su una candidatura inviata premi «Apri il CV inviato» | Si apre proprio il file spedito | no |
| CAND-50 | /candidature | Esito incerto: È partita / Prepara di nuovo l'invio | Su una candidatura con esito incerto controlla e scegli | Si segna inviata o si prepara di nuovo; nulla parte da solo | no |
| CAND-51 | /candidature | Conferma di ricezione dalla posta | Ricevi nella casella di prova una risposta di conferma finta | La candidatura risulta «Confermata dalla posta» | AI-cloud |
| CAND-52 | /candidature | Da solo: cancello e Selezionatore prima dell'invio | Con «Invia senza chiedere» e solo destinatari di prova, prepara candidature finte (una debole, una con azienda preferita) | Parte solo ciò che passa i controlli; il resto si ferma con il motivo | INVIO |
| CAND-53 | /candidature | CAPTCHA o accesso richiesto durante l'invio | Con un modulo di prova che chiede la verifica, avvia l'invio | Si ferma, avvisa e lascia a te la verifica | INVIO |
| CAND-54 | /candidatura/colloquio/<id> | Colloquio: tipo, note ed esito, Aggiungi al calendario | Scegli il «Tipo di colloquio», scrivi le note, premi «Salva nella candidatura» e «Aggiungi al calendario» | Dati salvati e file .ics | no |
| CAND-55 | /candidatura/offerta/<id> | Pagina dell'offerta: Confronta con e dati dell'offerta | Apri «Valuta l'offerta», aggiungi i dati e scegli «Confronta con» | Tabella con il valore migliore in evidenza, nessun voto complessivo | no |
| CAND-56 | /candidatura/offerta/<id> | Rispetto al mercato: RAL e gruppo professionale (Eurostat) | Scrivi la RAL, premi «Salva la RAL» e scegli il «Gruppo professionale» | Confronto con gli annunci raccolti e media Eurostat con la fonte | rete |
| CAND-57 | /candidatura/offerta/<id> | Contratto o lettera d'offerta: Carica e Leggi | Carica un contratto finto e premi «Leggi il contratto» | Voci «Da guardare», «Da chiedere», «In regola»; al cloud solo pseudonimizzato o con conferma | AI-cloud |
| CAND-58 | /candidatura/offerta/<id> | Rispondi all'offerta: Accetto, Chiedo tempo, Vorrei trattare, Declino | Scegli una risposta e premi «Apri l'email pronta» | Testo pronto nel programma di posta: lo invii tu | no |
| FON-58 | /annunci › Fonti | Moduli imparati: Conferma i collegamenti | In «Moduli imparati» controlla i campi collegati dall'AI e premi «Conferma i collegamenti» | La ricetta diventa confermata | no |
| FON-59 | /annunci › Fonti | Moduli imparati: Dimentica la ricetta | Premi «Dimentica la ricetta» e conferma | La ricetta si cancella | CANC |
| IMP-02 | /collegamenti | Posta: indirizzo email, servizio, password per le app, impostazioni manuali | In Collegamenti, riquadro «Posta per le candidature», compila indirizzo, servizio e password per le app | Con «Verifica e collega» l'account si collega | no |
| IMP-03 | /collegamenti | Posta: Verifica | Premi «Verifica» sull'account collegato | Verifica l'account email | rete |
| IMP-04 | /collegamenti | Posta: Invia prova | Premi «Invia prova» (destinatario: la propria casella) | Email di prova ricevuta nella propria casella | INVIO |
| IMP-05 | /collegamenti | Posta: guida Gmail (password per app, 3 passi) | Apri la pagina e osserva «Posta: guida Gmail» | Istruzioni per Gmail | no |
| IMP-123 | /collegamenti | Posta: Scollega | Premi «Scollega» e conferma con «Sì, scollega» | Account e password tolti; candidature e risposte non passano più da lì | CANC |
| IMP-138 | /settings/candidature | Da solo: Invia senza chiedere | Con solo dati finti indica voto minimo e massimo al giorno, accendi «Invia senza chiedere», poi spegnilo | Spento di serie; non si accende senza i due valori; se manca un pezzo lo dice | INVIO |
| IMP-139 | /settings/candidature | Da solo: tetto, voto minimo, ritmo per sito, giorni per azienda, apprendimento | Compila i campi del riquadro «Da solo», anche vuoti o fuori intervallo | I valori fuori intervallo sono segnalati, i vuoti tornano di serie | no |
| IMP-140 | /settings/candidature | Da solo: Informativa privacy nelle email | Scrivi un testo in «Informativa privacy nelle email», poi svuotalo | Vuoto = testo di serie | no |
| IMP-141 | /settings/candidature | Calendario in abbonamento: Crea, Rigenera, Spegni | Premi «Crea l'indirizzo», copialo, poi «Rigenera l'indirizzo» e «Spegni» | L'indirizzo si vede una volta; il vecchio smette di funzionare | no |
| IMP-142 | /settings/candidature | Calendario: Scarica tutto in .ics | Premi «Scarica tutto in .ics» | File con colloqui, scadenze e solleciti | no |
| PROF-60 | /profilo | Storie per i colloqui: Nuova storia | Premi «Storie per i colloqui: Nuova …» | Aggiunge una storia vuota | no |
| PROF-61 | /profilo | Storie: Proponi storie (AI) | Premi con scheda finta | Storie STAR proposte da confermare | AI-cloud |
| PROF-62 | /profilo | Storia: campi titolo e parti | Cambia «Storia: campi titolo e parti»; ricarica la pagina | Resta salvato; modifica la storia | no |
| PROF-63 | /profilo | Storia: Conferma storia | Premi «Storia: Conferma storia» | Segna la storia come confermata | no |
| PROF-64 | /profilo | Storia: Elimina | Elimina una storia STAR finta | Storia cancellata | CANC |
| PROF-79 | /profilo | Banca risposte: Usa la stessa risposta (domanda simile) | Con una domanda simile a una già risposta premi «Usa la stessa risposta» | La domanda riceve la risposta confermata | no |

## G10 AI e Assistente (59 righe)

| id | pagina | elemento | passi | atteso | esterno |
|---|---|---|---|---|---|
| AI-05 | pannello Assistente | Assistente: Chiedi qualcosa… + Invia | Scrivi una domanda sui tuoi annunci finti | Risposta in streaming con strumenti di sola lettura | AI-cloud |
| AI-06 | pannello Assistente | Assistente: Nuova conversazione | Premi «Assistente: Nuova conversazione» | Apre una nuova chat | no |
| AI-07 | pannello Assistente | Assistente: proposte dell'assistente (conferma azione) | Chiedi di candidarti a annuncio finto; conferma proposta | Dopo il tuo clic prepara l'anteprima (avviso «Anteprima pronta» con «Apri»); l'invio parte solo da «Conferma» in Candidature | INVIO |
| AI-08 | pannello Assistente | Assistente: Sviluppo (interruttore, solo modalità sviluppatore) | Premi «Assistente: Sviluppo» | Alterna chat e modifiche all'app | no |
| AI-09 | /settings/ai | Verifica chiave: avviso su provider sbagliato | Incolla una chiave Anthropic nel provider sbagliato | Avviso «Sembra una chiave Anthropic»; modelli con icone | rete |
| AI-10 | /settings/ai | Provider locali Ollama e LM Studio | Collega Ollama, verifica e assegna a un ruolo | Il ruolo risponde in locale, «gratis, sul PC» | AI |
| AI-11 | /settings/ai | Abbonamento Claude via riga di comando | Collega l'abbonamento Claude e prova un ruolo | Il ruolo risponde tramite claude da riga di comando | AI-cloud |
| AI-12 | /settings/ai | Abbonamento ChatGPT (Codex CLI) e Gemini CLI | Cerca il collegamento con Codex o Gemini da riga di comando | Provider via CLI selezionabile e funzionante | no |
| AI-13 | /settings/ai | Livello di qualità: Economico / Bilanciato / Massima qualità | Scegli un'altra voce in «Livello di qualità: Economico / …» | Scelta salvata; imposta il livello dei modelli | no |
| AI-14 | /settings/ai | Tutti al consigliato | Premi «Tutti al consigliato» | Riporta tutti i ruoli al consigliato | no |
| AI-15 | /settings/ai | Ruolo: Chiave per «ruolo» | Scegli un'altra voce in «Ruolo: Chiave per «ruolo»» | Scelta salvata; sceglie la chiave per il ruolo | no |
| AI-16 | /settings/ai | Ruolo: Scegli il modello | Cambia «Ruolo: Scegli il modello»; ricarica la pagina | Resta salvato; sceglie il modello | no |
| AI-17 | /settings/ai | Ruolo: Torna al consigliato | Premi «Ruolo: Torna al consigliato» | Riporta il ruolo al consigliato | no |
| AI-18 | /settings/ai | Qualità minima per ruolo e modelli «non valutato» | Cerca in Ruoli la qualità minima e i voti dei modelli | Soglia per ruolo e modelli senza voto segnalati | no |
| AI-19 | /settings/ai | Ruolo: Se il modello non risponde (Usa il consigliato / Solo modelli locali / Fermati e avvisami) | Scegli un'altra voce in «Ruolo: Se il modello non …» | Scelta salvata; comportamento di riserva | no |
| AI-20 | /settings/ai | Fallback al modello successivo con notifica | Rendi irraggiungibile il primo modello e lancia un ruolo | Parte il modello successivo e arriva la notifica | AI-cloud |
| AI-21 | /settings/ai | Avanzate: nomi tecnici dei ruoli | Apri la pagina e osserva «Avanzate: nomi tecnici dei ruoli» | Mostra i ruoli tecnici | no |
| AI-22 | /settings/ai | Configurazione: menu + Nuova / Rinomina / Elimina / Annulla | Premi «Configurazione: menu + Nuova / …» | Salva set di scelte dei ruoli | no |
| AI-23 | /settings/ai | Configurazione: attiva | Scegli un'altra voce in «Configurazione: attiva» | Scelta salvata; applica una configurazione | no |
| AI-24 | /settings/ai | Con quale AI leggere foto e siti: Salva la scelta | Premi «Con quale AI leggere foto …» | Sceglie l'AI per foto e siti | no |
| AI-25 | /settings/ai | Stima dei costi (etichetta costo AI) | Apri la pagina e osserva «Stima dei costi» | Mostra costo stimato prima di usare l'AI | no |
| AI-26 | /settings/ai | Tetto mensile di «Cerca con il sistema» (€) | Cambia «Tetto mensile di «Cerca con …»; ricarica la pagina | Resta salvato; limite di spesa | no |
| AI-27 | /settings/ai | Tetto mensile dell'AI automatica (€) | Cambia «Tetto mensile dell'AI automatica»; ricarica la pagina | Resta salvato; limite di spesa AI automatica | no |
| AI-28 | /settings/ai | Budget mensile e consumo per collegamento | Imposta un tetto basso e usa l'AI | Consumo aggiornato; oltre il tetto il modello è saltato | AI-cloud |
| AI-29 | Monitor | Risparmio token: risposta in cache | Ripeti la stessa richiesta due volte | La seconda volta non consuma token | AI-cloud |
| AI-30 | tutta l'app | Pseudonimizzazione prima del cloud | Con dati finti e AI cloud, ispeziona il testo inviato | Nomi, CF, IBAN, email e telefoni sostituiti da segnaposto | AI-cloud |
| AI-31 | /settings/ai | Modello locale: Scarica il modello | Premi «Modello locale: Scarica il modello» | Scarica il modello di affinità (model2vec) | rete |
| AI-32 | /settings/ai | Modello locale per leggere gli annunci (NuExtract): guida | Apri la pagina e osserva «Modello locale per leggere gli …» | Istruzioni Ollama (nessun download dall'app) | no |
| AI-33 | API | Collegamento AI: crea (API) | Chiama l'endpoint con chiave finta | Collegamento creato; chiave nella cassaforte | no |
| AI-34 | API | Collegamento AI: verifica (API) | Chiama la verifica su un collegamento di prova | Esito e modelli; evento di verifica nel Monitor | rete |
| AI-35 | API | Collegamento AI: cancella (API) | Cancella un collegamento di prova | Collegamento e chiave rimossi | CANC |
| AI-36 | API | Cancella una conversazione dell'assistente | Cancella una conversazione di prova | Conversazione e messaggi spariti | CANC |
| AI-37 | API | Segnalazioni dell'utente (feedback) | Apri l'elenco dopo una segnalazione di prova | La segnalazione è elencata | no |
| AI-38 | ruolo analista_documenti | Ruolo analista_documenti | Carica un documento finto e guarda il tipo | Tipo riconosciuto e dati estratti come proposte | AI-cloud |
| AI-39 | ruolo lettore_foto | Ruolo lettore_foto | Carica una foto finta di documento illeggibile | Testo letto; immagine al cloud solo con conferma | AI-cloud |
| AI-40 | ruolo cacciatore | Ruolo cacciatore | Aggiungi un sito finto senza ricetta | Decide se è un elenco di annunci | AI-cloud |
| AI-41 | ruolo estrattore | Ruolo estrattore (NuExtract locale) | Con NuExtract in Ollama leggi una pagina senza dati strutturati | Annunci estratti dal testo della pagina | AI |
| AI-42 | ruolo revisore | Ruolo revisore | Metti un buco di 4 mesi nella scheda finta | Osservazione su buco o competenza mancante | AI-cloud |
| AI-43 | ruolo smistatore | Ruolo smistatore | Con risposta ambigua nella casella di prova attendi | Risposta classificata, stato candidatura aggiornato | AI-cloud |
| AI-44 | ruolo valutatore | Ruoli valutatore e valutatore_lotto | Dopo una ricerca guarda i punteggi dei nuovi annunci | Punteggi 0-100 con motivi, in lotti da 10 | AI-cloud |
| IMP-06 | pannello Assistente | Modifiche all'app: Cosa vuoi cambiare? + Chiedi la modifica | Con modalità sviluppatore accesa chiedi una modifica banale | Un agente prepara la modifica in una copia, con diff | AI-cloud |
| IMP-07 | pannello Assistente | Modifica: Scarta | Scarta una modifica all'app non applicata | Copia di lavoro cancellata | CANC |
| IMP-08 | pannello Assistente | Modifica: dettagli (Cosa ha fatto l'agente) | Apri la pagina e osserva «Modifica: dettagli» | Mostra il lavoro dell'agente | no |
| IMP-09 | /settings/sistema | Chiavi AI: Aggiungi chiave | In Impostazioni › Manutenzione e aggiornamenti, riquadro «Chiavi API», premi «Aggiungi chiave» | Apre il modulo chiave | no |
| IMP-10 | /settings/sistema | Nuova chiave: Servizio (ricerca), campi, Indirizzo, Nome | Scegli un servizio e compila i campi con dati finti | Il modulo mostra i campi giusti per quel servizio | no |
| IMP-11 | /settings/sistema | Nuova chiave: Verifica | Premi «Nuova chiave: Verifica» | Prova la chiave presso il servizio | rete |
| IMP-12 | /settings/sistema | Nuova chiave: Salva | Premi «Nuova chiave: Salva» | Salva la chiave nella cassaforte | no |
| IMP-124 | /settings/ai | Chiavi AI: riepilogo e Gestisci chiavi | In Intelligenza artificiale guarda «Chiavi AI» e premi «Gestisci chiavi» | Riepilogo con saldo e uso; si arriva alla gestione delle chiavi | no |
| IMP-125 | /settings/ai | Spesa AI di questo mese (per provider) | Guarda «Spesa» in Intelligenza artificiale, il Pannello e la barra in basso | Cifre coerenti tra loro | no |
| IMP-13 | /settings/sistema | Chiave: Verifica di nuovo | Premi «Chiave: Verifica di nuovo» | Rifà la verifica e i modelli offerti | rete |
| IMP-14 | /settings/sistema | Chiave: Credito caricato (€) + Ho ricaricato | Cambia «Chiave: Credito caricato + Ho …»; ricarica la pagina | Resta salvato; registra il credito | no |
| IMP-15 | /settings/sistema | Chiave: Nome | Cambia «Chiave: Nome»; ricarica la pagina | Resta salvato; rinomina la chiave | no |
| IMP-16 | /settings/sistema | Chiave: Usa per prima | Premi «Chiave: Usa per prima» | La mette come prima scelta | no |
| IMP-17 | /settings/sistema | Chiave: Apri la console | Premi «Chiave: Apri la console» | Apre la console del provider | rete |
| IMP-18 | /settings/sistema | Chiave: Elimina / Eliminare la chiave? Elimina / Annulla | Elimina una chiave di prova e conferma | Chiave tolta dalla cassaforte dopo conferma | CANC |
| IMP-19 | /settings/sistema | Chiave: espandi riga | Premi «Chiave: espandi riga» | Mostra i dettagli e i modelli | no |
| IMP-20 | /settings/avanzate | Modalità sviluppatore | Attiva e disattiva «Modalità sviluppatore»; ricarica | Lo stato resta; abilita le modifiche all'app dall'assistente | no |
| NAV-40 | palette (Ctrl K) | Palette: Apri l'assistente | Premi «Palette: Apri l'assistente» | Apre il pannello Assistente | no |
| NAV-41 | tutte le pagine | Assistente (bottone in alto) | Premi il pulsante dell'assistente nella testata | Apre/chiude il pannello Assistente | no |

## G11 Connettori, plugin e MCP (43 righe)

| id | pagina | elemento | passi | atteso | esterno |
|---|---|---|---|---|---|
| CON-01 | /collegamenti | Scheda Collegati e aggiungi | Apri la pagina e osserva «Scheda Collegati e aggiungi» | Gestisce connettori e plugin | no |
| CON-02 | /collegamenti | Scheda Usa (strumenti AI) | Apri la pagina e osserva «Scheda Usa» | Usa i connettori collegati | no |
| CON-03 | /collegamenti | Aggiungi connettore (campo con libreria) | Compila «Aggiungi connettore» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| CON-04 | /collegamenti | Connettore: form personalizzato (Nome, Tipo, indirizzo/comando) + crea | Cambia «Connettore: form personalizzato + crea»; ricarica la pagina | Resta salvato; crea un connettore remoto o locale | rete |
| CON-05 | /collegamenti | Connettore dalla libreria: campi + Verifica/Salva | Cambia «Connettore dalla libreria: campi + …»; ricarica la pagina | Resta salvato; verifica e salva le credenziali | rete |
| CON-06 | /collegamenti | Connettore: Attivo (interruttore) | Attiva e disattiva «Connettore: Attivo»; ricarica | Lo stato resta; attiva/disattiva il connettore | no |
| CON-07 | /collegamenti | Connettore: Verifica | Premi «Connettore: Verifica» | Verifica il collegamento | rete |
| CON-08 | /collegamenti | Connettore: Rimuovi | Rimuovi un connettore di prova | Connettore e token spariti | CANC |
| CON-09 | /collegamenti | Installa plugin (.zip) | Carica un file finto con «Installa plugin» | Installa un plugin da file | no |
| CON-10 | /collegamenti | Aggiorna se è già installato | Attiva e disattiva «Aggiorna se è già installato»; ricarica | Lo stato resta; sostituisce un plugin esistente | no |
| CON-11 | /collegamenti | Libreria dei plugin (scelta + installa) | Cambia «Libreria dei plugin»; ricarica la pagina | Resta salvato; installa un plugin dalla libreria | rete |
| CON-12 | /collegamenti | Plugin: Attivo (interruttore) | Attiva e disattiva «Plugin: Attivo»; ricarica | Lo stato resta; attiva/disattiva il plugin | no |
| CON-13 | /collegamenti | Plugin: Rimuovi | Rimuovi un plugin di prova (admin) | Plugin, cartella e riga cancellati | CANC |
| CON-14 | /collegamenti | Usa: Collega (connettore) | Premi «Usa: Collega» | Collega un connettore proposto | rete |
| CON-15 | /collegamenti | Usa: L'assistente può usarlo senza chiedere | Attiva e disattiva «Usa: L'assistente può usarlo senza …»; ricarica | Lo stato resta; fida lo strumento senza conferma | no |
| CON-16 | /collegamenti | Usa: Esegui strumento (campi + pulsante) | Premi «Usa: Esegui strumento» | Chiama uno strumento del connettore | rete |
| CON-17 | /collegamenti | Usa: Esegui comando plugin | Esegui un comando del plugin di prova | Risposta del ruolo AI del plugin; nessun codice eseguito | AI-cloud |
| CON-18 | /collegamenti | Strumento con effetti dall'Assistente chiede conferma | Chiedi all'Assistente di usare uno strumento con effetti | Proposta con conferma; senza clic nulla parte | rete |
| CON-19 | /collegamenti | Cerca con il sistema (catalogo) | Cerca una voce nuova nel catalogo | Proposte dal web da accettare o scartare | AI-cloud |
| CON-20 | /collegamenti | Proposta catalogo: Aggiungi alla mia libreria | Premi «Proposta catalogo: Aggiungi alla mia …» | Accetta la voce trovata | no |
| CON-21 | /collegamenti | Proposta catalogo: Scarta | Premi «Proposta catalogo: Scarta» | Scarta la voce trovata | no |
| CON-22 | /collegamenti | Proposta catalogo: Usa questo nome | Premi «Proposta catalogo: Usa questo nome» | Usa il nome proposto | no |
| CON-23 | /collegamenti | Catalogo (selezione): Cerca… / Riprova / Mostra tutto / Rimuovi voce | Cerca, scegli e rimuovi una voce in un catalogo | Voci filtrate, scelte e rimosse correttamente | no |
| CON-24 | /collegamenti | SearchJob in Claude Desktop: Copia | Premi «SearchJob in Claude Desktop: Copia» | Copia la configurazione MCP | no |
| CON-25 | Claude Desktop (server MCP) | Strumento MCP profili | Da Claude Desktop chiama «profili» | Elenco profili pseudonimizzato | no |
| CON-26 | Claude Desktop (server MCP) | Strumento MCP cerca_annunci | Da Claude Desktop chiama «cerca_annunci» | Annunci trovati, dati pseudonimizzati | no |
| CON-27 | Claude Desktop (server MCP) | Strumento MCP leggi_annuncio | Da Claude Desktop chiama «leggi_annuncio» | Dettaglio dell'annuncio chiesto | no |
| CON-28 | Claude Desktop (server MCP) | Strumento MCP candidature | Da Claude Desktop chiama «candidature» | Elenco candidature con stato | no |
| CON-29 | Claude Desktop (server MCP) | Strumento MCP leggi_candidatura | Da Claude Desktop chiama «leggi_candidatura» | Dettaglio della candidatura chiesta | no |
| CON-30 | Claude Desktop (server MCP) | Strumento MCP aziende | Da Claude Desktop chiama «aziende» | Aziende trovate | no |
| CON-31 | Claude Desktop (server MCP) | Strumento MCP contatti | Da Claude Desktop chiama «contatti» | Contatti pseudonimizzati | no |
| CON-32 | Claude Desktop (server MCP) | Strumento MCP appunti | Da Claude Desktop chiama «appunti» | Appunti letti solo con conferma esplicita | no |
| CON-33 | Claude Desktop (server MCP) | Strumento MCP stato_importazione | Da Claude Desktop chiama «stato_importazione» | Stato dell'importazione di un annuncio | no |
| CON-34 | Claude Desktop (server MCP) | Strumento MCP aggiungi_annuncio | Da Claude Desktop chiama «aggiungi_annuncio» su dati finti | Annuncio aggiunto e valutato | AI-cloud |
| CON-35 | Claude Desktop (server MCP) | Strumento MCP salva_annuncio | Da Claude Desktop chiama «salva_annuncio» su dati finti | Annuncio segnato come salvato | no |
| CON-36 | Claude Desktop (server MCP) | Strumento MCP scarta_annuncio | Da Claude Desktop chiama «scarta_annuncio» su dati finti | Annuncio scartato | no |
| CON-37 | Claude Desktop (server MCP) | Strumento MCP prepara_lettera | Da Claude Desktop chiama «prepara_lettera» su dati finti | Lettera preparata, non inviata | AI-cloud |
| CON-38 | Claude Desktop (server MCP) | Strumento MCP prepara_cv | Da Claude Desktop chiama «prepara_cv» su dati finti | CV preparato, non inviato | AI-cloud |
| CON-39 | Claude Desktop (server MCP) | Strumento MCP prepara_sollecito | Da Claude Desktop chiama «prepara_sollecito» su dati finti | Bozza di sollecito preparata, non inviata | AI-cloud |
| CON-40 | Claude Desktop (server MCP) | Strumento MCP invia_candidatura | Da Claude Desktop, destinatario di prova: chiama senza e con codice | Prima chiamata: riepilogo e codice; email solo con conferma e codice; un modulo in «manuale» resta in anteprima per «Conferma» in SearchJob | INVIO |
| CON-41 | Claude Desktop (server MCP) | Strumento MCP invia_sollecito | Da Claude Desktop, destinatario di prova: chiama senza e con codice | Prima chiamata: riepilogo e codice; invio solo con conferma | INVIO |
| IMP-21 | terminale | Comando python -m searchjob mcp | Avvia il comando con la cassaforte apribile | Server MCP su stdio, pronto per Claude Desktop | no |
| IMP-22 | terminale | Comando python -m searchjob con argomento sconosciuto | Lancia il comando con un argomento qualsiasi | Mostra l'uso ed esce con codice 2 | no |

## G12 Organizzazione (67 righe)

| id | pagina | elemento | passi | atteso | esterno |
|---|---|---|---|---|---|
| CAND-37 | /statistiche | Risultati: intestazioni ordinabili (Gruppo, Tempo medio, ...) | Premi «Risultati: intestazioni ordinabili» | Ordina la tabella per colonna | no |
| CAND-38 | /statistiche | Risultati: Raggruppa per | Scegli un'altra voce in «Risultati: Raggruppa per» | Scelta applicata; cambia il raggruppamento | no |
| CAND-39 | /statistiche | Risultati: Proposte - Applica | Premi «Risultati: Proposte - Applica» | Applica un suggerimento | no |
| CAND-40 | /statistiche | Risultati: Proposte - Ignora | Premi «Risultati: Proposte - Ignora» | Ignora un suggerimento | no |
| CAND-41 | /statistiche | Risultati: Proposte - Annulla | Premi «Risultati: Proposte - Annulla» | Annulla un suggerimento applicato | no |
| DASH-01 | / | Periodo: 7 giorni / 30 giorni / 90 giorni / Tutto | Premi «Periodo: 7 giorni / 30 …» | Cambia il periodo dei dati | no |
| DASH-02 | / | Aggiungi in Impostazioni | Premi «Aggiungi in Impostazioni» | Porta alle impostazioni per aggiungere una chiave/servizio | no |
| DASH-03 | / | Avvia la prima ricerca | Premi «Avvia la prima ricerca» | Porta a /annunci (stato vuoto) | no |
| DASH-04 | / | Attività in corso: Avvia una ricerca | Premi «Attività in corso: Avvia una …» | Porta a /annunci | no |
| DASH-05 | / | Imbuto: Risultati | Premi «Imbuto: Risultati» | Porta a /risultati | no |
| DASH-06 | / | Mansioni: Solo pertinenti | Attiva e disattiva «Mansioni: Solo pertinenti»; ricarica | Lo stato resta; filtra le mansioni pertinenti | no |
| DASH-07 | / | Mansioni: voce (link) | Premi «Mansioni: voce» | Apre Annunci filtrati per mansione | no |
| DASH-08 | / | Da fare oggi (elenco) | Apri la pagina e osserva «Da fare oggi» | Attività del giorno con link alle pagine | no |
| DASH-09 | / | Annunci in scadenza in «Da fare oggi» | Salva un annuncio con scadenza vicina | Compare in «Da fare oggi» col preavviso impostato | no |
| DASH-10 | / | Migliori annunci nuovi: annuncio | Premi «Migliori annunci nuovi: annuncio» | Apre l'annuncio in Annunci | no |
| DASH-11 | / | Nuovi annunci migliori: Candidati | Nel Pannello premi «Candidati» su un annuncio finto | Prepara solo la bozza: nessuna email parte | AI-cloud |
| DASH-12 | / | Migliori annunci nuovi: Avvia la ricerca | Premi «Migliori annunci nuovi: Avvia la …» | Porta a /annunci | no |
| DASH-13 | / | Andamento (grafico) | Apri la pagina e osserva «Andamento» | Trend annunci, pertinenti, candidature | no |
| DASH-14 | / | Errori: espandi | Premi «Errori: espandi» | Mostra gli errori recenti | no |
| DASH-15 | / | Errori: Tutti gli errori | Premi «Errori: Tutti gli errori» | Porta ad Admin, linguetta degli errori | no |
| DASH-16 | / | Totali con confronto al periodo precedente | Apri la pagina e osserva «Totali con confronto al periodo …» | Mostra i totali | no |
| DASH-17 | / | Agenda e Prossimo impegno | Con un colloquio finto in agenda guarda il Pannello e premi «Prepara il colloquio» | Impegni dei prossimi 30 giorni, con collegamenti | no |
| DASH-18 | /statistiche | Risultati: Voti degli annunci | Apri «Statistiche», linguetta «Risultati» | Distribuzione dei voti; senza dati un messaggio chiaro | no |
| DASH-19 | /statistiche | Andamento: ultimi 14 giorni, tabelle e consigli | Apri la linguetta «Andamento» | Imbuto, per fonte/canale/voto, ferme, costo AI; senza dati lo dice | no |
| DASH-20 | /statistiche | Andamento: Riscrivi con l'AI | Premi «Riscrivi con l'AI» sui consigli | Testo riscritto, o resta quello di SearchJob se l'AI manca | AI-cloud |
| NAV-42 | palette (Ctrl K) | Palette: Registro delle attività di ricerca | Premi «Palette: Registro delle attività di …» | Apre Obblighi sul registro | no |
| NAV-43 | palette (Ctrl K) | Palette: Apri gli appunti | Premi «Palette: Apri gli appunti» | Apre il pannello Appunti | no |
| NAV-44 | tutte le pagine | Appunti (bottone in alto) | Premi «Appunti» | Apre/chiude il pannello Appunti | no |
| NAV-45 | tutte le pagine | Avvisi (testata) | Premi «Avvisi» nella testata | Si apre il pannello con «Da fare tu» e «Notizie» | no |
| NAV-46 | tutte le pagine | Avvisi: segna una notizia come letta | In «Avvisi», sezione «Notizie», apri una notizia non letta | Segna letta e apre la pagina collegata | no |
| NAV-47 | tutte le pagine | Avvisi: Segna tutte lette | In «Avvisi» premi «Segna tutte lette» | Nessuna notizia resta non letta | no |
| NAV-56 | tutte le pagine | Le mie azioni di oggi (barra di stato) e Annulla | Salva o scarta un annuncio, premi «Le mie azioni di oggi» e poi «Annulla» | L'azione compare nell'elenco e si annulla | no |
| NAV-58 | palette (Ctrl K) | Palette: Le mie azioni, Avvisi, Attività | Con Ctrl K scegli «Le mie azioni di oggi», poi «Avvisi: da fare e notizie», poi «Attività in corso e finite» | Ogni comando apre il suo pannello | no |
| ORG-01 | /profilo | Corsi gratuiti: Cerca corsi | Da «Competenze richieste» o «Suggerimenti» premi «Corsi», poi «Cerca corsi» | Cerca corsi gratuiti/finanziati online | rete |
| ORG-02 | /profilo | Corsi: Riassumi con l'AI | Premi su un corso trovato | Riassunto della pagina del corso | AI-cloud |
| ORG-03 | /profilo | Corsi: Segna come seguito | Premi «Segna come seguito» su un corso | Registra il corso come seguito | no |
| ORG-04 | /profilo | Corsi: link alla pagina | Premi «Corsi: link alla pagina» | Apre il sito del corso | rete |
| ORG-05 | /profilo | Ruoli vicini: Aggiungi alla ricerca | Premi «Aggiungi alla ricerca» | Aggiunge un ruolo simile alle preferenze | no |
| ORG-06 | /profilo | Ruoli vicini (elenco) | Apri la pagina e osserva «Ruoli vicini» | Mostra ruoli affini (ESCO) | no |
| ORG-07 | /profilo | Ruoli vicini: link ESCO | Premi «Ruoli vicini: link ESCO» | Apre il sito europeo ESCO | rete |
| ORG-08 | /profilo | Revisione profilo LinkedIn: tre campi + Proponi versioni | In «Revisione del profilo LinkedIn» compila i tre campi e premi «Proponi versioni» | Titolo, Informazioni e competenze proposti | AI-cloud |
| ORG-09 | /profilo | Revisione LinkedIn: Copia | Premi «Revisione LinkedIn: Copia» | Copia il testo proposto | no |
| ORG-10 | /annunci | Dagli appunti (annuncio): Apri negli appunti | Premi «Dagli appunti: Apri negli appunti» | Apre gli Appunti sul collegamento | no |
| ORG-11 | /annunci | Dagli appunti: Elimina collegamento | Elimina un collegamento di appunto | Sparisce solo il collegamento; l'appunto resta | CANC |
| ORG-12 | /obblighi | Sostegni attivi: NASpI / ADI (interruttori + data domanda) | Attiva e disattiva «Sostegni attivi: NASpI / ADI»; ricarica | Lo stato resta; attiva i sostegni e la data | no |
| ORG-13 | /obblighi | Supporto Formazione e Lavoro: interruttore + data ultima conferma SIISL | Attiva e disattiva «Supporto Formazione e Lavoro: interruttore …»; ricarica | Lo stato resta; promemoria della conferma SFL | no |
| ORG-14 | /obblighi | Prossima scadenza | Apri la pagina e osserva «Prossima scadenza» | Mostra la prossima scadenza | no |
| ORG-15 | /obblighi | Calendario: segna fatto / annulla | Premi «Calendario: segna fatto / annulla» | Segna un obbligo come fatto | no |
| ORG-16 | /obblighi | Calendario: link alla fonte | Premi «Calendario: link alla fonte» | Apre la fonte ufficiale | rete |
| ORG-17 | /obblighi | Convocazioni: Data e ora / Luogo / Nota + Aggiungi convocazione | Cambia «Convocazioni: Data e ora / …»; ricarica la pagina | Resta salvato; registra una convocazione | no |
| ORG-18 | /obblighi | Convocazioni: segna fatta | Premi «Convocazioni: segna fatta» | Segna la convocazione come fatta | no |
| ORG-19 | /obblighi | Servizi per te (link a servizi pubblici) | Premi «Servizi per te» | Apre i servizi pubblici | rete |
| ORG-20 | /obblighi | Avvisi utili (link) | Premi «Avvisi utili» | Apre gli avvisi | rete |
| ORG-21 | /obblighi | Registro delle attività di ricerca: Periodo | Scegli un'altra voce in «Registro delle attività di ricerca: …» | Scelta applicata; ultimo mese / 3 mesi / anno | no |
| ORG-22 | /obblighi | Registro: Mostra anche gli annunci salvati | Attiva e disattiva «Registro: Mostra anche gli annunci …»; ricarica | Lo stato resta; include i salvati | no |
| ORG-23 | /obblighi | Registro: Scarica PDF | Premi «Registro: Scarica PDF» | Scarica il registro in PDF | no |
| ORG-24 | /obblighi | Registro: Scarica CSV | Premi «Registro: Scarica CSV» | Scarica il registro in CSV | no |
| ORG-25 | pannello Appunti | Appunti: editor (Grassetto, Lista di controllo) | Cambia «Appunti: editor»; ricarica la pagina | Resta salvato; scrive appunti con salvataggio automatico | no |
| ORG-26 | pannello Appunti | Appunti: Collega a… | Premi «Appunti: Collega a…» | Apre la ricerca per collegare appunti | no |
| ORG-27 | pannello Appunti | Collega a…: Cerca annuncio, candidatura o contatto | Cambia «Collega a…: Cerca annuncio, candidatura …»; ricarica la pagina | Resta salvato; crea un collegamento | no |
| ORG-28 | pannello Appunti | Appunti: Cronologia | Premi «Appunti: Cronologia» | Apre le versioni precedenti | no |
| ORG-29 | pannello Appunti | Cronologia: Ripristina | Premi «Cronologia: Ripristina» | Ripristina una versione | no |
| ORG-30 | pannello Appunti | Appunti: Testo non salvato - Copia / Chiudi | Premi «Appunti: Testo non salvato - …» | Recupera il testo in conflitto | no |
| ORG-31 | pannello Appunti | Appunti: Riprova | Premi «Appunti: Riprova» | Ricarica gli appunti | no |
| ORG-32 | pannello Appunti | Appunti: Chiudi appunti | Premi «Appunti: Chiudi appunti» | Chiude il pannello | no |
| ORG-33 | /profilo | Corsi per te: Proponi corsi | In «Corsi per te» premi «Proponi corsi» | Corsi per le competenze mancanti; alla ricerca web vanno solo competenza e regione | rete |
| ORG-34 | /profilo | Preferenze dei corsi: solo gratuiti, spesa massima, ogni settimana | Cambia le «Preferenze dei corsi», anche con spesa vuota | Valori salvati | no |

## G13 Impostazioni (102 righe)

| id | pagina | elemento | passi | atteso | esterno |
|---|---|---|---|---|---|
| IMP-100 | /settings/avanzate | Utenti: rimando ad Admin | In Avanzate premi il link ad «Admin» nel riquadro «Utenti» | Apre Admin, linguetta Utenti | no |
| IMP-101 | /settings/avanzate | Avanzate (sezione apribile nei gruppi) | Apri la pagina e osserva «Avanzate» | Mostra campi avanzati | no |
| IMP-102 | /settings | Posta e connettori in Collegamenti (vecchi indirizzi) | Apri il vecchio indirizzo /settings/connettori | Porta a Collegamenti, mai a una pagina vuota | no |
| IMP-103 | /admin | Aggiungi utente (apri) | Premi «Aggiungi utente» | Apre il modulo | no |
| IMP-104 | /admin | Aggiungi utente: Email, Nome, Password, Conferma, Amministratore, Attivo + Salva | Solo multiutente: crea utente con email finta | Utente creato; email di benvenuto se SMTP configurato | INVIO |
| IMP-105 | /admin | Utenti: pulsanti Modifica ed Elimina sulla riga | In Admin › Utenti guarda i pulsanti «Modifica» ed «Elimina» di un utente finto | Ognuno apre la sua azione sulla riga | no |
| IMP-106 | /admin | Modifica utente (in riga, si salva da solo) | Premi «Modifica», cambia il nome, esci dal campo e premi «Fine» | Si salva da solo, con Annulla | no |
| IMP-107 | /admin | Tabella utenti (Nome, Email, Ruolo, Stato) | Apri la pagina e osserva «Tabella utenti» | Elenco utenti | no |
| IMP-108 | /componenti | Catalogo dei componenti grafici (pulsanti, campi, schede, conteggio) | Apri la pagina e osserva «Catalogo dei componenti grafici» | Vetrina dei componenti, nessun effetto sui dati | no |
| IMP-109 | /componenti | Componenti: Aumenta contatore (CountUp) | Premi «Componenti: Aumenta contatore» | Prova dell'animazione numerica | no |
| IMP-126 | /settings | Menu sezioni: Valutazione degli annunci | Premi «Valutazione degli annunci» | Apre soglia, criteri, pesi e segnali di affidabilità | no |
| IMP-127 | /settings | Menu sezioni: Registro delle modifiche | Premi «Registro delle modifiche» | Apre l'elenco delle impostazioni cambiate | no |
| IMP-128 | /settings/valutazione | Criteri e pesi (Non conta, Poco, Conta, Molto) | In «Criteri e pesi» cambia «Quanto conta per te» di un criterio | Si salva da solo e il punteggio dei nuovi giri ne tiene conto | no |
| IMP-129 | /settings/valutazione | Soglia come voto: Avvisami per gli annunci con voto da | Cambia «Avvisami per gli annunci con voto da» e premi «Vedi gli annunci sopra la soglia» | Stesso valore di Preferenze; il link filtra gli annunci | no |
| IMP-130 | /settings/registro | Registro delle modifiche: Annulla | Cambia un'impostazione, apri il registro e premi «Annulla» | Il valore torna quello di prima | no |
| IMP-131 | /settings/registro | Esporta le impostazioni | Premi «Esporta le impostazioni» | File senza chiavi né dati personali | no |
| IMP-132 | /settings/registro | Importa le impostazioni | Premi «Importa le impostazioni» con il file esportato | Mostra i cambi; si applicano solo con la conferma o si lasciano stare | no |
| IMP-133 | /settings/generale | Formato delle date | Cambia «Formato delle date» e apri una pagina con date | Le date usano il formato scelto | no |
| IMP-134 | /settings/generale | Dimensione del testo | Scegli Grande, poi Molto grande | Il testo dell'app cresce e resta leggibile | no |
| IMP-135 | /settings/generale | Chiedi prima di chiudere | Attiva «Chiedi prima di chiudere» e chiudi la scheda | Il browser chiede conferma | no |
| IMP-136 | /settings/sicurezza | Cosa esce dal PC: registro degli invii al cloud | Dopo una chiamata AI cloud apri «Cosa esce dal PC» | Riga con quando, a chi, cosa e dati sostituiti, senza il testo | no |
| IMP-143 | /settings/ricerca | Pausa tra le richieste e pause per singoli siti | Cambia la pausa comune e aggiungi un sito con la sua pausa, poi toglilo | Valori salvati; si possono togliere | no |
| IMP-144 | /settings/ricerca | Quando una fonte non risponde: avvisami e spegni dopo N errori | Compila i due campi, anche vuoti | Vuoto o 0 = mai | no |
| IMP-145 | /settings/notifiche | Notifiche di sistema e del browser per evento | Accendi le colonne «Sistema» e «Browser» e premi «Attiva le notifiche del browser» | Il browser chiede il permesso; con «In app» spento tacciono tutti | no |
| IMP-23 | tutte le pagine | Banner aggiornamento: Vedi le novità e aggiorna | Premi «Banner aggiornamento: Vedi le novità …» | Porta a Impostazioni per aggiornare | no |
| IMP-24 | tutte le pagine | Banner aggiornamento fallito: Chiudi | Premi «Banner aggiornamento fallito: Chiudi» | Nasconde l'errore di aggiornamento | no |
| IMP-25 | /settings | Cerca nelle impostazioni | Compila «Cerca nelle impostazioni» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| IMP-26 | /settings | Menu sezioni: Generale | Premi «Menu sezioni: Generale» | Apre /settings/generale | no |
| IMP-27 | /settings | Menu sezioni: Sicurezza e privacy | Premi «Sicurezza e privacy» | Apre /settings/sicurezza | no |
| IMP-28 | /settings | Menu sezioni: Intelligenza artificiale | Premi «Menu sezioni: Intelligenza artificiale» | Apre /settings/ai | no |
| IMP-29 | /settings | Menu sezioni: Manutenzione e aggiornamenti | Premi «Manutenzione e aggiornamenti» | Apre /settings/sistema | no |
| IMP-30 | /settings | Menu sezioni: Fonti di ricerca | Premi «Fonti di ricerca» | Apre /settings/ricerca | no |
| IMP-31 | /settings | Menu sezioni: Candidature | Premi «Menu sezioni: Candidature» | Apre /settings/candidature | no |
| IMP-32 | /settings | Menu sezioni: Connettori e plugin | Premi «Menu sezioni: Connettori e plugin» | Apre /settings/connettori | no |
| IMP-33 | /settings | Menu sezioni: Notifiche | Premi «Menu sezioni: Notifiche» | Apre /settings/notifiche | no |
| IMP-34 | /settings | Menu sezioni: Avanzate | Premi «Menu sezioni: Avanzate» | Apre /settings/avanzate | no |
| IMP-35 | /settings | Torna alle impostazioni (mobile) | Premi «Torna alle impostazioni» | Torna all'elenco sezioni | no |
| IMP-36 | /settings/generale | Mostra dettagli tecnici | Attiva e disattiva «Mostra dettagli tecnici»; ricarica | Lo stato resta; mostra token, scheda Sviluppo, stato sistema | no |
| IMP-37 | /settings/generale | Scorciatoie da un solo tasto (interruttore) | Spegni «Scorciatoie da un solo tasto» e premi g poi a | Le scorciatoie a un tasto non scattano; Ctrl K ed Esc restano | no |
| IMP-38 | /settings/generale | Lingua (Italiano) | Apri la pagina e osserva «Lingua» | Solo italiano per ora | no |
| IMP-39 | /settings/generale | Cartella dei dati (Impostazioni Generale) | Cerca in Generale la cartella dei dati | Percorso della cartella dati mostrato o scelto | no |
| IMP-40 | /settings/generale | Dati dei documenti nel profilo da soli | Attiva e disattiva «Dati dei documenti nel profilo …»; ricarica | Lo stato resta; accetta in automatico i dati dei documenti | no |
| IMP-41 | /settings/sicurezza | Nome ed email (account): Modifica / Salva / Annulla | Cambia «Nome ed email: Modifica / …»; ricarica la pagina | Resta salvato; modifica i dati dell'account | no |
| IMP-42 | /settings/sicurezza | Cambia password: attuale, nuova, conferma + Aggiorna password | Cambia «Cambia password: attuale, nuova, conferma …»; ricarica la pagina | Resta salvato; cambia la password | no |
| IMP-43 | /settings/sicurezza | Cassaforte: Blocca ora | Premi «Cassaforte: Blocca ora» | Blocca la cassaforte | no |
| IMP-44 | /settings/sicurezza | Più utenti e accesso con password | Attiva e disattiva «Più utenti e accesso con …»; ricarica | Lo stato resta; attiva multiutente e login | no |
| IMP-45 | /settings/sicurezza | Registrazione aperta | Attiva e disattiva «Registrazione aperta»; ricarica | Lo stato resta; permette l'auto-registrazione | no |
| IMP-46 | /settings/sicurezza | Privacy: anonimizzazione e documenti d'identità | Apri la pagina e osserva «Privacy: anonimizzazione e documenti d'identità» | Informazioni sulla privacy | no |
| IMP-47 | /settings/sistema | Stato del sistema (Sistema) | Apri la pagina e osserva «Stato del sistema» | Mostra stato ricerca e uso AI | no |
| IMP-48 | /settings/sistema | Manutenzione: Controlla e compatta ora | Premi e attendi la fine | Controllo integrità riuscito e database compattato | no |
| IMP-49 | /settings/sistema | Proponi di pulire i dati più vecchi di (mesi) | Cambia «Proponi di pulire i dati …»; ricarica la pagina | Resta salvato; mesi per la proposta di pulizia | no |
| IMP-50 | /settings/sistema | Aggiornamenti: Controlla ora | Premi Controlla ora | Stato: versione nuova trovata oppure aggiornato | rete |
| IMP-51 | /settings/valutazione | Ricerca: Soglia di punteggio | Cambia «Ricerca: Soglia di punteggio»; ricarica la pagina | Resta salvato; soglia dei migliori annunci | no |
| IMP-52 | /settings/ricerca | Ricerca: Ricerca ogni (ore) | Cambia «Ricerca: Ricerca ogni»; ricarica la pagina | Resta salvato; frequenza della ricerca automatica | no |
| IMP-53 | /settings/ricerca | Ricerca: Scoperta di nuove fonti ogni (giorni) | Cambia «Ricerca: Scoperta di nuove fonti …»; ricarica la pagina | Resta salvato; frequenza scoperta fonti | no |
| IMP-54 | /settings/ricerca | Ricerca: Ritmo moderato | Attiva e disattiva «Ricerca: Ritmo moderato»; ricarica | Lo stato resta; rallenta le richieste ai siti | no |
| IMP-55 | /settings/ricerca | Ricerca: Conferma del costo AI | Attiva e disattiva «Ricerca: Conferma del costo AI»; ricarica | Lo stato resta; chiede conferma prima dell'AI | no |
| IMP-56 | /settings/ricerca | Ricerca: Rispetto di robots.txt | Attiva e disattiva «Ricerca: Rispetto di robots.txt»; ricarica | Lo stato resta; rispetta le regole dei siti | no |
| IMP-57 | /settings/ricerca | Ricerca: Lista dei portali vietati | Attiva e disattiva «Ricerca: Lista dei portali vietati»; ricarica | Lo stato resta; non legge i portali vietati | no |
| IMP-58 | /settings/ricerca | Ricerca: Pagine lette con il modello locale a ogni giro | Cambia «Ricerca: Pagine lette con il …»; ricarica la pagina | Resta salvato; tetto pagine col modello locale | no |
| IMP-59 | /settings/ricerca | Ricerca: Pagine lette col browser a ogni giro | Cambia «Ricerca: Pagine lette col browser …»; ricarica la pagina | Resta salvato; tetto pagine col browser | no |
| IMP-60 | /settings/ricerca | Ricerca: Richieste a Google Places al mese | Cambia «Ricerca: Richieste a Google Places …»; ricarica la pagina | Resta salvato; tetto richieste Places | no |
| IMP-61 | /settings/ricerca | Ricerca: Recensioni da Reddit | Attiva e disattiva «Ricerca: Recensioni da Reddit»; ricarica | Lo stato resta; legge opinioni da Reddit | no |
| IMP-62 | /settings/valutazione | Ricerca: Annuncio vecchio dopo (giorni) | Cambia «Ricerca: Annuncio vecchio dopo»; ricarica la pagina | Resta salvato; età oltre cui perde punti | no |
| IMP-63 | /settings/valutazione | Ricerca: Punti tolti a un annuncio vecchio | Cambia «Ricerca: Punti tolti a un …»; ricarica la pagina | Resta salvato; malus per annuncio vecchio | no |
| IMP-64 | /settings/valutazione | Ricerca: Ripubblicazioni per l'etichetta «ripubblicato» | Cambia «Ricerca: Ripubblicazioni per l'etichetta «ripubblicato»»; ricarica la pagina | Resta salvato; soglia di ripubblicazioni | no |
| IMP-65 | /settings/valutazione | Ricerca: Punti tolti a un annuncio ripubblicato | Cambia «Ricerca: Punti tolti a un …»; ricarica la pagina | Resta salvato; malus per ripubblicato | no |
| IMP-66 | /settings/valutazione | Ricerca: Punteggio massimo con un requisito mancante | Cambia «Ricerca: Punteggio massimo con un …»; ricarica la pagina | Resta salvato; tetto con requisito mancante | no |
| IMP-67 | /settings/valutazione | Ricerca: Punti tolti sotto i minimi contrattuali | Cambia «Ricerca: Punti tolti sotto i …»; ricarica la pagina | Resta salvato; malus sotto i minimi | no |
| IMP-68 | /settings/ricerca | Ricerca: Server dei percorsi (OSRM) | Cambia «Ricerca: Server dei percorsi»; ricarica la pagina | Resta salvato; server dei tragitti | no |
| IMP-69 | /settings/valutazione | Ricerca: Punti in più per gli annunci L. 68/99 compatibili | Cambia «Ricerca: Punti in più per …»; ricarica la pagina | Resta salvato; bonus categoria protetta | no |
| IMP-70 | /settings/valutazione | Ricerca: Annuncio senza scadenza (punti in meno) | Cambia «Ricerca: Annuncio senza scadenza»; ricarica la pagina | Resta salvato; malus senza scadenza | no |
| IMP-71 | /settings/valutazione | Ricerca: Pagina senza dati strutturati (punti in meno) | Cambia «Ricerca: Pagina senza dati strutturati»; ricarica la pagina | Resta salvato; malus senza dati strutturati | no |
| IMP-72 | /settings/valutazione | Ricerca: Non più sul sito dell'azienda (punti in meno) | Cambia «Ricerca: Non più sul sito …»; ricarica la pagina | Resta salvato; malus annuncio sparito | no |
| IMP-73 | /settings/valutazione | Ricerca: Stesso testo in più città (punti in meno) | Cambia «Ricerca: Stesso testo in più …»; ricarica la pagina | Resta salvato; malus multi-città | no |
| IMP-74 | /settings/valutazione | Ricerca: Prefiltro prima della valutazione AI | Attiva e disattiva «Ricerca: Prefiltro prima della valutazione …»; ricarica | Lo stato resta; salta l'AI per annunci poco affini | no |
| IMP-75 | /settings/valutazione | Ricerca: Soglia di affinità (%) | Cambia «Ricerca: Soglia di affinità»; ricarica la pagina | Resta salvato; soglia del prefiltro | no |
| IMP-76 | /settings/ricerca | Ricerca: Gestisci le fonti (link a Annunci › Fonti) | Premi «Ricerca: Gestisci le fonti» | Porta alle fonti | no |
| IMP-77 | /settings/candidature | Candidature: Massimo candidature al giorno | Cambia «Candidature: Massimo candidature al giorno»; ricarica la pagina | Resta salvato; di serie 3, vuoto torna a 3 | no |
| IMP-78 | /settings/candidature | Candidature: Punteggio minimo per candidarsi | Cambia «Candidature: Punteggio minimo per candidarsi»; ricarica la pagina | Resta salvato; di serie 75 (voto 8), 0 nessun minimo, vuoto torna a 75 | no |
| IMP-79 | /settings/candidature | Candidature: Portali di lavoro (interruttori per portale) | Verifica spenti di serie; accendine uno e rispegni | LinkedIn, InfoJobs, Indeed spenti di serie | INVIO |
| IMP-80 | /settings/candidature | Candidature: Giorni prima del sollecito | Cambia «Candidature: Giorni prima del sollecito»; ricarica la pagina | Resta salvato; giorni senza risposta | no |
| IMP-81 | /settings/candidature | Candidature: Avviso per gli annunci in scadenza (giorni) | Cambia «Candidature: Avviso per gli annunci …»; ricarica la pagina | Resta salvato; giorni di preavviso | no |
| IMP-82 | /settings/candidature | Spontanee: Invio delle spontanee | Scegli «con conferma»; poi guarda «automatico» | Con automatico entrano in coda senza altro clic | INVIO |
| IMP-83 | /settings/candidature | Spontanee: Trova aziende in automatico | Attiva e disattiva «Spontanee: Trova aziende in automatico»; ricarica | Lo stato resta; cerca aziende ogni 30 giorni | rete |
| IMP-84 | /settings/candidature | Spontanee: Spontanee al giorno (massimo) | Cambia «Spontanee: Spontanee al giorno»; ricarica la pagina | Resta salvato; tetto giornaliero | no |
| IMP-85 | /settings/candidature | Spontanee: Giorni prima del sollecito | Cambia «Spontanee: Giorni prima del sollecito»; ricarica la pagina | Resta salvato; giorni per il sollecito | no |
| IMP-86 | /settings/candidature | Spontanee: Mesi prima di ricontattare un'azienda | Cambia «Spontanee: Mesi prima di ricontattare …»; ricarica la pagina | Resta salvato; mesi tra due contatti | no |
| IMP-87 | /settings/candidature | Spontanee: Raggio di ricerca (km) | Cambia «Spontanee: Raggio di ricerca»; ricarica la pagina | Resta salvato; raggio | no |
| IMP-88 | /settings/candidature | CV: Clausola privacy nel CV | Scegli un'altra voce in «CV: Clausola privacy nel CV» | Scelta salvata; sceglie la clausola | no |
| IMP-89 | /settings/candidature | CV: Parole chiave dell'annuncio aggiunte al CV | Cambia «CV: Parole chiave dell'annuncio aggiunte …»; ricarica la pagina | Resta salvato; massimo parole aggiunte | no |
| IMP-90 | /settings/candidature | CV: Avviso di stile oltre questa % di frasi riscritte | Cambia «CV: Avviso di stile oltre …»; ricarica la pagina | Resta salvato; soglia di stile | no |
| IMP-91 | /settings/candidature | CV: Avviso di stile oltre questa % di frasi più lunghe o corte | Cambia «CV: Avviso di stile oltre …»; ricarica la pagina | Resta salvato; soglia lunghezza | no |
| IMP-92 | /settings/candidature | Esperimenti A/B | Attiva e disattiva «Esperimenti A/B»; ricarica | Lo stato resta; prova due versioni di CV o lettera | no |
| IMP-93 | /settings/candidature | Esperimenti: Candidature minime per versione | Cambia «Esperimenti: Candidature minime per versione»; ricarica la pagina | Resta salvato; campione minimo | no |
| IMP-94 | /settings/candidature | Esperimenti: Probabilità per dichiarare un vincitore (%) | Cambia «Esperimenti: Probabilità per dichiarare un …»; ricarica la pagina | Resta salvato; soglia | no |
| IMP-95 | /settings/candidature | Esperimenti: Tetto per versione | Cambia «Esperimenti: Tetto per versione»; ricarica la pagina | Resta salvato; oltre: nessuna differenza | no |
| IMP-96 | /settings/notifiche | Notifiche per evento (tabella: In app per evento) | Attiva e disattiva «Notifiche per evento»; ricarica | Lo stato resta; sceglie gli eventi che avvisano | no |
| IMP-97 | /settings/notifiche | Notifiche: Annunci sopra soglia | Attiva e disattiva «Notifiche: Annunci sopra soglia»; ricarica | Lo stato resta; notifica per annuncio sopra soglia | no |
| IMP-98 | /settings/notifiche | Notifiche: Riepilogo anche via email | Accendi con SMTP di prova e attendi il lunedì | Email di riepilogo a se stessi, solo se accesa | INVIO |
| IMP-99 | /settings/notifiche | Notifiche: Osservazioni dell'Assistente | Accendi e attendi il riepilogo del lunedì | Commento AI su soli aggregati nel riepilogo | AI-cloud |
| NAV-48 | /settings/generale | Tema chiaro/scuro | Cerca un selettore del tema nelle impostazioni | Selettore chiaro e scuro presente e funzionante | no |

## G14 Lavori pianificati (34 righe)

| id | pagina | elemento | passi | atteso | esterno |
|---|---|---|---|---|---|
| NAV-49 | tutte le pagine | Attività (barra di stato) | Premi «Attività in corso e finite» nella barra in basso | Mostra i lavori in corso e quelli finiti o non riusciti | no |
| NAV-50 | tutte le pagine | Riprova lavoro non riuscito (Attività) | In «Attività» premi il pulsante per riprovare un lavoro non riuscito | Rilancia un lavoro fallito | no |
| NAV-51 | tutte le pagine | Barra di avanzamento globale | Apri la pagina e osserva «Barra di avanzamento globale» | Mostra il lavoro in corso | no |
| NAV-52 | tutte le pagine | Barra di stato in basso | Apri la pagina e osserva «Barra di stato in basso» | Mostra attività in corso | no |
| PIAN-01 | Monitor | Ricerca pianificata (jobs.search.schedule_due) | Imposta ricerca ogni 1 ora e attendi un giro | Ricerca in coda senza doppioni; righe nel Monitor | AI-cloud |
| PIAN-02 | Monitor | Scoperta fonti pianificata (ogni 30 giorni) | Imposta scoperta ogni 1 giorno e attendi | Lavoro di scoperta in coda; nuove fonti proposte | AI-cloud |
| PIAN-03 | Annunci | Etichette età e annuncio fantasma (jobs.freshness.poll) | Attendi un giro orario e guarda gli annunci | Etichette età e fantasma aggiornate | no |
| PIAN-04 | Candidature | Bozze di sollecito (applications.followup.poll_followups) | Con candidatura inviata da 10 giorni attendi il giro | Bozza di sollecito pronta, non inviata | AI-cloud |
| PIAN-05 | Notifiche | Avviso SIISL a 83 giorni (applications.sfl.poll_sfl) | Imposta conferma SIISL di 83 giorni fa e attendi | Notifica per rinnovare la conferma | no |
| PIAN-06 | Notifiche | Riepilogo settimanale (applications.summary.poll_weekly) | Il lunedì dopo le 8 attendi il riepilogo | Notifica con commento AI; email solo se accesa | INVIO |
| PIAN-07 | /aziende | Ricerca aziende automatica (companies.auto_find.poll_auto_find) | Accendi «Trova aziende in automatico» e attendi | Aziende nuove trovate, al massimo ogni 30 giorni | rete |
| PIAN-08 | /candidature | Invio spontanee in coda (companies.outreach.poll_outreach) | Con spontanea approvata verso dominio proprio attendi 1 minuto | Una email per giro nei limiti di tetto e intervalli | INVIO |
| PIAN-09 | /candidature | Lettura risposte IMAP (mail.replies.poll_replies) | Con risposta nella casella di prova attendi un giro | Stato aggiornato e notifica; rimbalzi segnati | AI-cloud |
| PIAN-10 | /settings/sistema | Manutenzione mensile (maintenance.schedule.poll_monthly) | Dopo 10 minuti dall'avvio guarda le notifiche admin | Controllo e compattazione fatti; nulla cancellato | no |
| PIAN-11 | /obblighi | Promemoria obblighi (obligations.service.poll_reminders) | Imposta scadenza NASpI vicina e attendi il giro | Notifica del promemoria | no |
| PIAN-12 | /settings/ai | Verifica giornaliera chiavi (settings.keys_daily.poll_daily_check) | Con chiave OpenRouter o Ollama attendi un giro | Verifica gratuita; esito sulla chiave | rete |
| PIAN-13 | /contatti | Pulizia contatti scaduti (contacts.cleanup.daily_cleanup) | Con contatto finto di 90 giorni senza risposta attendi | Contatto cancellato; con candidatura resta | CANC |
| PIAN-14 | /admin › Errori | Pulizia azioni vecchie (actions.service.daily_cleanup) | Attendi il giro giornaliero e guarda le azioni vecchie | Azioni oltre il limite cancellate | CANC |
| PIAN-15 | /preferenze | Prezzi carburante (commute.fuel.poll_fuel) | Con routing attivo attendi il giro giornaliero | Rilevazione settimanale dei prezzi scaricata | rete |
| PIAN-16 | Notifiche | Avviso «prima scelta» agli admin (ai.first_choice_view.poll) | Da admin senza scelta foto e siti attendi | Notifica sulla scelta dei modelli per foto e siti | no |
| PIAN-17 | /settings/sistema | Controllo aggiornamenti (updates.service.poll_updates) | Avvia con avvia.ps1 e attendi controllo e 6 ore | git fetch e avviso se c'è una versione nuova | rete |
| PIAN-18 | Annunci | Rilascio del modello locale (affinity.model.release_idle) | Usa «Annunci simili» e attendi 10 minuti | Il modello locale è liberato dalla memoria | no |
| PIAN-19 | /profilo | Lettera rigenerata (letter.refresh) | Aggiungi un documento e attendi | Lettera del profilo rigenerata da sola | AI-cloud |
| PIAN-20 | /profilo | CV rigenerato (cv.refresh) | Aggiungi un documento e attendi | CV rigenerato come versione nuova | AI-cloud |
| PIAN-21 | /profilo | Verifiche sulla scheda (profile.checks) | Modifica la scheda e attendi | Osservazioni del Revisore aggiornate | AI-cloud |
| PIAN-22 | /candidature | Compilazione modulo web (application.form) | Con modulo finto e modo con approvazione, avvia | Modulo compilato con schermata, senza invio | INVIO |
| PIAN-23 | avvio | Recupero dei lavori interrotti all'avvio | Ferma il server durante un lavoro e riavvia | Il lavoro riparte o è segnato non riuscito | no |
| PIAN-24 | /candidature | Invio automatico delle candidature in coda (applications.auto_apply.poll_send_due) | Con «Da solo» acceso e solo destinatari di prova, lascia una candidatura in coda e attendi un'ora in un giorno feriale | Parte solo nelle ore permesse e dentro il tetto; spento se «Da solo» è spento | INVIO |
| PIAN-25 | /candidature | Esiti degli invii (applications.sent_outcome.poll_outcomes) | Dopo un invio di prova attendi 5 minuti | L'esito della candidatura si aggiorna (confermata, in attesa, incerto) | no |
| PIAN-26 | /profilo | Proposta settimanale dei corsi (courses.suggest.poll_courses) | Attiva «Proponi corsi ogni settimana» e attendi un giro orario | Nuove proposte in «Corsi per te» | rete |
| PIAN-27 | Notifiche | Avviso Andamento ogni 14 giorni (insights.compare.poll_reports) | Con candidature finte vecchie di 14 giorni attendi un giro orario | Arriva la notizia di Andamento | no |
| PIAN-28 | Notifiche | Promemoria di scadenze e colloqui (notifications.reminders.poll_reminders) | Metti un colloquio finto domani e attendi un giro orario | Avviso in app, di sistema o del browser secondo le scelte | no |
| PIAN-29 | /profilo | Aggiornamento dei dati ESCO (jobs.esco_install.poll_esco_update) | Interrompi uno scarico ESCO e riapri l'app | Lo scarico riprende da solo | rete |
| PIAN-30 | /annunci | Pulizia delle indagini vecchie (inquiry.service.daily_cleanup) | Cancella un annuncio con indagine e attendi il giro giornaliero | Le righe vecchie o orfane si tolgono | CANC |

## G15 Monitor ed errori degli agenti (49 righe)

| id | pagina | elemento | passi | atteso | esterno |
|---|---|---|---|---|---|
| MON-01 | /admin › Errori | Scheda Agenti AI dell'app | In Admin apri la linguetta degli errori e «Agenti AI dell'app» | Errori dei ruoli AI | no |
| MON-02 | /admin › Errori | Scheda Sviluppo (solo con dettagli tecnici) | Apri la pagina e osserva «Scheda Sviluppo» | Registro errori di sviluppo | no |
| MON-03 | /admin › Errori | Livello (Tutti i livelli ...) | Scegli un'altra voce in «Livello» | Scelta applicata; filtra per gravità | no |
| MON-04 | /admin › Errori | Stato: Aperti / Risolti / Tutti | Cambia il filtro di stato tra «Aperti», «Risolti» e «Tutti» | Filtra per stato | no |
| MON-05 | /admin › Errori | Cerca negli errori | Compila «Cerca negli errori» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| MON-06 | /admin › Errori | Errore: Regola per il ruolo + Ruolo a cui applicarla | Scrivi una regola e scegli il ruolo | Regola e ruolo accettati, pronti da applicare | no |
| MON-07 | /admin › Errori | Errore: Proponi soluzione | Su un errore registrato premi Proponi soluzione | Regola proposta per il ruolo, da applicare | AI-cloud |
| MON-08 | /admin › Errori | Errore: Applica | Premi «Errore: Applica» | Aggiunge la regola al ruolo | no |
| MON-09 | /admin › Errori | Errore: Annulla | Premi «Errore: Annulla» | Annulla la proposta | no |
| MON-10 | /admin › Errori | Regole attive: Disattiva | Premi «Regole attive: Disattiva» | Spegne una regola | no |
| MON-11 | /admin › Errori | Toast «Non riuscito»: Indaga | Premi «Toast «Non riuscito»: Indaga» | Apre la finestra Indaga | no |
| MON-12 | /admin › Errori | Toast «Non riuscito»: Ignora | Premi «Toast «Non riuscito»: Ignora» | Segna come visto | no |
| MON-13 | /admin › Errori | Indaga: Chiedi all'Assistente | Su azione fallita premi Chiedi all'Assistente | Causa spiegata senza dati personali | AI-cloud |
| MON-14 | /admin › Errori | Indaga: azioni suggerite (Apri i collegamenti, Apri le impostazioni email, Sblocca la cassaforte, Apri le chiavi API, Apri le fonti, Chiudi e riprova) | Premi «Indaga: azioni suggerite» | Porta alla pagina giusta | no |
| MON-15 | /monitor | Pausa / Riprendi | Premi Pausa durante una ricerca, poi Riprendi | Il flusso si ferma e riparte senza perdite | no |
| MON-16 | /monitor | Filtro: Tutto / AI / Fonti / Errori | Premi «Filtro: Tutto / AI / …» | Filtra gli eventi | no |
| MON-17 | /monitor | Stato in alto (StatusHeader) | Apri la pagina e osserva «Stato in alto» | Mostra lo stato dei lavori | rete |
| MON-18 | /monitor | Riga evento (espandi) | Premi «Riga evento» | Espande i dettagli | no |
| MON-19 | /monitor | Vai in fondo | Premi «Vai in fondo» | Scorre agli eventi più recenti | no |
| MON-20 | /monitor | Accedi (accesso non valido) | Premi «Accedi» | Apre il login in un'altra scheda | no |
| MON-21 | /monitor | Eventi demo (emissione di prova) | Solo in sviluppo: richiedi eventi demo | Il Monitor mostra eventi finti di ogni tipo | no |
| MON-22 | /monitor | Monitor visibile solo agli amministratori | Apri /monitor con utente non admin | Accesso negato; flusso non disponibile | no |
| MON-23 | /monitor | Ricollegamento da solo dopo riavvio del server | Riavvia il server con il Monitor aperto | Compare «Connessione ripristinata» e gli eventi riprendono | no |
| MON-24 | /monitor | Vista svuotata all'uscita dell'utente | Esci e rientra con altro utente | Nessun evento del precedente utente | no |
| MON-25 | /monitor | Evento Monitor ActivityEvent lavoro | Avvia un lavoro in coda (es. ricerca) | Riga con nome del lavoro, durata ed esito | no |
| MON-26 | /monitor | Evento Monitor ActivityEvent pianificazione | Attendi un giro con lavoro svolto | Riga di pianificazione solo se ha fatto qualcosa | no |
| MON-27 | /monitor | Evento Monitor AiEvent | Usa un ruolo AI | Riga con provider, modello, token e tentativi | no |
| MON-28 | /monitor | Evento Monitor AiSkipEvent | Supera il budget o spegni un modello | Riga con modello saltato e motivo | no |
| MON-29 | /monitor | Evento Monitor AiNotRunEvent | Lancia un ruolo senza modello avviabile | Errore visibile: nessun modello ha risposto | no |
| MON-30 | /monitor | Evento Monitor CheckEvent | Verifica un collegamento AI | Riga con esito della verifica | no |
| MON-31 | /monitor | Evento Monitor SourceEvent | Avvia una ricerca | Una riga per fonte con esito e annunci | no |
| MON-32 | /monitor | Evento Monitor DiscoveryEvent | Trova o aggiungi una fonte | Riga per scoperta, aggiunta, riapprendimento o attivazione | no |
| MON-33 | /monitor | Evento Monitor FallbackEvent | Conferma il ripiego AI su una fonte | Riga di ripiego dalla ricetta all'AI | no |
| MON-34 | /monitor | Evento Monitor CompaniesEvent | Cerca aziende vicine | Riga con numero di aziende trovate | no |
| MON-35 | /monitor | Evento Monitor LinksEvent | Termina una ricerca o invia una candidatura | Riga con controllo dei link | no |
| MON-36 | /monitor | Evento Monitor ImportEvent | Aggiungi un annuncio da link o testo | Riga con origine testo o link | no |
| MON-37 | /monitor | Evento Monitor DocumentEvent | Carica un documento finto | Riga con solo il tipo riconosciuto | no |
| MON-38 | /monitor | Evento Monitor AffinityEvent | Usa «Annunci simili» col modello locale | Riga con numero di annunci e secondi | no |
| MON-39 | /monitor | Evento Monitor ServerErrorEvent | Provoca un errore 500 su una rotta | Riga d'errore con metodo, rotta e classe | no |
| MON-40 | /monitor | Scoperta di fonti vista dal vivo | Trova una fonte nuova con il Monitor aperto | Riga di scoperta con la fonte e l'esito, nella finestra | rete |
| MON-41 | /monitor | Ricerca delle aziende vista dal vivo | Cerca aziende vicine con il Monitor aperto | Riga con il numero di aziende trovate, nella finestra | rete |
| MON-42 | /monitor | Controllo dei link visto dal vivo | Termina una ricerca con una fonte che controlla i link, col Monitor aperto | Riga con link controllati e morti, nella finestra | rete |
| MON-43 | /monitor | Importazione a mano vista dal vivo | Aggiungi un annuncio da link e uno da testo con il Monitor aperto | Due righe con l'origine (link, testo), nella finestra | rete |
| MON-44 | /monitor | Ripiego AI visto dal vivo | Conferma il ripiego AI su una fonte con il Monitor aperto | Riga di ripiego dalla ricetta all'AI, nella finestra | AI |
| MON-45 | /monitor | Affinità vista dal vivo | Scarica il modello locale e usa «Annunci simili» con il Monitor aperto | Riga con numero di annunci e secondi, nella finestra | no |
| MON-46 | /monitor | Righe AI «in corso» viste dal vivo | Usa un ruolo AI con il Monitor aperto nel browser | Riga AI «in corso» e poi l'esito con token e tentativi, nella finestra | AI |
| MON-47 | /monitor | Ritardo del contatore in alto | Avvia una ricerca e guarda il contatore «in corso» rispetto ai gruppi | Il contatore si allinea entro 5 secondi (lo stato si chiede ogni 5 s) | no |
| NAV-53 | tutte le pagine | Errori (bottone in alto con badge) | Premi «Errori» | Apre /errori | no |
| NAV-55 | tutte le pagine | Collaudo (menu, solo amministratore) | Da amministratore premi «Collaudo» nel menu | Si apre la finestra del collaudo con voci, esiti e giro in corso | no |

## G16 Operazioni distruttive (18 righe)

| id | pagina | elemento | passi | atteso | esterno |
|---|---|---|---|---|---|
| ANN-84 | /annunci | Indagine: Elimina indagine | Premi «Elimina indagine» e conferma con «Sì, elimina» | Si cancellano giudizio e prove | CANC |
| AZI-54 | /contatti | Rimuovi la rete LinkedIn | Premi «Rimuovi la rete LinkedIn» e conferma | Si tolgono i contatti importati; quelli ritrovati altrove restano | CANC |
| IMP-110 | banner · /settings/sistema | Banner database: Ripristina l'ultimo backup buono | Con copia dei dati a parte, premi e conferma | Ripristino programmato; dati sostituiti al riavvio | CANC |
| IMP-111 | pannello Assistente | Modifica: Applica | Applica una modifica banale di prova | Codice unito nel repo e app riavviata | no |
| IMP-112 | pannello Assistente | Modifica: Annulla la modifica | Annulla la modifica appena applicata | Codice ripristinato e app riavviata | no |
| IMP-113 | /settings/generale | Backup: Password del backup | In Generale, «Dati e backup», scrivi la «Password del backup» | Serve identica al ripristino | no |
| IMP-114 | /settings/generale | Backup: Crea backup | Premi «Crea backup ora» | Scarica un .sjbak cifrato con la chiave cassaforte | no |
| IMP-115 | /settings/generale | Backup: Ripristina (file + password) | Scegli il .sjbak di prova e la password | File accettato; compare la conferma di ripristino | no |
| IMP-116 | /settings/generale | Ripristinare il backup? Ripristina / Annulla | Con backup e password finti, scegli file e conferma | Dati sostituiti al riavvio; nessuna conferma separata | CANC |
| IMP-117 | /settings/sicurezza | Elimina account (apri) | Premi «Elimina account» | Apre la conferma | no |
| IMP-118 | /settings/sicurezza | Elimina account: Elimina / Annulla | Solo multiutente, su account di prova | Account e dati cancellati; uscita immediata | CANC |
| IMP-119 | /settings/sistema | Manutenzione: Pulisci dati vecchi… | Guarda l'anteprima, poi conferma su dati di prova | Backup prima; annunci vecchi e file cancellati | CANC |
| IMP-120 | /settings/sistema | Aggiornamenti: Aggiorna (con conferma) | Solo con aggiornamento disponibile e dati salvati: conferma | Riavvio con versione nuova; ritorno indietro se fallisce | rete |
| IMP-121 | /settings/avanzate | Ripristina predefiniti (sezione) | Cambia due valori, premi Ripristina predefiniti e conferma | Valori di serie rimessi; modifiche perse | CANC |
| IMP-122 | /admin | Elimina utente (conferma e annulla) | Premi «Elimina» su un utente finto e conferma con «Elimina utente» | L'utente sparisce; si può annullare subito dopo | CANC |
| IMP-137 | /settings/sicurezza | Chiavi non leggibili: Reimposta le chiavi | Solo se compare l'avviso: premi «Reimposta le chiavi» e conferma (nella copia) | Le chiavi si azzerano e si reinseriscono | CANC |
| PROF-65 | finestra Gestisci profili | Elimina (profilo) | Su profilo di prova apri la conferma | Riepilogo di cosa si perde; nulla cancellato | no |
| PROF-66 | finestra Gestisci profili | Elimina per sempre (profilo) | Digita il nome di un profilo di prova ed elimina | Profilo e dati spariti; nome richiesto per confermare | CANC |
