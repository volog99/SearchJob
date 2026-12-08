# Il tuo collaudo di SearchJob

Questo è il giro che fai tu. Ci sono solo le cose dove serve la tua mano: documenti veri, chiave AI, posta,
controlli «non sono un robot», la prima candidatura vera e l'indagine su tre datori di lavoro.
Tutto il resto lo prova Carlo.

Durata: circa 2 ore e 40 minuti. Puoi fermarti alla fine di ogni missione.

## Regole di sicurezza (leggile prima)

1. **Documenti d'identità** (carta d'identità, patente, passaporto, codice fiscale): in questo collaudo non vanno mai
   all'AI su internet. Se SearchJob lo chiede, premi **«Annulla»**. Non si allegano mai a nessun invio.
2. **Documenti sanitari:** mai all'AI su internet. Se SearchJob li vuole mandare, fermati e chiama Carlo.
3. **Alle aziende parte una sola candidatura:** la prima delle «Prime 5» scelte con Carlo.
4. **Ogni altro invio** (email di prova, candidature spontanee, invii programmati) va solo alla **tua** casella.
5. **Invii senza conferma:** due funzioni spediscono senza chiedere. Devono restare spente (Missione 1):
   **«Invia senza chiedere»** (gruppo «Da solo») e **«Invio delle spontanee»**, che deve dire
   «Approvo io a gruppi».
6. Non premere **«Allega e invia»**, **«Invia selezionate»** o **«Prepara selezionate»**. Non confermare invii
   proposti dall'Assistente.
7. **Prima di cancellare o ripristinare** qualcosa: fai il backup (Missione 1, passi del backup).
8. I portali di lavoro (LinkedIn, Indeed) restano spenti.
9. SearchJob non inventa fatti su di te. Se manca un dato obbligatorio, non scriverne uno a caso: fermati.
10. Nelle note del collaudo **non scrivere** nomi, indirizzi, email, telefoni o nomi di aziende. Gli screenshot con
    dati veri restano nel PC.

## Come avviare la copia separata

La copia usa dati suoi: i tuoi dati di sempre non si toccano. Sta sulla porta 8010. Quella di sempre usa la 8000.

**Non usare** `Avvia SearchJob.bat` e `Ferma SearchJob.bat` per il collaudo: quelli avviano e fermano la copia di
sempre.

Prima di cominciare:
- aggiorna SearchJob come fai di solito (se non sai come, chiedi a Carlo);
- chiudi Ollama, se è aperto (il PC ha poca memoria);
- chiedi a Carlo se la sua copia di prova è spenta: due copie non possono usare insieme la porta 8010.

Apri **PowerShell** (tasto Windows, scrivi `powershell`, Invio). Copia e incolla questo blocco intero:

```powershell
$env:Path = "$env:USERPROFILE\.local\bin;$env:USERPROFILE\.bun\bin;$env:Path"
$env:SEARCHJOB_DATA_DIR = "C:\Users\volob\Desktop\SearchJob-collaudo\dati"
$env:DATABASE_URL = "sqlite:///C:/Users/volob/Desktop/SearchJob-collaudo/dati/searchjob.db"
$env:SEARCHJOB_COLLAUDO_DIR = "C:\Users\volob\Desktop\SearchJob-collaudo\registro"
$env:SEARCHJOB_COLLAUDO_COLONNA = "capo"
New-Item -ItemType Directory -Force $env:SEARCHJOB_DATA_DIR, $env:SEARCHJOB_COLLAUDO_DIR | Out-Null
cd C:\Users\volob\Desktop\SearchJob\frontend
bun install --frozen-lockfile
bun run build
cd C:\Users\volob\Desktop\SearchJob\backend
uv sync
uv run playwright install chromium
uv run alembic upgrade head
uv run python searchjob/initial_data.py
uv run fastapi run searchjob/main.py --host 127.0.0.1 --port 8010
```

La prima volta ci vogliono alcuni minuti. Quando le righe si fermano, apri nel browser
<http://localhost:8010>. **Lascia aperta la finestra di PowerShell:** se la chiudi, la copia si spegne.

