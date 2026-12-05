# Collaudo di Carlo — inventario

Generato da `scripts/collaudo_inventario.py` con `2026-12-05-collaudo-carlo-checklist.json`: non modificare a mano. Totale: 775 righe.

## G01 Avvio e accesso (63 righe)

| id | pagina | elemento | prova | atteso | esterno |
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
| NAV-01 | tutte le pagine | Salta al contenuto | Premi «Salta al contenuto» | Primo Tab: sposta il fuoco sul contenuto | no |
| NAV-02 | tutte le pagine | Pannello (menu) | Premi «Pannello» | Apre / | no |
| NAV-03 | tutte le pagine | Annunci (menu) | Premi «Annunci» | Apre /annunci | no |
| NAV-04 | tutte le pagine | Candidature (menu) | Premi «Candidature» | Apre /candidature (anche /risultati, /offerte) | no |
| NAV-05 | tutte le pagine | Aziende (menu) | Premi «Aziende» | Apre /aziende | no |
| NAV-06 | tutte le pagine | Profilo (menu) | Premi «Profilo» | Apre /profilo | no |
| NAV-07 | tutte le pagine | Crea CV (menu) | Premi «Crea CV» | Apre /cv | no |
| NAV-08 | tutte le pagine | Preferenze (menu) | Premi «Preferenze» | Apre /preferenze | no |
| NAV-09 | tutte le pagine | Contatti (menu) | Premi «Contatti» | Apre /contatti | no |
| NAV-10 | tutte le pagine | Obblighi (menu) | Premi «Obblighi» | Apre /obblighi | no |
| NAV-11 | tutte le pagine | Collegamenti (menu) | Premi «Collegamenti» | Apre /collegamenti (anche /connettori) | no |
| NAV-12 | barra laterale · menu utente | Impostazioni (menu) | Premi «Impostazioni» | Apre /settings | no |
| NAV-13 | tutte le pagine | Monitor (menu, solo amministratore) | Premi «Monitor» | Apre /monitor in finestra a parte | no |
| NAV-14 | tutte le pagine | Utenti (menu, solo admin e multiutente) | Premi «Utenti» | Apre /admin | no |
| NAV-15 | tutte le pagine | Menu bloccato dalla cassaforte (avviso) | Apri la pagina e osserva «Menu bloccato dalla cassaforte» | Link spenti con motivo durante la guida | no |
| NAV-16 | tutte le pagine | Riduci/apri barra laterale | Premi «Riduci/apri barra laterale» | Comprime la sidebar a icone | no |
| NAV-17 | tutte le pagine | Menu utente (piede sidebar) | Apri «Menu utente» | Apre il menu dell'account | no |
| NAV-18 | tutte le pagine | Esci | Premi «Esci» | Chiude la sessione | no |
| NAV-19 | tutte le pagine | Selettore profilo | Scegli un'altra voce in «Selettore profilo» | Scelta applicata; cambia profilo attivo | no |
| NAV-20 | tutte le pagine | Gestisci profili… | Premi «Gestisci profili…» | Apre la finestra di gestione profili | no |
| NAV-21 | palette (Ctrl K) | Cerca ovunque (Ctrl K) | Premi il pulsante di ricerca in alto | Si apre la palette dei comandi | no |
| NAV-22 | palette (Ctrl K) | Ctrl+K / Cmd+K | Premi «Ctrl+K / Cmd+K» | Apre la palette dei comandi | no |
| NAV-23 | tutte le pagine | g poi lettera (h a c z p v f t o i) | Premi «g poi lettera» | Vai a Pannello, Annunci, Candidature, Aziende, Profilo, CV, Preferenze, Contatti, Obblighi, Impostazioni | no |
| NAV-24 | tutte le pagine | / | Premi «/» | Fuoco sul campo Cerca della pagina | no |
| NAV-25 | tutte le pagine | ? | Premi «?» | Apre l'elenco delle scorciatoie | no |
| NAV-26 | tutte le pagine | Scorciatoie da tastiera (finestra) | Apri la pagina e osserva «Scorciatoie da tastiera» | Elenco delle scorciatoie | no |
| NAV-27 | palette (Ctrl K) | Palette: comandi pagine (10 pagine) | Premi «Palette: comandi pagine» | Naviga alle pagine dell'elenco g+lettera | no |
| NAV-28 | palette (Ctrl K) | Palette: Scorciatoie da tastiera | Premi «Palette: Scorciatoie da tastiera» | Apre l'elenco scorciatoie | no |
| NAV-29 | tutte le pagine | Banner offline: Riprova ora | Premi «Banner offline: Riprova ora» | Ritenta la connessione | no |
| NAV-30 | tutte le pagine | Banner interfaccia non aggiornata | Apri la pagina e osserva «Banner interfaccia non aggiornata» | Avvisa di riavviare dopo il ripristino | no |
| NAV-31 | tutte le pagine | Pagina non trovata: Torna al Pannello | Premi «Pagina non trovata: Torna al …» | Torna alla home | no |
| NAV-32 | tutte le pagine | Tabelle: Righe per pagina | Scegli un'altra voce in «Tabelle: Righe per pagina» | Scelta applicata; cambia quante righe mostrare | no |
| NAV-33 | tutte le pagine | Tabelle: Prima/Precedente/Successiva/Ultima pagina | Premi «Tabelle: Prima/Precedente/Successiva/Ultima pagina» | Scorrono le pagine | no |
| NAV-34 | tutte le pagine | Finestra di conferma (Annulla / Conferma) | Apri la pagina e osserva «Finestra di conferma» | Chiede conferma alle azioni delicate | no |
| AVV-26 | API | Verifica del token di accesso | Chiama l'endpoint con un token valido | Risposta con l'utente del token | no |
| AVV-27 | API (multiutente, admin) | Anteprima HTML email di recupero password | Da admin chiama l'endpoint con un'email finta | HTML dell'email mostrato senza inviarla | no |
| AVV-28 | API (admin) | Email di prova del sistema (SMTP da ambiente) | Da admin chiama l'endpoint verso casella di prova | Email di prova ricevuta | INVIO |
| AVV-29 | API (solo sviluppo) | Crea utente privato (solo sviluppo) | Con FASTAPI_ENV=development crea un utente di prova | Utente creato; in produzione la rotta non esiste | no |

## G02 Onboarding e profilo (50 righe)

| id | pagina | elemento | prova | atteso | esterno |
|---|---|---|---|---|---|
| AVV-30 | / (procedura guidata) | Master password (almeno 8 caratteri) | Scrivi meno di 8 caratteri, poi 8 o più | Meno di 8 rifiutato; 8 o più accettato | no |
| AVV-31 | / (procedura guidata) | Ripeti la master password | Compila «Ripeti la master password» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| AVV-32 | / (procedura guidata) | Continua (passo cassaforte) | Con due password uguali premi Continua | Cassaforte creata e passo successivo | no |
| AVV-33 | / (procedura guidata) | Continua (passo AI) | Premi «Continua» | Passa avanti dopo aver collegato una chiave AI | no |
| AVV-34 | / (procedura guidata) | Salta (passo AI) | Premi «Salta» | Salta il collegamento AI | no |
| AVV-35 | / (procedura guidata) | Chiave AI nel passo guidato (modulo chiavi) | Cambia «Chiave AI nel passo guidato» (anche vuoto); ricarica la pagina | Resta salvato; incolla e verifica una chiave | rete |
| AVV-36 | / (procedura guidata) | Salta (passo profilo) | Premi «Salta» | Salta la creazione del profilo | no |
| AVV-37 | / (procedura guidata) | Nome e cognome (passo profilo) | Compila «Nome e cognome» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| AVV-38 | / (procedura guidata) | Crea profilo (Wizard) | Premi «Crea profilo» | Crea il primo profilo | no |
| AVV-39 | / (procedura guidata) | Mansioni (separate da virgola) | Cambia «Mansioni» (anche vuoto); ricarica la pagina | Resta salvato; salva i ruoli desiderati | no |
| AVV-40 | / (procedura guidata) | Zona (comune) | Cambia «Zona» (anche vuoto); ricarica la pagina | Resta salvato; salva la zona | no |
| AVV-41 | / (procedura guidata) | Continua (passo desideri) | Premi «Continua» | Salva le preferenze iniziali | no |
| AVV-42 | / (procedura guidata) | Salta (passo desideri) | Premi «Salta» | Salta le preferenze | no |
| AVV-43 | / (procedura guidata) | Caricamento documenti (passo finale) | Trascina un CV finto; osserva avanzamento e dati letti | Dati proposti nella scheda; testo pseudonimizzato al cloud | AI-cloud |
| AVV-44 | / (procedura guidata) | Fine | Premi «Fine» | Chiude la procedura guidata | no |
| AVV-45 | / (procedura guidata) | Salta (passo finale) | Premi «Salta» | Chiude senza caricare | no |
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
| PROF-26 | /profilo | Competenze richieste spesso: Applica | Premi «Competenze richieste spesso: Applica» | Aggiunge il suggerimento alle preferenze | no |
| PROF-27 | /profilo | Competenze richieste spesso: Ignora | Premi «Competenze richieste spesso: Ignora» | Nasconde il suggerimento | no |
| PROF-28 | /profilo | Competenze richieste spesso: link al corso | Premi «Competenze richieste spesso: link al …» | Apre la pagina di un corso | rete |
| PROF-29 | /profilo | Importa da LinkedIn o Europass | Premi «Importa da LinkedIn o Europass» | Apre l'importazione di un file | no |
| PROF-30 | /profilo | Importazione: scelta file + anteprima + spunte | Carica un file finto con «Importazione: scelta file + anteprima …» | Carica il file ed elenca i dati da portare | no |
| PROF-31 | /profilo | Importazione: Applica | Premi «Importazione: Applica» | Porta i dati scelti nel profilo | no |
| PROF-32 | /profilo | Esporta in formato Europass (XML) | Premi «Esporta in formato Europass» | Scarica il profilo in XML | no |
| PROF-33 | /profilo | Il tuo profilo: Modifica preferenze | Premi «Il tuo profilo: Modifica preferenze» | Porta a /preferenze | no |
| PROF-34 | API | Rilancia i controlli del Revisore | Chiama l'endpoint su profilo finto | Lavoro «profile.checks» in coda; osservazioni aggiornate | AI-cloud |

