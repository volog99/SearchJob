# Ordine e semplicità (Fase 10) — Specifica di design

Approvata dall'utente il 2026-11-10 (flusso: idee → spec → ricerca di riuso → piano → approvazione).

**Richiesta:**
- sistemare la ricerca fonti;
- riordinare tutta l'app senza perdere funzioni;
- tendine con preselezioni più «scrivi a mano»;
- connettori e plugin semplici da aggiungere.

**Scelte dell'utente:**
- fonti in una scheda di Annunci;
- scoperta automatica gratuita, AI solo al clic;
- modalità esperta per i dettagli tecnici;
- una sola pagina «Collegamenti»;
- ordine dei lavori: avanzamento → Fase 9 → Fase 10.

### 10.1 Fonti (scheda «Fonti» in Annunci)
- **Pagina Annunci:** schede «Annunci | Fonti». Gli annunci tornano in cima. La scheda Fonti mostra «N attive», più un
  pallino quando c'è un problema.
- **Le tre parti della scheda Fonti:**
  - **Attive:** nome in chiaro, ultima lettura, annunci portati nell'ultimo mese, interruttore (Switch), menu «…» con
    Elimina e «Reimpara (costo stimato)».
  - **Da sistemare:** chiave mancante, sito cambiato, errore. Una riga e un pulsante che risolve.
  - **Proposte:** siti trovati da confermare, salvati nel DB: sopravvivono al ricaricamento.
- **«Cerca nuove fonti»:**
  - diventa un task in background con la barra di avanzamento (fasi: ricerca web, controllo siti, classificazione);
  - prima di partire si possono scegliere mansioni e zona con tendine già compilate dalle Preferenze, modificabili.
- **«Aggiungi a mano»:** incolli l'indirizzo di un sito o di una pagina «lavora con noi» e SearchJob lo classifica.
  Usa il `POST /sources` già esistente.
- **Correzioni funzionali:**
  - un solo classificatore: `classify_site`, usato anche dalla scoperta automatica; si elimina `classify_url`;
    deduplica per dominio;
  - scoperta automatica senza AI; i siti che servirebbe imparare restano proposte con «Impara (≈ X €)»;
  - `api_ufficiale` diventa proposta «chiede una chiave», con il link alla pagina Collegamenti del servizio (solo per i
    servizi del catalogo); per gli altri «Non leggibile in automatico»;
  - «Solo avviso email» accende davvero la fonte `email_alert` e porta a Collegamenti › Email;
  - per «Da aggiornare»: «Reimpara» (con il costo) e «Smetti di leggere con l'AI»;
  - le recensioni si scaricano solo quando si apre il dialogo e si valutano solo i siti scelti;
  - errori del servizio di ricerca web mostrati in chiaro (niente errore 500);
  - guide corrette (niente rimandi a pagine che non esistono).