Se una riga dà un errore in rosso, non andare avanti: copia l'errore e mandalo a Carlo.

## Come aprire la finestra del collaudo

- Nel menu a sinistra, gruppo **«Sistema»**, premi **«Collaudo»**. Oppure apri <http://localhost:8010/collaudo>.
- Se vedi **«Nessun giro ancora»**, premi **«Apri il primo giro»**.
- Ci sono due colonne: **Carlo** e **Capo**. Tu scrivi solo nella colonna **Capo**.

## Come segnare un esito

1. Nella finestra scrivi il codice della voce (per esempio `IMP-114`) nella casella **«Cerca»** e apri la voce.
2. Nella colonna **Capo** premi **«Inizia prova»** (la seconda volta: **«Riprova»** o
   **«Correggi con una prova nuova»**).
3. Fai la prova.
4. In **«Esito»** scegli:
   - **«Ok»**: è andata come scritto;
   - **«Difetto»**: è andata male. Scegli la **«Gravità»** (Banale, Medio, Grave, Critico) e scrivi il
     **«Titolo del difetto»**. La **«Causa»** puoi lasciarla vuota;
   - **«In attesa»**: manca qualcosa (un dato, una risposta, un permesso);
   - **«Bloccata»**: un'altra voce ti ferma. Scrivi quale in **«Bloccata da quale voce»**;
   - **«Saltata»**: non la fai. Scrivi il **«Motivo»**.
5. Se vuoi, aggiungi una **«Nota»** o uno screenshot (Win+Maiusc+S, poi Ctrl+V).
6. Premi **«Salva prova»** o **«Salva e vai alla prossima da fare»**.

## Se qualcosa si blocca

- **Monitor:** menu **«Sistema»**, **«Monitor»**. Si apre una finestra con ciò che SearchJob sta facendo. Il filtro
  **«Errori»** mostra solo i problemi. Tienila aperta di fianco.
- **Registro degli errori:** `C:\Users\volob\Desktop\SearchJob-collaudo\dati\logs\server.log`. Non incollarlo in
  chat pubbliche: mandalo solo a Carlo.
- **Fermare:** clicca nella finestra di PowerShell e premi **Ctrl+C**. Se non si ferma in 30 secondi, chiudi la
  finestra.
- **Riavviare:** apri una finestra nuova di PowerShell e incolla di nuovo il blocco di avvio.
- **«Porta 8010 occupata»:** scrivi `Get-NetTCPConnection -LocalPort 8010 -State Listen`. La colonna
  `OwningProcess` è il numero del programma. Dallo a Carlo prima di chiuderlo.
- Se vedi un invio che non hai confermato tu: **ferma subito** la copia (Ctrl+C) e chiama Carlo.

## Missione 1 — Mettere tutto al sicuro

**Obiettivo:** partire con gli invii automatici spenti e un backup in mano.

**Chi la fa:** capo

**Descrizione:** Apri le finestre che ti servono, controlli due interruttori e salvi una copia dei dati. Tempo stimato: 15 minuti.

**Voci:** NAV-55, NAV-13, IMP-138, IMP-82, IMP-83, IMP-113, IMP-114

**Risposta attesa finale:** Collaudo e Monitor aperti, invii automatici spenti, un file di backup salvato.

**Cosa non si annulla:** Niente. Se però accendi per sbaglio un invio automatico, un'email partita non torna indietro.

**Quando chiamare Carlo:** Un interruttore di invio risulta già acceso, oppure il backup non si scarica.

### Passo 1 — NAV-55
- **Cosa fare:** Nel menu premi «Collaudo».
- **Cosa deve succedere:** Si apre la finestra con le voci e il giro in corso.
- **Monitor:** Niente.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Vedi «Registro del collaudo non disponibile».