## G03 Documenti e identità (40 righe)

| id | pagina | elemento | prova | atteso | esterno |
|---|---|---|---|---|---|
| DOC-01 | /profilo | Trascina qui i tuoi documenti | Trascina PDF, DOCX e foto finti | Percentuale d'invio, fasi d'analisi e riepilogo dati | AI-cloud |
| DOC-02 | /profilo | Scegli file (documenti) | Scegli un PDF finto dal selettore | Caricamento identico al trascinamento | AI-cloud |
| DOC-03 | /profilo | Deduplica dei documenti per hash | Carica due volte lo stesso file finto | Il secondo è riconosciuto come già presente | no |
| DOC-04 | /profilo | Classificazione dei tipi di documento | Carica documenti finti di tipi diversi | Ogni documento riceve il tipo giusto | AI-cloud |
| DOC-05 | /profilo | Nome automatico Categoria_Tipo_Cognome_scadenza | Guarda il nome file dopo il caricamento | Nome composto da categoria, tipo, cognome e scadenza | no |
| DOC-06 | /profilo | Avvisi «Manca retro», «Scade presto», «Scaduto» | Carica documento finto scaduto, in scadenza, solo fronte | Avviso corretto per ogni caso (soglia 60 giorni) | no |
| DOC-07 | /profilo | Foto storta o HEIC raddrizzata e letta | Carica una foto storta finta e una HEIC | Foto raddrizzata e testo letto | AI |
| DOC-08 | /profilo | PDF misto e ZIP: un riquadro per documento | Carica un PDF misto e uno ZIP finti | Un riquadro per documento con Accetta o Annulla | no |
| DOC-09 | /profilo | Documenti sanitari: categoria Salute, mai al cloud | Carica un referto finto con AI cloud collegata | Categoria Salute; nulla parte verso il cloud | no |
| DOC-10 | /profilo | PDF scansionato lungo letto in locale | Carica una scansione finta di 10 pagine | Avanzamento «pagina n di 10» e testo letto | AI |
| DOC-11 | /profilo | Bandi scansionati e locandine (Tesseract) | Carica una locandina scansionata finta | Testo letto in locale e annuncio creato | AI |
| DOC-12 | /profilo | Unisci più foto in un solo PDF | Accendi e carica fronte e retro finti | Un solo PDF con le due foto unite | AI-cloud |
| DOC-13 | /profilo | Finestra consenso: È un documento d'identità? | Apri la pagina e osserva «Finestra consenso: È un documento …» | Chiede se il file è un documento d'identità | no |
| DOC-14 | /profilo | Solo il testo (consigliato) | Su attestato finto scegli solo il testo | All'AI cloud va solo testo pseudonimizzato | AI-cloud |
| DOC-15 | /profilo | Immagine, solo questa volta | Su attestato finto scegli «solo questa volta» | Immagine inviata una volta; scelta non ricordata | AI-cloud |
| DOC-16 | /profilo | Immagine, sempre per questo documento | Su attestato finto scegli «sempre» | Scelta ricordata solo per quel documento | AI-cloud |
| DOC-17 | /profilo | Invia solo il testo, questa volta (identità) | Con identità finta scegli solo il testo | Parte solo testo, mai righe MRZ; scelta non ricordata | AI-cloud |
| DOC-18 | /profilo | Invia anche l'immagine, questa volta (identità) | Con identità finta scegli l'immagine una volta | Immagine parte una volta; ogni volta serve conferma | AI-cloud |
| DOC-19 | /profilo | Annulla (consenso) | Premi «Annulla» | Annulla il caricamento | no |
| DOC-20 | /profilo | Documento d'identità: resta sul PC | Carica identità finta e rifiuta il cloud | Resta sul PC; per il cloud «Da confermare» | AI-cloud |
| DOC-21 | /profilo | Dati trovati nei documenti (finestra riepilogo) | Apri la pagina e osserva «Dati trovati nei documenti» | Mostra cosa è entrato nel profilo | no |
| DOC-22 | /profilo | Riepilogo: Accetta | Premi «Riepilogo: Accetta» | Accetta un dato in attesa | no |
| DOC-23 | /profilo | Riepilogo: Rifiuta | Premi «Riepilogo: Rifiuta» | Scarta un dato in attesa | no |
| DOC-24 | /profilo | Riepilogo: Annulla | Premi «Riepilogo: Annulla» | Toglie un dato già aggiunto | no |
| DOC-25 | /profilo | Riepilogo: Ho capito | Premi «Riepilogo: Ho capito» | Chiude la finestra | no |
| DOC-26 | /profilo | Archivio documenti: Ultimo caricamento | Premi «Archivio documenti: Ultimo caricamento» | Riapre il riepilogo dell'ultimo caricamento | no |
| DOC-27 | /profilo | Cerca documento | Compila «Cerca documento» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| DOC-28 | /profilo | Inserisci i dati a mano (documento illeggibile) | Premi «Inserisci i dati a mano» | Apre la scelta dell'inserimento manuale | no |
| DOC-29 | /profilo | Scelta inserimento manuale (Esperienza, Studi, Attestato, Patente, Lingua, Certificato, Dati personali) | Apri la pagina e osserva «Scelta inserimento manuale» | Apre il modulo della sezione scelta | no |
| DOC-30 | /profilo | Visualizza documento | Premi «Visualizza documento» | Apre l'anteprima | no |
| DOC-31 | /profilo | Scarica documento | Premi «Scarica documento» | Scarica il file | no |
| DOC-32 | /profilo | Elimina documento | Premi «Elimina documento» | Apre la conferma di cancellazione | no |
| DOC-33 | /profilo | Anteprima documento (finestra) | Apri la pagina e osserva «Anteprima documento» | Mostra testo e dati estratti | no |
| DOC-34 | /profilo | Conferma eliminazione: Togli anche questi dati | Elimina un documento finto togliendo anche i dati | File e dati ricavati spariti; 409 se in uso | CANC |
| DOC-35 | /profilo | Conferma eliminazione: elimina solo il file | Elimina un documento finto tenendo i dati | File sparito; i dati nella scheda restano | CANC |
| DOC-36 | /profilo | Leggi con l'AI | Su documento finto illeggibile premi e scegli modello | Dati riletti dal modello; costo mostrato prima | AI-cloud |
| DOC-37 | /profilo | Non mandare più l'immagine | Premi «Non mandare più l'immagine» | Revoca l'invio dell'immagine al cloud | no |
| DOC-38 | /profilo | Importazione: Salva nei Documenti | Importa un file Europass finto e salvalo | File presente nell'archivio documenti | AI-cloud |
| DOC-39 | API | Accoppia fronte e retro di un documento | Chiama l'endpoint su due documenti finti | I due file sono accoppiati nello stesso gruppo | no |
| DOC-40 | API | PDF di un gruppo di documenti | Apri il PDF di un gruppo fronte e retro | PDF con fronte e retro uniti | no |

## G04 Preferenze e banca risposte (25 righe)

| id | pagina | elemento | prova | atteso | esterno |
|---|---|---|---|---|---|
| PROF-35 | /profilo | Iscrizione alle categorie protette (L. 68/99) | Attiva e disattiva «Iscrizione alle categorie protette»; ricarica | Lo stato resta; attiva la categoria protetta | no |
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
| PROF-48 | /preferenze | Tragitto: Mezzo abituale | Scegli un'altra voce in «Tragitto: Mezzo abituale» | Scelta salvata; auto, mezzi, bici, a piedi | no |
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

## G05 CV e lettere (38 righe)