- **Etichette senza gergo:**
  - «Annunci letti direttamente» (ATS, JSON-LD, endpoint);
  - «Sito da imparare (con l'AI, una volta)»;
  - «Solo avviso email»;
  - «Serve una chiave».
  - I nomi tecnici restano solo nella modalità esperta.
- **Impostazioni › Ricerca annunci:** solo le regole (frequenze con tendina, limiti); un link «Gestisci le fonti».

### 10.2 Menu e navigazione
- **Menu laterale a gruppi:**
  - **Oggi:** Dashboard;
  - **La mia ricerca:** Annunci, Candidature, Aziende;
  - **Io:** Profilo, Preferenze;
  - **Persone e scadenze:** Contatti, Obblighi, sempre visibile, con una pagina vuota che spiega come attivarlo;
  - **in fondo:** Collegamenti, Impostazioni, Utenti (solo amministratore).
- **Risultati e Offerte:** diventano schede di Candidature («Elenco | Bacheca | Risultati | Offerte»).
- **Errori:** resta l'icona nell'intestazione e esce dal menu.

### 10.3 Pagina «Collegamenti» (unisce Connettori e Impostazioni › Connettori e plugin)
- **Elenco unico di tutto quello che è collegato:**
  - email, ricerca web, siti di lavoro, provider AI (link alle Chiavi API), strumenti AI (MCP), plugin;
  - stato in italiano (Funziona / Da verificare / Errore: motivo), «Dove si usa», menu «…» (Verifica, Modifica, Togli).
- **«Aggiungi»:**
  - catalogo a categorie con ricerca (riusa `CatalogPicker`); solo i campi necessari;
  - **un solo pulsante «Collega»** che verifica e poi salva solo se funziona, mostra l'esito sul posto e accende subito
    il collegamento.
- **Configurazione manuale:** per un MCP personalizzato si apre «Configurazione manuale (avanzata)».
- **Servizi solo per amministratore:** nascosti a chi non lo è, non più un 403 in fondo.
- **Email in un solo posto:** si sceglie il servizio (Gmail, Outlook, Libero…), poi email e password per le app;
  SMTP, IMAP e porta finiscono in «Impostazioni manuali». Impostazioni › Candidature rimanda qui.
- **Strumenti AI** (oggi pagina Connettori): scheda «Usa» nella stessa pagina, con le etichette dei campi presi dalla
  descrizione e il JSON solo in «Avanzate».
- **Plugin:** il catalogo vuoto mostra «Nessun plugin disponibile per ora»; l'installazione da .zip va sotto «Avanzate».

### 10.4 Tendine con preselezioni e «scrivi a mano», ovunque
Si riusa `CatalogPicker`, che ha già «Usa «x» come valore tuo».
- **Aziende › Trova:**
  - comune precompilato dalla zona delle Preferenze;
  - raggio 10/30/50 km;
  - settore dal catalogo.
- **Offerte:** contratto e orario con gli elenchi delle Preferenze, spostati in un file comune.
- **Contatti:**
  - ruolo dal catalogo;
  - esito della chiamata e testo del promemoria con scelte rapide («Non risponde», «Richiamare», «Colloquio
    fissato»…), più testo libero.
- **Preferenze:**
  - «pubblicati negli ultimi giorni» con tendina Qualsiasi/1/3/7/14/30;
  - conferma su «Azzera tutto»;
  - SFL spostato in Obblighi.
- **Obblighi:** luogo con «CPI di <zona>» proposto.
- **Impostazioni, campi numerici frequenti** (frequenze, soglia, giorni del sollecito, tetti): tendina con i valori
  consigliati più «Altro…» che apre il campo numerico.
- **Profilo:** lingue (con il livello europeo), patenti e competenze modificabili con le scelte del catalogo. Nuovi
  cataloghi `lingue` e `patenti` in `catalog/builtin.py`.
- **CV:** una tendina «Stile» (Moderno, Europass) e una «Lingua» (Italiano, Inglese) al posto dei due pulsanti senza
  spiegazione.

### 10.5 Modalità esperta e coerenza
- **Impostazione «Mostra dettagli tecnici»** (spenta di default). Da spenta nasconde:
  - token (i costi restano in €);
  - la scheda «Sviluppo» degli errori;
  - i riquadri Errori e «Stato del sistema» della Dashboard (gli avvisi utili restano in «Da fare oggi»);
  - i tipi tecnici delle fonti.
- **Kit comune:**
  - `EmptyState` (messaggio più azione) in tutte le pagine e sezioni;
  - `ConfirmDialog` al posto di `window.confirm`;
  - una sola funzione per i messaggi d'errore;
  - `Switch` per gli interruttori;
  - colori dai token della guida di stile, niente esadecimali.
- **Onboarding:** passi in italiano semplice («Proteggi i tuoi dati», «Collega l'AI», «Cosa cerchi e dove», «Il tuo
  CV»).
- **Salvataggio:** le Preferenze si salvano da sole come le Impostazioni, con lo stato «Salvato».

### 10.6 Test
- **Si aggiornano tutti gli E2E esistenti**, mantenendo ciò che verificano: fonti (`sources-find.spec.ts`,
  `search.spec.ts`), connettori, impostazioni e menu.
- **Nuovi E2E:**
  - schede Annunci/Fonti con «Cerca nuove fonti» e la barra;
  - «Aggiungi a mano»;
  - Collegamenti con un solo «Collega»;
  - menu a gruppi;
  - tendina con «Altro…»;
  - modalità esperta spenta e accesa.
- **Backend:**
  - un solo classificatore e la deduplica;
  - scoperta senza AI (provider finto che fallisce se chiamato);
  - catalogo dei collegamenti filtrato per ruolo;
  - `email_alert` acceso da «Solo avviso email».