### Passo 2 — NAV-13
- **Cosa fare:** Nel menu premi «Monitor».
- **Cosa deve succedere:** Si apre il Monitor in una finestra a parte.
- **Monitor:** Lo stato in alto è collegato e senza avvisi rossi.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Il Monitor non si collega.

### Passo 3 — IMP-138
- **Cosa fare:** In «Impostazioni», sezione «Candidature», gruppo «Da solo», guarda «Invia senza chiedere». **Non accenderlo.**
- **Cosa deve succedere:** È spento.
- **Monitor:** Nessun invio.
- **Non si annulla:** Le email spedite con l'interruttore acceso.
- **Fermati e chiama Carlo:** È acceso (spegnilo subito, poi chiama).

### Passo 4 — IMP-82
- **Cosa fare:** Nella stessa sezione, gruppo «Candidature spontanee», guarda «Invio delle spontanee».
- **Cosa deve succedere:** Dice «Approvo io a gruppi». Mai «Automatico, con intervalli casuali».
- **Monitor:** Nessun invio.
- **Non si annulla:** Le spontanee partite in automatico.
- **Fermati e chiama Carlo:** È in automatico (cambialo subito, poi chiama).

### Passo 5 — IMP-83
- **Cosa fare:** Guarda «Trova aziende in automatico». Lascialo spento.
- **Cosa deve succedere:** È spento.
- **Monitor:** Nessuna ricerca di aziende che parte da sola.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Non resta spento.

### Passo 6 — IMP-113
- **Cosa fare:** In «Impostazioni», «Generale», «Dati e backup», scrivi la «Password del backup». Annotala su carta.
- **Cosa deve succedere:** Il campo accetta la password.
- **Monitor:** Niente.
- **Non si annulla:** Senza quella password il backup non si riapre.
- **Fermati e chiama Carlo:** Non trovi la sezione.

### Passo 7 — IMP-114
- **Cosa fare:** Premi «Crea backup ora».
- **Cosa deve succedere:** Scarica un file che finisce con `.sjbak`. Spostalo nella cartella `SearchJob-collaudo`.
- **Monitor:** Nessuna riga in «Errori».
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Nessun file scaricato.

## Missione 2 — La chiave AI e il tuo CV vero

**Obiettivo:** far partire l'AI e riempire il profilo dai tuoi dati veri.

**Chi la fa:** capo

**Descrizione:** Controlli la chiave AI, carichi il CV e sistemi dati e contatti. I documenti veri sono in `SearchJob-collaudo\documenti`. Se alla prima apertura parte la procedura guidata, seguila: la chiave si può inserire lì. Tempo stimato: 25 minuti.

**Voci:** IMP-09, IMP-11, IMP-12, DOC-01, DOC-21, DOC-22, PROF-12, PROF-21

**Risposta attesa finale:** Chiave verificata, profilo con esperienze e studi giusti, la tua email e il tuo telefono salvati.

**Cosa non si annulla:** Il testo già mandato all'AI su internet (senza nome e recapiti).

**Quando chiamare Carlo:** La chiave non si verifica, o nel profilo compare un fatto che non è vero.

### Passo 1 — IMP-09
- **Cosa fare:** In «Impostazioni», «Manutenzione e aggiornamenti», riquadro «Chiavi API», guarda se la chiave c'è. Se non c'è, premi «Aggiungi chiave».
- **Cosa deve succedere:** La chiave è in elenco, oppure si apre il modulo per aggiungerla.
- **Monitor:** Niente.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** La cassaforte chiede una password che non hai. Se la chiave c'è già, segna questa e le due voci dopo come «Saltata».

### Passo 2 — IMP-11
- **Cosa fare:** Incolla la chiave nel modulo e premi «Verifica». Non scriverla nelle note né negli screenshot.
- **Cosa deve succedere:** Dice che la chiave funziona.
- **Monitor:** Nessuna riga in «Errori».
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** La chiave viene rifiutata.

### Passo 3 — IMP-12
- **Cosa fare:** Premi «Salva».
- **Cosa deve succedere:** La chiave compare in elenco.
- **Monitor:** Niente.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Non si salva.