| id | pagina | elemento | prova | atteso | esterno |
|---|---|---|---|---|---|
| CV-01 | /profilo | Stile del CV (ATS / Moderno / Europass) | Scegli un'altra voce in «Stile del CV» | Scelta applicata; sceglie lo stile del CV | no |
| CV-02 | /profilo | Lingua del CV (Italiano / Inglese) | Scegli Inglese e genera il CV | CV in inglese fedele ai dati; usa l'AI | AI-cloud |
| CV-03 | /profilo | Genera CV (profilo) | Con profilo finto premi Genera CV | PDF del CV pronto; fedeltà verificata prima | AI-cloud |
| CV-04 | /profilo | Apri il PDF del CV | Premi «Apri il PDF del CV» | Apre l'anteprima del CV già fatto | no |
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
| CV-16 | /cv | CV versionati in «CV generati» | Genera il CV due volte e apri l'archivio | Due versioni elencate con data | no |
| CV-17 | /settings/candidature | Controlli di stile e clausola privacy nel CV | Scegli una clausola privacy e genera il CV | Clausola nel CV; controlli di stile senza token | no |
| CV-18 | /cv | Scarica PDF (CV pronto) | Premi «Scarica PDF» | Scarica il PDF generato | no |
| CV-19 | /cv | Scarica DOCX (CV pronto) | Premi «Scarica DOCX» | Scarica il DOCX generato | no |
| CV-20 | /cv | Titolo del CV | Cambia «Titolo del CV»; ricarica la pagina | Resta salvato; titolo professionale del CV | no |
| CV-21 | /cv | Profilo (testo di presentazione) | Cambia «Profilo»; ricarica la pagina | Resta salvato; testo di presentazione del CV | no |
| CV-22 | /cv | Competenze (vuoto = tutte) | Cambia «Competenze»; ricarica la pagina | Resta salvato; sceglie le competenze del CV | no |
| CV-23 | /cv | Punti di ogni esperienza (campi + Togli il punto + aggiungi) | Cambia «Punti di ogni esperienza»; ricarica la pagina | Resta salvato; modifica i punti elenco | no |
| CV-24 | /cv | Ordine delle sezioni (trascina) | Trascina una sezione del CV in un'altra posizione | Ordine salvato e visibile in anteprima | no |
| CV-25 | /cv | Mostra <sezione> | Attiva e disattiva «Mostra <sezione>»; ricarica | Lo stato resta; mostra/nasconde una sezione del CV | no |
| CV-26 | /cv | Foto nel CV | Attiva e disattiva «Foto nel CV»; ricarica | Lo stato resta; include la foto | no |
| CV-27 | /cv | Carica foto | Carica un file finto con «Carica foto» | Carica la foto del CV | no |
| CV-28 | /cv | Rafforza il CV (apri) | Con profilo finto premi e leggi le domande | Due domande sui punti vaghi; costo stimato mostrato | AI-cloud |
| CV-29 | /cv | Rafforza il CV: risposte alle domande + Continua | Rispondi con numeri finti e premi Continua | Punti proposti usano solo i numeri dati da te | AI-cloud |
| CV-30 | /cv | Rafforza il CV: Accetta (punto) | Premi «Rafforza il CV: Accetta» | Accetta un punto proposto | no |
| CV-31 | /cv | Rafforza il CV: Rifiuta (punto) | Premi «Rafforza il CV: Rifiuta» | Rifiuta un punto proposto | no |
| CV-32 | /cv | Rafforza il CV: Chiudi | Premi «Rafforza il CV: Chiudi» | Chiude il dialogo | no |
| CV-33 | /cv | Anteprima (si aggiorna mentre scrivi) | Apri la pagina e osserva «Anteprima» | Anteprima live del CV | no |
| CV-34 | /cv | Filtri online (ATS): Confronta con un annuncio (menu) | Scegli un'altra voce in «Filtri online: Confronta con un …» | Scelta applicata; sceglie annuncio o «Incolla il testo» | no |
| CV-35 | /cv | ATS: Testo dell'annuncio | Compila «ATS: Testo dell'annuncio» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| CV-36 | /cv | ATS: Controlla | Premi «ATS: Controlla» | Calcola la corrispondenza con l'annuncio | no |
| CV-37 | /cv | ATS: Lo so fare | Premi «ATS: Lo so fare» | Aggiunge una competenza mancante | no |
| CV-38 | /cv | Stato non salvato / Salvataggio automatico | Apri la pagina e osserva «Stato non salvato / Salvataggio …» | Salva le modifiche da solo | no |

## G06 Fonti (49 righe)

| id | pagina | elemento | prova | atteso | esterno |
|---|---|---|---|---|---|
| FON-01 | /annunci › Fonti | Cerca nuove fonti: Mansioni / Zona | Cambia mansione e zona, anche vuote | La scoperta usa i valori scelti; vuoti non rompono | no |
| FON-02 | /annunci › Fonti | Cerca nuove fonti (pulsante) | Con mansione e zona finte premi e attendi | Barra di avanzamento; proposte che restano al ricaricamento | AI-cloud |
| FON-03 | /annunci › Fonti | Aggiungi a mano: sito o pagina «lavora con noi» | Incolla un sito di prova e premi Aggiungi | Sito classificato: ATS, JSON-LD, ricetta o avviso email | AI-cloud |
| FON-04 | /annunci › Fonti | Cerca un'azienda per nome (ATS) | Compila «Cerca un'azienda per nome» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | rete |
| FON-05 | /annunci › Fonti | Risultato azienda ATS (clic) | Cerca un'azienda ATS nota e clicca | Fonte aggiunta e classificata | AI-cloud |
| FON-06 | /annunci › Fonti | Da sistemare: Reimpara | Su fonte da sistemare premi Reimpara | Nuova ricetta con costo e anteprima prima di salvare | AI-cloud |
| FON-07 | /annunci › Fonti | Da sistemare: Smetti di leggerlo | Premi «Da sistemare: Smetti di leggerlo» | Disattiva la lettura con AI | no |
| FON-08 | /annunci › Fonti | Apri Chiavi API / Apri Collegamenti (link) | Premi «Apri Chiavi API / Apri …» | Porta ai collegamenti da sistemare | no |
| FON-09 | /annunci › Fonti | Chiavi delle fonti e «Prova la chiave» dentro la scheda Fonti | Cerca nella scheda Fonti il campo chiave con prova | Chiave inseribile e provabile senza uscire dalla scheda | no |
| FON-10 | /annunci › Fonti | Fonti attive: interruttore Leggi <fonte> | Attiva e disattiva «Fonti attive: interruttore Leggi <fonte>»; ricarica | Lo stato resta; attiva/disattiva la fonte | no |
| FON-11 | /annunci › Fonti | Leggi con l'AI invece della ricetta | Accendi su una fonte, poi spegni | La fonte passa alla lettura AI e torna indietro | AI-cloud |
| FON-12 | /annunci › Fonti | Fonti attive: Elimina | Elimina una fonte aggiunta a mano | Fonte sparita dall'elenco | CANC |
| FON-13 | /annunci › Fonti | Recensioni (fonte) | Premi «Recensioni» | Apre l'elenco recensioni del dominio | no |
| FON-14 | /annunci › Fonti | Recensioni: Originale | Premi «Recensioni: Originale» | Apre la recensione originale | rete |
| FON-15 | /annunci › Fonti | Valuta recensioni | Premi su una fonte; conferma il costo se chiesto | Voti 1-10 e recensioni salvate per dominio | AI-cloud |
| FON-16 | /annunci › Fonti | Dati grezzi: Scarica JSON | Premi «Dati grezzi: Scarica JSON» | Scarica i dati dell'ultimo giro | no |
| FON-17 | /annunci › Fonti | Dati grezzi: Scarica HAR | Premi «Dati grezzi: Scarica HAR» | Scarica la traccia di rete | no |
| FON-18 | /annunci › Fonti | Dati grezzi: Cancella | Cancella i dati grezzi di una fonte | File grezzi tolti; link di scarico spariti | CANC |
| FON-19 | /annunci › Fonti | Proposte da confermare: Attiva | Premi «Proposte da confermare: Attiva» | Attiva una fonte proposta | rete |
| FON-20 | /annunci › Fonti | Proposte da confermare: Scarta | Scarta una fonte proposta | Proposta sparita e fonte cancellata | CANC |
| FON-21 | /annunci › Fonti | Dal tuo elenco: Mostra il tuo elenco | Premi «Dal tuo elenco: Mostra il …» | Apre l'elenco di siti | no |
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

## G07 Ricerca e annunci (77 righe)