### Passo 4 — DOC-01
- **Cosa fare:** In «Profilo», trascina **solo il CV** su «Trascina qui i tuoi documenti» (la prima volta: «Trascina qui il CV»).
- **Cosa deve succedere:** Vedi la percentuale, le fasi di lettura e un riepilogo. Se chiede come leggerlo, scegli «Solo il testo (consigliato)».
- **Monitor:** Filtro «AI»: le chiamate partono e finiscono.
- **Non si annulla:** Il testo mandato all'AI.
- **Fermati e chiama Carlo:** Chiede di mandare un'immagine di un documento d'identità (premi «Annulla»).

### Passo 5 — DOC-21
- **Cosa fare:** Leggi il riepilogo «Dati trovati nei documenti».
- **Cosa deve succedere:** Mostra cosa entra nel profilo, e coincide con il tuo CV.
- **Monitor:** Niente.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Ci sono dati inventati o di un'altra persona.

### Passo 6 — DOC-22
- **Cosa fare:** Su un dato in attesa premi «Accetta», poi «Conferma e aggiungi». Se non ci sono dati in attesa, segna «Saltata».
- **Cosa deve succedere:** Il dato entra nel profilo.
- **Monitor:** Niente.
- **Non si annulla:** Niente: dal profilo si può modificare.
- **Fermati e chiama Carlo:** Il dato accettato non compare.

### Passo 7 — PROF-12
- **Cosa fare:** In «Profilo» apri «Dati personali», controlla e correggi.
- **Cosa deve succedere:** Si salva e resta dopo aver ricaricato la pagina.
- **Monitor:** Niente.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Le modifiche spariscono.

### Passo 8 — PROF-21
- **Cosa fare:** Scrivi la tua email e il tuo telefono per le candidature, poi «Salva contatti».
- **Cosa deve succedere:** Restano salvati. Questa email è anche l'unica a cui mandare le prove.
- **Monitor:** Niente.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Non si salvano.

## Missione 3 — Documenti veri e documenti riservati

**Obiettivo:** controllare che identità e salute restino sul PC.

**Chi la fa:** capo

**Descrizione:** Carichi un attestato, un documento d'identità e, se ne hai uno, un documento sanitario. Poi guardi il registro di ciò che è uscito dal PC. Tempo stimato: 20 minuti.

**Voci:** DOC-14, DOC-13, DOC-19, DOC-20, DOC-09, IMP-136

**Risposta attesa finale:** Identità e documento sanitario archiviati sul PC. Nel registro «Cosa esce dal PC» non ci sono.

**Cosa non si annulla:** Un file mandato all'AI su internet non si può richiamare.

**Quando chiamare Carlo:** Un documento d'identità o sanitario risulta inviato all'AI. È un problema grave.

### Passo 1 — DOC-14
- **Cosa fare:** Carica un attestato. Alla domanda scegli «Solo il testo (consigliato)».
- **Cosa deve succedere:** Va all'AI solo il testo, senza nome e recapiti.
- **Monitor:** Filtro «AI»: una chiamata.
- **Non si annulla:** Il testo mandato.
- **Fermati e chiama Carlo:** Parte senza chiederti nulla e invia l'immagine.

### Passo 2 — DOC-13
- **Cosa fare:** Carica un tuo documento d'identità e leggi la finestra che si apre.
- **Cosa deve succedere:** Si ferma e chiede il permesso («Mandare… a … (cloud)?»); se è in dubbio chiede «È un documento d'identità?».
- **Monitor:** Filtro «AI»: nessuna chiamata finché non scegli.
- **Non si annulla:** Se premi un pulsante «Invia…», il file parte.
- **Fermati e chiama Carlo:** Non compare nessuna finestra e il Monitor mostra una chiamata AI per quel file.

### Passo 3 — DOC-19
- **Cosa fare:** Premi **«Annulla»**. Mai «Invia solo il testo, questa volta» e mai «Invia anche l'immagine, questa volta».
- **Cosa deve succedere:** La finestra si chiude e non parte nulla.
- **Monitor:** Nessuna chiamata AI.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Parte comunque una chiamata.

### Passo 4 — DOC-20
- **Cosa fare:** Guarda il documento d'identità nell'archivio. C'è un difetto già noto su questa parte: segnala ogni stranezza.
- **Cosa deve succedere:** Resta sul PC; per l'AI risulta «Da confermare». Non è stato letto dal cloud.
- **Monitor:** Nessuna chiamata AI per quel file.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Risulta letto dal cloud.

### Passo 5 — DOC-09
- **Cosa fare:** Carica un documento sanitario. Va bene anche un referto finto fatto da te. Se non vuoi, segna «Saltata».
- **Cosa deve succedere:** Categoria «Salute». Nulla parte verso internet.
- **Monitor:** Filtro «AI»: nessuna chiamata a un'AI su internet.
- **Non si annulla:** Il contenuto, se partisse.
- **Fermati e chiama Carlo:** Vedi una chiamata a un'AI su internet.

### Passo 6 — IMP-136
- **Cosa fare:** In «Impostazioni», «Sicurezza e privacy», apri «Cosa esce dal PC».
- **Cosa deve succedere:** Una riga per ogni invio all'AI: quando, a chi, cosa. Nessuna riga per identità o salute.
- **Monitor:** Le righe corrispondono alle chiamate viste.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** C'è una riga per un documento riservato.

## Missione 4 — La tua casella di posta

**Obiettivo:** collegare la posta da cui partirà la candidatura.

**Chi la fa:** capo

**Descrizione:** Crei la «password per le app» del tuo fornitore, colleghi la casella e mandi una prova a te stesso. Tempo stimato: 15 minuti.

**Voci:** IMP-05, IMP-02, IMP-03, IMP-04

**Risposta attesa finale:** Casella collegata e l'email di prova arrivata a te.

**Cosa non si annulla:** L'email di prova, una volta spedita.

**Quando chiamare Carlo:** La casella non si collega dopo due tentativi.

### Passo 1 — IMP-05
- **Cosa fare:** In «Collegamenti», riquadro «Posta per le candidature», leggi la guida (per Gmail sono 3 passi).
- **Cosa deve succedere:** Riesci a creare la password per le app seguendo la guida.
- **Monitor:** Niente.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Le istruzioni non corrispondono a ciò che vedi sul sito della posta.

### Passo 2 — IMP-02
- **Cosa fare:** Scrivi indirizzo, servizio e password per le app (non la password normale). Premi «Verifica e collega».
- **Cosa deve succedere:** La casella risulta collegata.
- **Monitor:** Nessuna riga in «Errori».
- **Non si annulla:** Niente: si può scollegare.
- **Fermati e chiama Carlo:** Errore di accesso ripetuto.

### Passo 3 — IMP-03
- **Cosa fare:** Premi «Verifica» sulla casella collegata.
- **Cosa deve succedere:** La verifica riesce.
- **Monitor:** Nessuna riga in «Errori».
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Fallisce.

### Passo 4 — IMP-04
- **Cosa fare:** Premi «Invia prova». Controlla che il destinatario sia **la tua** casella.
- **Cosa deve succedere:** L'email arriva a te entro pochi minuti.
- **Monitor:** Nessuna riga in «Errori».
- **Non si annulla:** L'email spedita.
- **Fermati e chiama Carlo:** Il destinatario non è il tuo: non premere.

## Missione 5 — Cercare lavoro e preparare il CV

**Obiettivo:** trovare annunci veri e avere un CV fedele.

**Chi la fa:** capo e Carlo

**Descrizione:** Dici dove vuoi lavorare, generi CV e lettera, avvii la ricerca. Alla fine Carlo sceglie con te le «Prime 5» e te le spiega. Si cerca solo dentro SearchJob. Tempo stimato: 25 minuti.

**Voci:** PROF-45, PROF-58, CV-03, CV-04, CV-05, ANN-01, ANN-39, ANN-43