| id | pagina | elemento | prova | atteso | esterno |
|---|---|---|---|---|---|
| AVV-46 | /importa | Salva in SearchJob (pagina bookmarklet) | Dal segnalibro salva un annuncio di prova | Annuncio analizzato e presente in Annunci | AI-cloud |
| AVV-47 | /importa | Riprova (importa) | Con salvataggio fallito premi Riprova | Il salvataggio si ripete senza doppioni | AI-cloud |
| AVV-48 | /importa | Apri l'annuncio (importa) | Premi «Apri l'annuncio» | Apre l'annuncio salvato negli Annunci | no |
| AVV-49 | /importa | Chiudi (importa) | Premi «Chiudi» | Chiude la finestra | no |
| IMP-01 | /importa | Salva in SearchJob (segnalibro da trascinare) | Trascina con «Salva in SearchJob» | Segnalibro da mettere nella barra preferiti | no |
| NAV-35 | palette (Ctrl K) | Ricerca veloce (campo palette) | Digita parte di un annuncio, azienda o contatto | Risultati misti in pochi istanti | no |
| NAV-36 | palette (Ctrl K) | Palette: Ricerca salvata: <nome> | Premi «Palette: Ricerca salvata: <nome>» | Apre Annunci con i filtri salvati | no |
| NAV-37 | palette (Ctrl K) | Palette: Avvia ricerca | Dalla palette lancia «Avvia ricerca» | Si apre Annunci e parte la ricerca | no |
| NAV-38 | palette (Ctrl K) | Palette: risultati annunci/aziende/contatti | Premi «Palette: risultati annunci/aziende/contatti» | Apre il risultato scelto (Invio) | no |
| ANN-01 | /annunci | Avvia ricerca | Premi con profilo finto e fonti di serie | Barra per fonte; annunci nuovi in cima con punteggio | AI-cloud |
| ANN-02 | /annunci | Aggiungi annuncio (apri) | Premi «Aggiungi annuncio» | Apre il dialogo per aggiungere un annuncio | no |
| ANN-03 | /annunci | Link dell'annuncio | Compila «Link dell'annuncio» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| ANN-04 | /annunci | Oppure incolla il testo | Compila «Oppure incolla il testo» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| ANN-05 | /annunci | Aggiungi (conferma annuncio) | Incolla link finto o testo d'annuncio e premi | Annuncio analizzato e valutato con punteggio | AI-cloud |
| ANN-06 | /annunci | Deduplica fuzzy titolo, azienda e luogo | Aggiungi due annunci quasi uguali | Un solo annuncio, nessun doppione | no |
| ANN-07 | /annunci | Controllo link attivo e annunci scaduti | Aggiungi annuncio finto con link morto | Segnato scaduto o link non attivo | rete |
| ANN-08 | /annunci | Ricerca in corso (stato) | Apri la pagina e osserva «Ricerca in corso» | Mostra l'avanzamento | no |
| ANN-09 | /annunci | Ricerche salvate (schede) | Apri la pagina e osserva «Ricerche salvate» | Apre una ricerca salvata | no |
| ANN-10 | /annunci | Azioni per la ricerca salvata (menu) | Apri «Azioni per la ricerca salvata» | Apre Rinomina/Aggiorna/Elimina | no |
| ANN-11 | /annunci | Rinomina (ricerca salvata) | Premi «Rinomina» | Cambia il nome | no |
| ANN-12 | /annunci | Aggiorna con i filtri attuali | Premi «Aggiorna con i filtri attuali» | Sovrascrive i filtri salvati | no |
| ANN-13 | /annunci | Elimina (ricerca salvata) | Elimina una ricerca salvata di prova | La scheda sparisce; gli annunci restano | CANC |
| ANN-14 | /annunci | Rinomina ricerca (finestra: Nome + Salva) | Apri la pagina e osserva «Rinomina ricerca» | Conferma il nuovo nome | no |
| ANN-15 | /annunci | Scheda Annunci / scheda Fonti | Apri la pagina e osserva «Scheda Annunci / scheda Fonti» | Alterna elenco annunci e gestione fonti | no |
| ANN-16 | /annunci | Vista Elenco / Mappa | Premi «Vista Elenco / Mappa» | Alterna elenco e mappa | no |
| ANN-17 | /annunci | Filtri di stato: Tutti, Sopra soglia, Nuovi, Salvati, Scartati | Apri la pagina e osserva «Filtri di stato: Tutti, Sopra …» | Filtra per stato (con conteggi) | no |
| ANN-18 | /annunci | Annunci scartati consultabili | Scarta un annuncio e apri il filtro «Scartati» | L'annuncio compare e si può ripristinare | no |
| ANN-19 | /annunci | Scarica Excel | Scarica Excel e apri il file | File con annunci e colonna «Letto con» | no |
| ANN-20 | /annunci | Scarica CSV | Scarica CSV e apri il file | File con annunci e colonna «Letto con» | no |
| ANN-21 | /annunci | Filtro Cerca (ruolo, azienda, parola) | Compila «Filtro Cerca» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| ANN-22 | /annunci | Filtro Luogo | Compila «Filtro Luogo» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| ANN-23 | /annunci | Filtro Tragitto max (min) | Compila «Filtro Tragitto max» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| ANN-24 | /annunci | Filtro Stipendio min (€ l'anno) | Compila «Filtro Stipendio min» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| ANN-25 | /annunci | Filtro Punteggio min | Compila «Filtro Punteggio min» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| ANN-26 | /annunci | Filtro Fonte | Scegli un'altra voce in «Filtro Fonte» | Scelta applicata; filtra per fonte | no |
| ANN-27 | /annunci | Filtro Solo remoto | Attiva e disattiva «Filtro Solo remoto»; ricarica | Lo stato resta; solo annunci da remoto | no |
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
| ANN-39 | /annunci | Punteggio 0-100 con motivi, lacune e soglia 70 | Apri il dettaglio di un annuncio valutato | Punteggio, motivi e lacune; «Sopra soglia» da 70 | no |
| ANN-40 | /annunci | Chiudi dettaglio / tasto Esc | Premi «Chiudi dettaglio / tasto Esc» | Chiude il pannello | no |
| ANN-41 | /annunci | Candidatura veloce | Su annuncio finto con email di prova premi «Candidatura veloce», controlla la finestra, poi «Conferma» | Al clic si apre «Confermi l'invio?» con destinatario, oggetto, testo e CV allegato, nessuna email; con «Conferma» email al solo destinatario di prova | INVIO |
| ANN-42 | /annunci | Candidati (verifica) (annuncio sospetto) | Su annuncio finto segnalato truffa premi, leggi l'avviso, poi «Conferma e invia comunque» | Avviso truffa visibile; dopo la conferma si apre «Confermi l'invio?»; invio solo con «Conferma» e solo al destinatario di prova | INVIO |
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
| ANN-60 | /annunci | Mappa: legenda e marcatori | Apri la pagina e osserva «Mappa: legenda e marcatori» | Mostra gli annunci sulla mappa | rete |
| ANN-61 | /annunci | Mappa: Mostra le aziende | Attiva e disattiva «Mappa: Mostra le aziende»; ricarica | Lo stato resta; aggiunge le aziende alla mappa | rete |
| ANN-62 | /annunci | Mappa: marcatore/annuncio | Premi «Mappa: marcatore/annuncio» | Apre l'annuncio | no |
| ANN-63 | /annunci | Mappa: Apri Aziende | Premi «Mappa: Apri Aziende» | Porta a /aziende | no |
| ANN-64 | /annunci | Confronto annunci (pagina) | Apri il confronto con 2-3 annunci | Tabella di confronto affiancata | AI-cloud |
| ANN-65 | /annunci | Confronto: Chiedi all'AI | Premi nel confronto di 2 annunci | Motivazione dell'AI su quale scegliere | AI-cloud |
| ANN-66 | /annunci | Confronto: titolo annuncio (link) | Premi «Confronto: titolo annuncio» | Torna agli Annunci | no |
| ANN-67 | /annunci | Confronto: Annunci (link) | Premi «Confronto: Annunci» | Torna a /annunci | no |
| ANN-68 | API | Ricerche suggerite e lacune ricorrenti | Chiama suggestions e gaps su profilo finto | Suggerimenti di ricerca e lacune elencati | no |

## G08 Aziende e contatti (46 righe)

| id | pagina | elemento | prova | atteso | esterno |
|---|---|---|---|---|---|
| NAV-39 | palette (Ctrl K) | Palette: Nuovo contatto | Premi «Palette: Nuovo contatto» | Apre Contatti con il modulo nuovo | no |
| AZI-01 | /aziende | Scheda Trova | Apri la pagina e osserva «Scheda Trova» | Cerca aziende vicine | no |
| AZI-02 | /aziende | Scheda Da inviare | Apri la pagina e osserva «Scheda Da inviare» | Candidature spontanee preparate | no |
| AZI-03 | /aziende | Scheda Da contattare a mano | Apri la pagina e osserva «Scheda Da contattare a mano» | Aziende senza email | no |
| AZI-04 | /aziende | Settore | Scegli un'altra voce in «Settore» | Scelta applicata; sceglie il settore | no |
| AZI-05 | /aziende | Raggio | Compila «Raggio» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| AZI-06 | /aziende | Trova aziende | Premi «Trova aziende» | Cerca aziende vicine | rete |
| AZI-07 | /aziende | Aziende anche da Google Places (chiave personale) | Salva la chiave Places e cerca aziende | Aziende anche da Places; tetto richieste mensile | rete |
| AZI-08 | /aziende | Seleziona <azienda> | Attiva e disattiva «Seleziona <azienda>»; ricarica | Lo stato resta; sceglie le aziende da contattare | no |
| AZI-09 | /aziende | Prepara selezionate | Con modo a conferma, scegli 3 aziende finte e premi | Bozze in «Da inviare»; nulla parte da solo | INVIO |
| AZI-10 | /aziende | Valuta reputazione | Seleziona aziende e premi; conferma il costo | Voto e recensioni per azienda | AI-cloud |
| AZI-11 | /aziende | Da inviare: Approva <azienda> | Attiva e disattiva «Da inviare: Approva <azienda>»; ricarica | Lo stato resta; approva ogni lettera | no |
| AZI-12 | /aziende | Da inviare: Anteprima della lettera | Apri la pagina e osserva «Da inviare: Anteprima della lettera» | Mostra la lettera | no |
| CAND-01 | /aziende | Invia selezionate | Approva una bozza verso dominio proprio e premi | Bozza in coda; parte al giro di un minuto | INVIO |
| AZI-13 | /candidature | Spontanee: etichetta «Spontanea» e invii distanziati | Dopo l'invio guarda l'elenco candidature | Etichetta «Spontanea»; un invio per giro, 3-12 minuti | INVIO |
| AZI-14 | /aziende | Da contattare a mano: esito (pulsanti) | Premi «Da contattare a mano: esito» | Segna l'esito del contatto manuale | no |
| AZI-15 | /aziende | Blocca azienda | Premi «Blocca azienda» | Esclude l'azienda dai contatti | no |
| AZI-16 | /aziende | Trova contatti dell'azienda | Premi «Trova contatti dell'azienda» | Cerca referenti dell'azienda | rete |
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

## G09 Candidature e invii (50 righe)

| id | pagina | elemento | prova | atteso | esterno |
|---|---|---|---|---|---|
| PROF-60 | /profilo | Storie per i colloqui: Nuova storia | Premi «Storie per i colloqui: Nuova …» | Aggiunge una storia vuota | no |
| PROF-61 | /profilo | Storie: Proponi storie (AI) | Premi con scheda finta | Storie STAR proposte da confermare | AI-cloud |
| PROF-62 | /profilo | Storia: campi titolo e parti | Cambia «Storia: campi titolo e parti»; ricarica la pagina | Resta salvato; modifica la storia | no |
| PROF-63 | /profilo | Storia: Conferma storia | Premi «Storia: Conferma storia» | Segna la storia come confermata | no |
| PROF-64 | /profilo | Storia: Elimina | Elimina una storia STAR finta | Storia cancellata | CANC |
| CAND-02 | /candidature | Vista: Elenco / Bacheca / Risultati / Offerte | Apri la pagina e osserva «Vista: Elenco / Bacheca / …» | Cambia vista delle candidature | no |
| CAND-03 | /candidature | Registro delle attività (link) | Premi «Registro delle attività» | Porta al registro in /obblighi | no |
| CAND-04 | /candidature | Confronta offerte (N) / Vedi l'offerta | Premi «Confronta offerte / Vedi l'offerta» | Porta a /offerte | no |
| CAND-05 | /candidature | Serve il tuo intervento (banner): Riprova | Con candidatura bloccata di prova, premi Riprova | Prepara di nuovo e si apre «Confermi l'invio?»; nessun invio senza «Conferma»; esito nel registro | INVIO |
| CAND-06 | /candidature | Banner: Non è arrivata: invia di nuovo | Su candidatura di prova «potrebbe essere già stata inviata», premi «Non è arrivata: invia di nuovo» | Si apre «Confermi l'invio?»; il reinvio parte solo con «Conferma», una sola volta | INVIO |
| CAND-07 | /candidature | Banner: Conferma e invia comunque | Con avviso di rischio finto, premi; destinatario di prova | Dopo la conferma del rischio si apre «Confermi l'invio?»; invio solo con «Conferma», registrato; nessun doppio invio | INVIO |
| CAND-08 | /candidature | Banner: Allega e invia (documento d'identità) | Solo con documento finto: conferma ogni volta | Il documento finto compare tra gli allegati dell'anteprima; parte solo con «Conferma», mai senza conferma | INVIO |
| CAND-09 | /candidature | Elenco: Conferma invio | Su candidatura «Da confermare» finta (modalità Con approvazione), premi Conferma invio | Invio una sola volta; stato Inviata (modalità Con approvazione invariata dal 05/12/2026) | INVIO |
| CAND-10 | /candidature | Blocco doppi invii sempre attivo | Premi due volte «Conferma» nella stessa anteprima finta, poi di nuovo «Candidatura veloce» sullo stesso annuncio | Un solo invio; il secondo clic non invia; «Candidatura veloce» riapre la stessa anteprima | INVIO |
| CAND-11 | /settings/candidature | Limiti di invio: tetto giornaliero e punteggio minimo | Imposta tetto 1 e prova due invii di prova | Il secondo invio è bloccato dal limite anche da «Conferma»: la finestra mostra il motivo e l'anteprima resta | INVIO |
| CAND-42 | /annunci, / e /candidature | Finestra «Confermi l'invio?»: Conferma / Annulla | Premi «Candidatura veloce» su annunci finti (email e modulo): controlla l'attesa, poi destinatario, oggetto, testo, allegati (nome e tipo, CV scaricabile) e, per il modulo, file caricati e dati compilati; premi Annulla, poi Esc, poi riapri e premi «Conferma» | La finestra si apre subito nella stessa pagina; Annulla, Esc e la X non inviano nulla (stato «Da inviare» in Oggi e Bacheca), un clic fuori non la chiude; «Conferma» invia proprio ciò che la finestra mostra, una volta, e mostra l'esito; se non parte, il motivo resta nella finestra | INVIO |
| CAND-43 | /candidature | Elenco: Rivedi e invia (stato Da inviare) | Su candidatura «Da inviare» finta, premi Rivedi e invia | Riapre la stessa anteprima, senza nuovo costo AI; invio solo con «Conferma» | INVIO |
| CAND-12 | /candidature | «Serve il tuo intervento» con motivo | Provoca un blocco finto (CAPTCHA, domanda nuova, fedeltà) | Banner con motivo chiaro e azione possibile | no |
| CAND-13 | /candidature | Elenco: Dettagli | Premi «Elenco: Dettagli» | Apre il pannello della candidatura | no |
| CAND-14 | /candidature | Bacheca: Trascina candidatura | Trascina una candidatura finta in un'altra colonna | Stato aggiornato e registrato | no |
| CAND-15 | /candidature | Bacheca: Sposta in… | Scegli un'altra voce in «Bacheca: Sposta in…» | Scelta salvata; cambia lo stato senza trascinare | no |
| CAND-16 | /candidature | Bacheca: Dettagli | Premi «Bacheca: Dettagli» | Apre il pannello | no |
| CAND-17 | /candidature | Bacheca: Mostra (colonna lunga) | Premi «Bacheca: Mostra» | Espande la colonna | no |
| CAND-18 | /candidature | Dettaglio: Stato (menu) | Scegli un'altra voce in «Dettaglio: Stato» | Scelta salvata; cambia lo stato | no |
| CAND-19 | /candidature | Dettaglio: Data e ora del colloquio / Luogo | Cambia «Dettaglio: Data e ora del …»; ricarica la pagina | Resta salvato; fissa il colloquio | no |
| CAND-20 | /candidature | Dettaglio: Salva colloquio | Premi «Dettaglio: Salva colloquio» | Salva il colloquio | no |
| CAND-21 | /candidature | Dettaglio: Scarica evento calendario | Premi «Dettaglio: Scarica evento calendario» | Scarica il file .ics | no |
| CAND-22 | /candidature | Dettaglio: Registro (voce con schermata) | Premi «Dettaglio: Registro» | Apre la schermata dell'invio | no |
| CAND-23 | /settings/candidature | Audit di cosa è stato inviato, a chi e quando | Cerca un registro degli invii fuori dal singolo dettaglio | Elenco unico di invii con destinatario e data | no |
| CAND-24 | /candidature | Sollecito: testo + Invia sollecito | Su candidatura inviata di prova, premi; destinatario di prova | Sollecito partito una volta; il secondo clic è rifiutato | INVIO |
| CAND-25 | /candidature | Preparazione al colloquio: Prepara | Su candidatura finta premi Prepara | Domande e risposte preparate, rileggibili dopo | AI-cloud |
| AI-01 | /candidature | Simula il colloquio (apri) | Premi «Simula il colloquio» | Apre la simulazione guidata | no |
| AI-02 | /candidature | Simulazione: Inizia | Su candidatura finta avvia la simulazione | L'intervistatore fa la prima domanda | AI-cloud |
| AI-03 | /candidature | Simulazione: La tua risposta + invio | Rispondi a 2 domande simulate | Domande successive e riscontro finale | AI-cloud |
| CAND-26 | /candidature | Riflessione dopo il colloquio: Storie usate + Salva la riflessione | Cambia «Riflessione dopo il colloquio: Storie …»; ricarica la pagina | Resta salvato; registra com'è andato il colloquio | no |
| CAND-27 | /candidature | CV usato: parole chiave aggiunte | Apri la pagina e osserva «CV usato: parole chiave aggiunte» | Mostra il CV della candidatura | no |
| CAND-28 | /candidature | Offerte: Modifica <azienda> | Premi «Offerte: Modifica <azienda>» | Apre il modulo dell'offerta | no |
| CAND-29 | /candidature | Offerta: campi (RAL, benefit, ferie...) + Salva / Annulla | Cambia «Offerta: campi + Salva / …»; ricarica la pagina | Resta salvato; registra le condizioni offerte | no |
| CAND-30 | /candidature | Offerte: Prepara risposta | Premi «Offerte: Prepara risposta» | Apre la bozza di risposta | no |
| AI-04 | /candidature | Negoziazione: Scrivi con l'AI | Su offerta finta premi Scrivi con l'AI | Bozza di risposta, non inviata | AI-cloud |
| CAND-31 | /candidature | Negoziazione: La tua risposta (campo) | Cambia «Negoziazione: La tua risposta»; ricarica la pagina | Resta salvato; scrive o modifica la risposta | no |
| CAND-32 | /candidature | Negoziazione: Copia | Premi «Negoziazione: Copia» | Copia la risposta | no |
| CAND-33 | /candidature | Negoziazione: Chiudi | Premi «Negoziazione: Chiudi» | Chiude il pannello | no |
| CAND-34 | /candidature | Risposta: Oggetto + Invia | Rispondi a un contatto di prova con oggetto compilato | Email inviata; nessuna bozza AI parte da sola | INVIO |
| CAND-35 | /candidature | Offerte: calcola tempi di viaggio | Premi «Offerte: calcola tempi di viaggio» | Calcola i tempi su strada | rete |
| IMP-02 | /settings/candidature | Candidature: Posta - Indirizzo email, Servizio email, impostazioni manuali (SMTP, porta, cartella, IMAP) + Salva account | Cambia «Candidature: Posta - Indirizzo email, …»; ricarica la pagina | Resta salvato; configura la posta delle candidature | no |
| IMP-03 | /settings/candidature | Posta: Verifica | Premi «Posta: Verifica» | Verifica l'account email | rete |
| IMP-04 | /settings/candidature | Posta: Invia prova | Con account di prova premi Invia prova | Email di prova ricevuta nella propria casella | INVIO |
| IMP-05 | /settings/candidature | Posta: guida Gmail (password per app, 3 passi) | Apri la pagina e osserva «Posta: guida Gmail» | Istruzioni per Gmail | no |
| CAND-36 | API | Modalità di candidatura Manuale, Con approvazione, Automatica | Cambia apply_mode del profilo via API e premi «Candidatura veloce» su un modulo finto | Manuale: anteprima, il modulo si compila e si invia solo con «Conferma»; Con approvazione: si compila e attende «Conferma invio»; Automatica: anche lei apre l'anteprima | INVIO |

## G10 AI e Assistente (57 righe)

| id | pagina | elemento | prova | atteso | esterno |
|---|---|---|---|---|---|
| NAV-40 | palette (Ctrl K) | Palette: Apri l'assistente | Premi «Palette: Apri l'assistente» | Apre il pannello Assistente | no |
| NAV-41 | tutte le pagine | Assistente (bottone in alto) | Premi «Assistente» | Apre/chiude il pannello Assistente | no |
| AI-05 | pannello Assistente | Assistente: Chiedi qualcosa… + Invia | Scrivi una domanda sui tuoi annunci finti | Risposta in streaming con strumenti di sola lettura | AI-cloud |
| AI-06 | pannello Assistente | Assistente: Nuova conversazione | Premi «Assistente: Nuova conversazione» | Apre una nuova chat | no |
| AI-07 | pannello Assistente | Assistente: proposte dell'assistente (conferma azione) | Chiedi di candidarti a annuncio finto; conferma proposta | Dopo il tuo clic prepara l'anteprima (avviso «Anteprima pronta» con «Apri»); l'invio parte solo da «Conferma» in Candidature | INVIO |
| AI-08 | pannello Assistente | Assistente: Sviluppo (interruttore, solo modalità sviluppatore) | Premi «Assistente: Sviluppo» | Alterna chat e modifiche all'app | no |
| IMP-06 | pannello Assistente | Modifiche all'app: Cosa vuoi cambiare? + Chiedi la modifica | Con modalità sviluppatore accesa chiedi una modifica banale | Un agente prepara la modifica in una copia, con diff | AI-cloud |
| IMP-07 | pannello Assistente | Modifica: Scarta | Scarta una modifica all'app non applicata | Copia di lavoro cancellata | CANC |
| IMP-08 | pannello Assistente | Modifica: dettagli (Cosa ha fatto l'agente) | Apri la pagina e osserva «Modifica: dettagli» | Mostra il lavoro dell'agente | no |
| IMP-09 | /settings/ai | Chiavi AI: Aggiungi chiave | Premi «Chiavi AI: Aggiungi chiave» | Apre il modulo chiave | no |
| IMP-10 | /settings/ai | Nuova chiave: Servizio (ricerca), campi, Indirizzo, Nome | Scegli un servizio e compila i campi con dati finti | Il modulo mostra i campi giusti per quel servizio | no |
| IMP-11 | /settings/ai | Nuova chiave: Verifica | Premi «Nuova chiave: Verifica» | Prova la chiave presso il servizio | rete |
| AI-09 | /settings/ai | Verifica chiave: avviso su provider sbagliato | Incolla una chiave Anthropic nel provider sbagliato | Avviso «Sembra una chiave Anthropic»; modelli con icone | rete |
| IMP-12 | /settings/ai | Nuova chiave: Salva | Premi «Nuova chiave: Salva» | Salva la chiave nella cassaforte | no |
| IMP-13 | /settings/ai | Chiave: Verifica di nuovo | Premi «Chiave: Verifica di nuovo» | Rifà la verifica e i modelli offerti | rete |
| IMP-14 | /settings/ai | Chiave: Credito caricato (€) + Ho ricaricato | Cambia «Chiave: Credito caricato + Ho …»; ricarica la pagina | Resta salvato; registra il credito | no |
| IMP-15 | /settings/ai | Chiave: Nome | Cambia «Chiave: Nome»; ricarica la pagina | Resta salvato; rinomina la chiave | no |
| IMP-16 | /settings/ai | Chiave: Usa per prima | Premi «Chiave: Usa per prima» | La mette come prima scelta | no |
| IMP-17 | /settings/ai | Chiave: Apri la console | Premi «Chiave: Apri la console» | Apre la console del provider | rete |
| IMP-18 | /settings/ai | Chiave: Elimina / Eliminare la chiave? Elimina / Annulla | Elimina una chiave di prova e conferma | Chiave tolta dalla cassaforte dopo conferma | CANC |
| IMP-19 | /settings/ai | Chiave: espandi riga | Premi «Chiave: espandi riga» | Mostra i dettagli e i modelli | no |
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
| IMP-20 | /settings/avanzate | Modalità sviluppatore | Attiva e disattiva «Modalità sviluppatore»; ricarica | Lo stato resta; abilita le modifiche all'app dall'assistente | no |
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

## G11 Connettori, plugin e MCP (43 righe)

| id | pagina | elemento | prova | atteso | esterno |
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

## G12 Organizzazione (59 righe)

| id | pagina | elemento | prova | atteso | esterno |
|---|---|---|---|---|---|
| NAV-42 | palette (Ctrl K) | Palette: Registro delle attività di ricerca | Premi «Palette: Registro delle attività di …» | Apre Obblighi sul registro | no |
| NAV-43 | palette (Ctrl K) | Palette: Apri gli appunti | Premi «Palette: Apri gli appunti» | Apre il pannello Appunti | no |
| NAV-44 | tutte le pagine | Appunti (bottone in alto) | Premi «Appunti» | Apre/chiude il pannello Appunti | no |
| NAV-45 | tutte le pagine | Notifiche (campanella) | Premi «Notifiche» | Elenco notifiche non lette | no |
| NAV-46 | tutte le pagine | Segna come letta (notifica) | Premi «Segna come letta» | Segna letta e apre la pagina collegata | no |
| NAV-47 | tutte le pagine | Segna tutte come lette | Premi «Segna tutte come lette» | Svuota la campanella | no |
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
| DASH-11 | / | Migliori annunci nuovi: Candidatura veloce | Su un annuncio finto con email di prova premi «Migliori annunci nuovi: Candidatura veloce», poi Annulla | Si apre subito «Confermi l'invio?» nel Pannello, senza passare dagli Annunci; con Annulla non parte nulla | INVIO |
| DASH-12 | / | Migliori annunci nuovi: Avvia la ricerca | Premi «Migliori annunci nuovi: Avvia la …» | Porta a /annunci | no |
| DASH-13 | / | Andamento (grafico) | Apri la pagina e osserva «Andamento» | Trend annunci, pertinenti, candidature | no |
| DASH-14 | / | Errori: espandi | Premi «Errori: espandi» | Mostra gli errori recenti | no |
| DASH-15 | / | Errori: Tutti gli errori | Premi «Errori: Tutti gli errori» | Porta a /errori | no |
| DASH-16 | / | Totali con confronto al periodo precedente | Apri la pagina e osserva «Totali con confronto al periodo …» | Mostra i totali | no |
| ORG-01 | /profilo | Corsi gratuiti: Cerca corsi | Premi «Corsi gratuiti: Cerca corsi» | Cerca corsi gratuiti/finanziati online | rete |
| ORG-02 | /profilo | Corsi: Riassumi con l'AI | Premi su un corso trovato | Riassunto della pagina del corso | AI-cloud |
| ORG-03 | /profilo | Corsi: Segna come fatto | Premi «Corsi: Segna come fatto» | Registra il corso come seguito | no |
| ORG-04 | /profilo | Corsi: link alla pagina | Premi «Corsi: link alla pagina» | Apre il sito del corso | rete |
| ORG-05 | /profilo | Ruoli vicini: Aggiungi alle preferenze | Premi «Ruoli vicini: Aggiungi alle preferenze» | Aggiunge un ruolo simile alle preferenze | no |
| ORG-06 | /profilo | Ruoli vicini (elenco) | Apri la pagina e osserva «Ruoli vicini» | Mostra ruoli affini (ESCO) | no |
| ORG-07 | /profilo | Ruoli vicini: link ESCO | Premi «Ruoli vicini: link ESCO» | Apre il sito europeo ESCO | rete |
| ORG-08 | /profilo | Revisione profilo LinkedIn: tre campi + Chiedi la revisione | Compila i tre campi finti e chiedi la revisione | Titolo, Informazioni e competenze proposti | AI-cloud |
| ORG-09 | /profilo | Revisione LinkedIn: Copia | Premi «Revisione LinkedIn: Copia» | Copia il testo proposto | no |
| ORG-10 | /annunci | Dagli appunti (annuncio): Apri negli appunti | Premi «Dagli appunti: Apri negli appunti» | Apre gli Appunti sul collegamento | no |
| ORG-11 | /annunci | Dagli appunti: Elimina collegamento | Elimina un collegamento di appunto | Sparisce solo il collegamento; l'appunto resta | CANC |
| CAND-37 | /candidature | Risultati: intestazioni ordinabili (Gruppo, Tempo medio, ...) | Premi «Risultati: intestazioni ordinabili» | Ordina la tabella per colonna | no |
| CAND-38 | /candidature | Risultati: Raggruppa per | Scegli un'altra voce in «Risultati: Raggruppa per» | Scelta applicata; cambia il raggruppamento | no |
| CAND-39 | /candidature | Risultati: Proposte - Applica | Premi «Risultati: Proposte - Applica» | Applica un suggerimento | no |
| CAND-40 | /candidature | Risultati: Proposte - Ignora | Premi «Risultati: Proposte - Ignora» | Ignora un suggerimento | no |
| CAND-41 | /candidature | Risultati: Proposte - Annulla | Premi «Risultati: Proposte - Annulla» | Annulla un suggerimento applicato | no |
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

## G13 Impostazioni (88 righe)

| id | pagina | elemento | prova | atteso | esterno |
|---|---|---|---|---|---|
| IMP-23 | tutte le pagine | Banner aggiornamento: Vedi le novità e aggiorna | Premi «Banner aggiornamento: Vedi le novità …» | Porta a Impostazioni per aggiornare | no |
| IMP-24 | tutte le pagine | Banner aggiornamento fallito: Chiudi | Premi «Banner aggiornamento fallito: Chiudi» | Nasconde l'errore di aggiornamento | no |
| NAV-48 | /settings/generale | Tema chiaro/scuro | Cerca un selettore del tema nelle impostazioni | Selettore chiaro e scuro presente e funzionante | no |
| IMP-25 | /settings | Cerca nelle impostazioni | Compila «Cerca nelle impostazioni» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| IMP-26 | /settings | Menu sezioni: Generale | Premi «Menu sezioni: Generale» | Apre /settings/generale | no |
| IMP-27 | /settings | Menu sezioni: Account e sicurezza | Premi «Menu sezioni: Account e sicurezza» | Apre /settings/sicurezza | no |
| IMP-28 | /settings | Menu sezioni: Intelligenza artificiale | Premi «Menu sezioni: Intelligenza artificiale» | Apre /settings/ai | no |
| IMP-29 | /settings | Menu sezioni: Sistema | Premi «Menu sezioni: Sistema» | Apre /settings/sistema | no |
| IMP-30 | /settings | Menu sezioni: Ricerca annunci | Premi «Menu sezioni: Ricerca annunci» | Apre /settings/ricerca | no |
| IMP-31 | /settings | Menu sezioni: Candidature | Premi «Menu sezioni: Candidature» | Apre /settings/candidature | no |
| IMP-32 | /settings | Menu sezioni: Connettori e plugin | Premi «Menu sezioni: Connettori e plugin» | Apre /settings/connettori | no |
| IMP-33 | /settings | Menu sezioni: Notifiche | Premi «Menu sezioni: Notifiche» | Apre /settings/notifiche | no |
| IMP-34 | /settings | Menu sezioni: Avanzate | Premi «Menu sezioni: Avanzate» | Apre /settings/avanzate | no |
| IMP-35 | /settings | Torna alle impostazioni (mobile) | Premi «Torna alle impostazioni» | Torna all'elenco sezioni | no |
| IMP-36 | /settings/generale | Mostra dettagli tecnici | Attiva e disattiva «Mostra dettagli tecnici»; ricarica | Lo stato resta; mostra token, scheda Sviluppo, stato sistema | no |
| IMP-37 | /settings/generale | Scorciatoie da tastiera (interruttore) | Attiva e disattiva «Scorciatoie da tastiera»; ricarica | Lo stato resta; attiva/disattiva le scorciatoie (Ctrl K resta) | no |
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
| IMP-51 | /settings/ricerca | Ricerca: Soglia di punteggio | Cambia «Ricerca: Soglia di punteggio»; ricarica la pagina | Resta salvato; soglia dei migliori annunci | no |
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
| IMP-62 | /settings/ricerca | Ricerca: Annuncio vecchio dopo (giorni) | Cambia «Ricerca: Annuncio vecchio dopo»; ricarica la pagina | Resta salvato; età oltre cui perde punti | no |
| IMP-63 | /settings/ricerca | Ricerca: Punti tolti a un annuncio vecchio | Cambia «Ricerca: Punti tolti a un …»; ricarica la pagina | Resta salvato; malus per annuncio vecchio | no |
| IMP-64 | /settings/ricerca | Ricerca: Ripubblicazioni per l'etichetta «ripubblicato» | Cambia «Ricerca: Ripubblicazioni per l'etichetta «ripubblicato»»; ricarica la pagina | Resta salvato; soglia di ripubblicazioni | no |
| IMP-65 | /settings/ricerca | Ricerca: Punti tolti a un annuncio ripubblicato | Cambia «Ricerca: Punti tolti a un …»; ricarica la pagina | Resta salvato; malus per ripubblicato | no |
| IMP-66 | /settings/ricerca | Ricerca: Punteggio massimo con un requisito mancante | Cambia «Ricerca: Punteggio massimo con un …»; ricarica la pagina | Resta salvato; tetto con requisito mancante | no |
| IMP-67 | /settings/ricerca | Ricerca: Punti tolti sotto i minimi contrattuali | Cambia «Ricerca: Punti tolti sotto i …»; ricarica la pagina | Resta salvato; malus sotto i minimi | no |
| IMP-68 | /settings/ricerca | Ricerca: Server dei percorsi (OSRM) | Cambia «Ricerca: Server dei percorsi»; ricarica la pagina | Resta salvato; server dei tragitti | no |
| IMP-69 | /settings/ricerca | Ricerca: Punti in più per gli annunci L. 68/99 compatibili | Cambia «Ricerca: Punti in più per …»; ricarica la pagina | Resta salvato; bonus categoria protetta | no |
| IMP-70 | /settings/ricerca | Ricerca: Annuncio senza scadenza (punti in meno) | Cambia «Ricerca: Annuncio senza scadenza»; ricarica la pagina | Resta salvato; malus senza scadenza | no |
| IMP-71 | /settings/ricerca | Ricerca: Pagina senza dati strutturati (punti in meno) | Cambia «Ricerca: Pagina senza dati strutturati»; ricarica la pagina | Resta salvato; malus senza dati strutturati | no |
| IMP-72 | /settings/ricerca | Ricerca: Non più sul sito dell'azienda (punti in meno) | Cambia «Ricerca: Non più sul sito …»; ricarica la pagina | Resta salvato; malus annuncio sparito | no |
| IMP-73 | /settings/ricerca | Ricerca: Stesso testo in più città (punti in meno) | Cambia «Ricerca: Stesso testo in più …»; ricarica la pagina | Resta salvato; malus multi-città | no |
| IMP-74 | /settings/ricerca | Ricerca: Prefiltro prima della valutazione AI | Attiva e disattiva «Ricerca: Prefiltro prima della valutazione …»; ricarica | Lo stato resta; salta l'AI per annunci poco affini | no |
| IMP-75 | /settings/ricerca | Ricerca: Soglia di affinità (%) | Cambia «Ricerca: Soglia di affinità»; ricarica la pagina | Resta salvato; soglia del prefiltro | no |
| IMP-76 | /settings/ricerca | Ricerca: Gestisci le fonti (link a Annunci › Fonti) | Premi «Ricerca: Gestisci le fonti» | Porta alle fonti | no |
| IMP-77 | /settings/candidature | Candidature: Massimo candidature al giorno | Cambia «Candidature: Massimo candidature al giorno»; ricarica la pagina | Resta salvato; tetto giornaliero | no |
| IMP-78 | /settings/candidature | Candidature: Punteggio minimo per candidarsi | Cambia «Candidature: Punteggio minimo per candidarsi»; ricarica la pagina | Resta salvato; punteggio minimo | no |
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
| IMP-100 | /settings/avanzate | Avanzate: Utenti (gestione) | Premi «Avanzate: Utenti» | Rimanda a /admin | no |
| IMP-101 | /settings/avanzate | Avanzate (sezione apribile nei gruppi) | Apri la pagina e osserva «Avanzate» | Mostra campi avanzati | no |
| IMP-102 | /settings/candidature | Posta/Connettori: spostati in Collegamenti (link) | Premi «Posta/Connettori: spostati in Collegamenti» | Rimanda a /collegamenti | no |
| IMP-103 | /admin | Aggiungi utente (apri) | Premi «Aggiungi utente» | Apre il modulo | no |
| IMP-104 | /admin | Aggiungi utente: Email, Nome, Password, Conferma, Amministratore, Attivo + Salva | Solo multiutente: crea utente con email finta | Utente creato; email di benvenuto se SMTP configurato | INVIO |
| IMP-105 | /admin | Azioni per <utente> (menu) | Apri «Azioni per <utente>» | Apre Modifica/Elimina | no |
| IMP-106 | /admin | Modifica utente (finestra) | Apri la pagina e osserva «Modifica utente» | Modifica dati, password, ruoli | no |
| IMP-107 | /admin | Tabella utenti (Nome, Email, Ruolo, Stato) | Apri la pagina e osserva «Tabella utenti» | Elenco utenti | no |
| IMP-108 | /componenti | Catalogo dei componenti grafici (pulsanti, campi, schede, conteggio) | Apri la pagina e osserva «Catalogo dei componenti grafici» | Vetrina dei componenti, nessun effetto sui dati | no |
| IMP-109 | /componenti | Componenti: Aumenta contatore (CountUp) | Premi «Componenti: Aumenta contatore» | Prova dell'animazione numerica | no |

## G14 Lavori pianificati (27 righe)

| id | pagina | elemento | prova | atteso | esterno |
|---|---|---|---|---|---|
| NAV-49 | tutte le pagine | Attività (bottone in alto) | Premi «Attività» | Mostra i lavori in corso e quelli non riusciti | no |
| NAV-50 | tutte le pagine | Riprova lavoro non riuscito (Attività) | Premi «Riprova lavoro non riuscito» | Rilancia un lavoro fallito | no |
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
| PIAN-14 | /errori | Pulizia azioni vecchie (actions.service.daily_cleanup) | Attendi il giro giornaliero e guarda le azioni vecchie | Azioni oltre il limite cancellate | CANC |
| PIAN-15 | /preferenze | Prezzi carburante (commute.fuel.poll_fuel) | Con routing attivo attendi il giro giornaliero | Rilevazione settimanale dei prezzi scaricata | rete |
| PIAN-16 | Notifiche | Avviso «prima scelta» agli admin (ai.first_choice_view.poll) | Da admin senza scelta foto e siti attendi | Notifica sulla scelta dei modelli per foto e siti | no |
| PIAN-17 | /settings/sistema | Controllo aggiornamenti (updates.service.poll_updates) | Avvia con avvia.ps1 e attendi controllo e 6 ore | git fetch e avviso se c'è una versione nuova | rete |
| PIAN-18 | Annunci | Rilascio del modello locale (affinity.model.release_idle) | Usa «Annunci simili» e attendi 10 minuti | Il modello locale è liberato dalla memoria | no |
| PIAN-19 | /profilo | Lettera rigenerata (letter.refresh) | Aggiungi un documento e attendi | Lettera del profilo rigenerata da sola | AI-cloud |
| PIAN-20 | /profilo | CV rigenerato (cv.refresh) | Aggiungi un documento e attendi | CV rigenerato come versione nuova | AI-cloud |
| PIAN-21 | /profilo | Verifiche sulla scheda (profile.checks) | Modifica la scheda e attendi | Osservazioni del Revisore aggiornate | AI-cloud |
| PIAN-22 | /candidature | Compilazione modulo web (application.form) | Con modulo finto e modo con approvazione, avvia | Modulo compilato con schermata, senza invio | INVIO |
| PIAN-23 | avvio | Recupero dei lavori interrotti all'avvio | Ferma il server durante un lavoro e riavvia | Il lavoro riparte o è segnato non riuscito | no |

## G15 Monitor ed errori degli agenti (48 righe)

| id | pagina | elemento | prova | atteso | esterno |
|---|---|---|---|---|---|
| NAV-53 | tutte le pagine | Errori (bottone in alto con badge) | Premi «Errori» | Apre /errori | no |
| MON-01 | /errori | Scheda Agenti AI dell'app | Apri la pagina e osserva «Scheda Agenti AI dell'app» | Errori dei ruoli AI | no |
| MON-02 | /errori | Scheda Sviluppo (solo con dettagli tecnici) | Apri la pagina e osserva «Scheda Sviluppo» | Registro errori di sviluppo | no |
| MON-03 | /errori | Livello (Tutti i livelli ...) | Scegli un'altra voce in «Livello» | Scelta applicata; filtra per gravità | no |
| MON-04 | /errori | Stato: Tutti / Aperti / Risolti | Apri la pagina e osserva «Stato: Tutti / Aperti / …» | Filtra per stato | no |
| MON-05 | /errori | Cerca negli errori | Compila «Cerca negli errori» con un valore valido e uno errato | Il valido è accettato, l'errato segnalato | no |
| MON-06 | /errori | Errore: Regola per il ruolo + Ruolo a cui applicarla | Scrivi una regola e scegli il ruolo | Regola e ruolo accettati, pronti da applicare | no |
| MON-07 | /errori | Errore: Proponi soluzione | Su un errore registrato premi Proponi soluzione | Regola proposta per il ruolo, da applicare | AI-cloud |
| MON-08 | /errori | Errore: Applica | Premi «Errore: Applica» | Aggiunge la regola al ruolo | no |
| MON-09 | /errori | Errore: Annulla | Premi «Errore: Annulla» | Annulla la proposta | no |
| MON-10 | /errori | Regole attive: Disattiva | Premi «Regole attive: Disattiva» | Spegne una regola | no |
| MON-11 | /errori | Toast «Non riuscito»: Indaga | Premi «Toast «Non riuscito»: Indaga» | Apre la finestra Indaga | no |
| MON-12 | /errori | Toast «Non riuscito»: Ignora | Premi «Toast «Non riuscito»: Ignora» | Segna come visto | no |
| MON-13 | /errori | Indaga: Chiedi all'Assistente | Su azione fallita premi Chiedi all'Assistente | Causa spiegata senza dati personali | AI-cloud |
| MON-14 | /errori | Indaga: azioni suggerite (Apri i collegamenti, Apri le impostazioni email, Sblocca la cassaforte, Apri le chiavi API, Apri le fonti, Chiudi e riprova) | Premi «Indaga: azioni suggerite» | Porta alla pagina giusta | no |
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

## G16 Operazioni distruttive (15 righe)

| id | pagina | elemento | prova | atteso | esterno |
|---|---|---|---|---|---|
| IMP-110 | banner · /settings/sistema | Banner database: Ripristina l'ultimo backup buono | Con copia dei dati a parte, premi e conferma | Ripristino programmato; dati sostituiti al riavvio | CANC |
| PROF-65 | finestra Gestisci profili | Elimina (profilo) | Su profilo di prova apri la conferma | Riepilogo di cosa si perde; nulla cancellato | no |
| PROF-66 | finestra Gestisci profili | Elimina per sempre (profilo) | Digita il nome di un profilo di prova ed elimina | Profilo e dati spariti; nome richiesto per confermare | CANC |
| IMP-111 | pannello Assistente | Modifica: Applica | Applica una modifica banale di prova | Codice unito nel repo e app riavviata | no |
| IMP-112 | pannello Assistente | Modifica: Annulla la modifica | Annulla la modifica appena applicata | Codice ripristinato e app riavviata | no |
| IMP-113 | /settings/generale | Backup: Password del backup | Scrivi una password di prova e annotala | Serve identica al ripristino | no |
| IMP-114 | /settings/generale | Backup: Crea backup | Inserisci una password e crea il backup | Scarica un .sjbak cifrato con la chiave cassaforte | no |
| IMP-115 | /settings/generale | Backup: Ripristina (file + password) | Scegli il .sjbak di prova e la password | File accettato; compare la conferma di ripristino | no |
| IMP-116 | /settings/generale | Ripristinare il backup? Ripristina / Annulla | Con backup e password finti, scegli file e conferma | Dati sostituiti al riavvio; nessuna conferma separata | CANC |
| IMP-117 | /settings/sicurezza | Elimina account (apri) | Premi «Elimina account» | Apre la conferma | no |
| IMP-118 | /settings/sicurezza | Elimina account: Elimina / Annulla | Solo multiutente, su account di prova | Account e dati cancellati; uscita immediata | CANC |
| IMP-119 | /settings/sistema | Manutenzione: Pulisci dati vecchi… | Guarda l'anteprima, poi conferma su dati di prova | Backup prima; annunci vecchi e file cancellati | CANC |
| IMP-120 | /settings/sistema | Aggiornamenti: Aggiorna (con conferma) | Solo con aggiornamento disponibile e dati salvati: conferma | Riavvio con versione nuova; ritorno indietro se fallisce | rete |
| IMP-121 | /settings/avanzate | Ripristina predefiniti (sezione) | Cambia due valori, premi Ripristina predefiniti e conferma | Valori di serie rimessi; modifiche perse | CANC |
| IMP-122 | /admin | Elimina utente (finestra: Elimina / Annulla) | Solo multiutente, elimina un utente di prova | Utente e dati cancellati dopo conferma | CANC |