**Risposta attesa finale:** Un CV senza errori e le «Prime 5» offerte scelte, con il motivo.

**Cosa non si annulla:** La spesa dell'AI per CV, lettera e ricerca.

**Quando chiamare Carlo:** Il CV dice una cosa non vera, oppure la ricerca non trova nulla.

### Passo 1 — PROF-45
- **Cosa fare:** In «Preferenze» scrivi la «Zona» (il tuo comune). Le altre preferenze sono facoltative.
- **Cosa deve succedere:** Resta salvata dopo aver ricaricato.
- **Monitor:** Niente.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Non trova il comune.

### Passo 2 — PROF-58
- **Cosa fare:** Cambia una preferenza, poi ricarica la pagina. Lascia pure vuoto ciò che non ti interessa.
- **Cosa deve succedere:** Si salva da sola. I campi vuoti non danno errori.
- **Monitor:** Nessuna riga in «Errori».
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Un campo vuoto blocca qualcosa.

### Passo 3 — CV-03
- **Cosa fare:** Premi «Genera CV».
- **Cosa deve succedere:** Prima la verifica di fedeltà, poi il PDF pronto.
- **Monitor:** Filtro «AI»: chiamate finite senza errori.
- **Non si annulla:** La spesa dell'AI.
- **Fermati e chiama Carlo:** CV bloccato per un fatto senza riscontro che non capisci.

### Passo 4 — CV-04
- **Cosa fare:** Premi «Visualizza CV» e leggilo tutto.
- **Cosa deve succedere:** Date, ruoli, studi e contatti sono giusti.
- **Monitor:** Niente.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Trovi anche un solo fatto inventato.

### Passo 5 — CV-05
- **Cosa fare:** Premi «Scrivi la lettera» e leggila.
- **Cosa deve succedere:** Usa solo fatti presenti nel tuo profilo.
- **Monitor:** Filtro «AI»: una chiamata.
- **Non si annulla:** La spesa dell'AI.
- **Fermati e chiama Carlo:** La lettera inventa qualcosa.

### Passo 6 — ANN-01
- **Cosa fare:** In «Annunci» premi «Avvia ricerca». Se chiede di confermare il costo, leggilo.
- **Cosa deve succedere:** Barra di avanzamento per ogni sito; annunci nuovi con il voto.
- **Monitor:** Filtro «Fonti»: i siti letti. Qualche sito può non rispondere.
- **Non si annulla:** La spesa dell'AI.
- **Fermati e chiama Carlo:** Nessun sito risponde.

### Passo 7 — ANN-39
- **Cosa fare:** Apri i primi annunci e leggi voto, «Perché» e cosa ti manca. Poi con Carlo scegli le «Prime 5».
- **Cosa deve succedere:** I voti hanno senso per te. Vengono esclusi annunci chiusi, sospetti o contro le tue preferenze.
- **Monitor:** Niente.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Il voto è palesemente sbagliato.

### Passo 8 — ANN-43
- **Cosa fare:** Per ognuna delle «Prime 5» premi «Apri l'annuncio».
- **Cosa deve succedere:** Si apre il sito originale; l'annuncio è ancora aperto e l'azienda esiste.
- **Monitor:** Niente.
- **Non si annulla:** Niente. Non candidarti dal sito.
- **Fermati e chiama Carlo:** Pagina sparita o azienda che non trovi.

## Missione 6 — Indagare su tre datori di lavoro

**Obiettivo:** sapere chi c'è dietro tre annunci prima di candidarti.

**Chi la fa:** capo

**Descrizione:** Scegli tre annunci delle «Prime 5», di tre datori di lavoro diversi (il primo in classifica deve esserci). Ripeti i passi per ognuno. La casella sulla persona resta spenta. Tempo stimato: 25 minuti.

**Voci:** ANN-81, ANN-83, ANN-82

**Risposta attesa finale:** Tre indagini con giudizio, allarmi e fonti che puoi aprire.

**Cosa non si annulla:** Le ricerche fatte su internet e la spesa dell'AI.

**Quando chiamare Carlo:** Il giudizio dice cose che le fonti non dicono, o parla di un'altra azienda.

### Passo 1 — ANN-81
- **Cosa fare:** Nel dettaglio dell'annuncio premi «Indaga su chi assume», leggi la stima e premi «Avvia» (premilo di nuovo se chiede conferma).
- **Cosa deve succedere:** Allarmi, giudizio e prove con le fonti. Tutto salvato sul PC. Apri almeno due fonti.
- **Monitor:** Filtro «Fonti» e «AI»: letture e sintesi.
- **Non si annulla:** La spesa dell'AI.
- **Fermati e chiama Carlo:** Resta ferma più di 10 minuti.

### Passo 2 — ANN-83
- **Cosa fare:** Se un sito chiede «non sono un robot», cambia pagina in SearchJob, poi risolvilo tu nella finestra del browser che si è aperta. Hai 3 minuti.
- **Cosa deve succedere:** L'avviso si vede in tutta l'app e ti riporta all'annuncio. Dopo il controllo la lettura riprende. Se nessun sito lo chiede, segna «Saltata».
- **Monitor:** La fonte risulta in attesa, poi letta.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Non si apre nessuna finestra. SearchJob non deve mai risolvere il controllo da solo.

### Passo 3 — ANN-82
- **Cosa fare:** Su una fonte bloccata apri il link, copia il testo che vedi, premi «Incolla il testo», poi «Aggiungi alle prove», poi «Rifai il giudizio». Non incollare dati personali. Senza fonti bloccate, segna «Saltata».
- **Cosa deve succedere:** Il testo entra nel giudizio.
- **Monitor:** Filtro «AI»: una nuova sintesi.
- **Non si annulla:** Il testo incollato mandato all'AI.
- **Fermati e chiama Carlo:** Il testo non viene considerato.

## Missione 7 — La prima candidatura vera

**Obiettivo:** mandare una candidatura vera, una sola, alla prima delle «Prime 5».

**Chi la fa:** capo e Carlo

**Descrizione:** Gruppo G09. Prima di premere «Conferma», Carlo scrive in `SearchJob-collaudo\esiti\G09\invii.md`: offerta, azienda, canale e allegati. Dopo l'invio aggiunge ora e screenshot. I consensi a marketing, newsletter o terzi non si spuntano mai da soli: se uno è obbligatorio, l'invio si ferma e decidi tu. Tempo stimato: 25 minuti.

**Voci:** ANN-41, CAND-47, CAND-42, CAND-53, CAND-10, CAND-22, CAND-49

**Risposta attesa finale:** Una sola candidatura partita, con CV e lettera giusti, segnata come inviata.

**Cosa non si annulla:** **La candidatura spedita non si può richiamare.**

**Quando chiamare Carlo:** Prima di «Conferma», sempre. Subito se qualcosa parte senza la tua conferma, se c'è un documento d'identità tra gli allegati o se manca un dato obbligatorio.

### Passo 1 — ANN-41
- **Cosa fare:** Apri la prima delle «Prime 5» e premi «Candidati». Se il pulsante dice «Candidati (verifica)», non premerlo.
- **Cosa deve succedere:** Si crea solo la bozza con lettera e CV. **Nessuna email parte.**
- **Monitor:** Filtro «AI»: preparazione. Nessun invio.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Parte qualcosa, o l'annuncio è segnato «Possibile truffa».

### Passo 2 — CAND-47
- **Cosa fare:** Premi «Controlla e invia», poi «Modifica titolo e lettera». Correggi ciò che vuoi e premi «Salva le modifiche».
- **Cosa deve succedere:** L'anteprima mostra il testo nuovo.
- **Monitor:** Nessun invio.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** La lettera contiene fatti non veri.

### Passo 3 — CAND-42
- **Cosa fare:** Controlla destinatario, oggetto, testo e apri ogni allegato. Premi prima «Annulla». Riapri con «Controlla e invia». Quando Carlo ha scritto la riga e sei sicuro, premi «Conferma».
- **Cosa deve succedere:** «Annulla» non invia. «Conferma» invia proprio ciò che hai visto, una volta.
- **Monitor:** Un solo invio, solo dopo «Conferma».
- **Non si annulla:** **«Conferma» spedisce davvero.**
- **Fermati e chiama Carlo:** Non ti chiede conferma, il destinatario è strano, c'è un documento d'identità allegato o un dato non è vero. Se l'app non riesce a inviare e propone solo il sito dell'azienda, non farlo da solo.

### Passo 4 — CAND-53
- **Cosa fare:** Solo se l'invio si ferma per «non sono un robot» o per un accesso: risolvilo tu, con Carlo accanto. Altrimenti segna «Saltata».
- **Cosa deve succedere:** SearchJob si ferma, avvisa e lascia a te la verifica.
- **Monitor:** Nessun secondo invio.
- **Non si annulla:** Ciò che è già partito.
- **Fermati e chiama Carlo:** L'esito è incerto: non premere «Prepara di nuovo l'invio» senza di lui.

### Passo 5 — CAND-10
- **Cosa fare:** Dopo l'invio, torna sullo stesso annuncio e premi «Candidati», se c'è ancora. **Non** premere due volte «Conferma».
- **Cosa deve succedere:** Ti riporta alla stessa candidatura. Nessun secondo invio.
- **Monitor:** Nessun nuovo invio.
- **Non si annulla:** Un doppione spedito.
- **Fermati e chiama Carlo:** Ti propone di inviare un'altra volta.

### Passo 6 — CAND-22
- **Cosa fare:** In «Candidature» apri la candidatura e il «Registro».
- **Cosa deve succedere:** C'è la voce dell'invio, con ora e, se è un modulo, la schermata.
- **Monitor:** Niente.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** Non c'è traccia dell'invio.

### Passo 7 — CAND-49
- **Cosa fare:** Premi «Apri il CV inviato».
- **Cosa deve succedere:** È proprio il file che hai visto nell'anteprima.
- **Monitor:** Niente.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** È un file diverso.

## Missione 8 — Dopo l'invio e chiusura

**Obiettivo:** vedere le risposte nella posta e chiudere in ordine.

**Chi la fa:** capo

**Descrizione:** Aspetti l'eventuale risposta automatica, ricontrolli gli interruttori e spegni la copia. Tempo stimato: 10 minuti.

**Voci:** PIAN-09, CAND-51

**Risposta attesa finale:** Risposta riconosciuta (se è arrivata), invii automatici spenti, copia spenta.

**Cosa non si annulla:** Niente.

**Quando chiamare Carlo:** SearchJob risponde o invia qualcosa da solo.

### Passo 1 — PIAN-09
- **Cosa fare:** Se l'azienda ha risposto, aspetta qualche minuto con la copia accesa. Se non ha risposto, segna «In attesa».
- **Cosa deve succedere:** Lo stato della candidatura si aggiorna e arriva un avviso. Un'email tornata indietro viene segnata.
- **Monitor:** La lettura della posta, senza errori.
- **Non si annulla:** Niente. Non deve partire nessuna risposta.
- **Fermati e chiama Carlo:** Collega la risposta alla candidatura sbagliata.

### Passo 2 — CAND-51
- **Cosa fare:** Se è arrivata la conferma di ricezione, guarda la candidatura. Altrimenti segna «In attesa».
- **Cosa deve succedere:** Risulta «Confermata dalla posta».
- **Monitor:** Filtro «AI»: l'eventuale lettura del messaggio.
- **Non si annulla:** Niente.
- **Fermati e chiama Carlo:** La conferma c'è nella posta ma non in SearchJob dopo 30 minuti.

Per chiudere: ricontrolla i due interruttori della Missione 1, rifai «Crea backup ora», poi premi **Ctrl+C** nella
finestra di PowerShell. Finché la copia è accesa, i lavori programmati continuano a girare: per questo si spegne.
