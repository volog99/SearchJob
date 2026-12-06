# Migliorie e scostamenti dalla spec: finestra del collaudo

Ogni voce: cosa, com'era (spec), cosa è stato cambiato, perché e la prova.

## Tappa F4: script della sessione e pagina pubblica

### 1. Dove lo script trova il registro
- **Cosa:** `scripts/collaudo.py` legge il registro da `--registro` o da `SEARCHJOB_COLLAUDO_DIR`; senza nessuno dei due
  dice «Registro non indicato».
- **Com'era:** la spec non lo dice (solo «la chiave sta in `<registro>/.chiave-carlo`»).
- **Perché:** lo script non importa `searchjob`, quindi non può calcolare il percorso di serie `<dati>/collaudo`.
- **Prova:** `test_missing_key_and_registry`.

### 2. `copia` non chiama il server
- **Cosa:** `copia` fa lo zip del giro con il numero più alto trovato su disco in `<registro>/giri/`, senza chiave né
  server (nome `<giro>-<data>.zip`); il file `.chiave-carlo*` non entra mai nello zip.
- **Com'era:** «zip del giro in `<registro>/copie/`», senza dire come si sceglie il giro.
- **Perché:** funziona anche a copia spenta (è il momento in cui serve) e non espone nulla di nuovo.
- **Prova:** `test_copia_zip_without_key`.

### 3. Schema di `pubblica`: `saltata` e `pr`
- **Cosa:** `stato` e `capo` usano ✅ ❌ ⏸ (attesa e bloccata) come oggi, «saltata» e «tolta» in lettere e «da fare»;
  `pr` è l'elenco ordinato dei numeri di PR del difetto e di «dopo la PR», di tutte e due le colonne.
- **Com'era:** «stessi valori di oggi» e «`pr` (numeri)»; `saltata` e `bloccata` non esistevano nella checklist
  vecchia.
- **Perché:** la pagina li deve distinguere da «da fare» (`saltata` conta come fatta, `bloccata` no, come in spec).
- **Prova:** `test_pubblica_schema_and_no_spy` (insieme chiuso di campi, stringa-spia assente dal file).

### 4. Pagina di claude.ai
- **Cosa:** due colonne «Carlo» e «Capo» e una colonna «PR» (`#134 #140`); nelle cifre in alto «provate dal capo»;
  «saltata» e «tolta» contano come provate.
- **Com'era:** una colonna «Esito» sola.
- **Perché:** la spec chiedeva la colonna del capo e i numeri di PR.
- **Prova:** il JavaScript della pagina passa `node --check`; la prova a occhio è nella prova reale della regia.

### 5. Nomi copiati dal backend
- **Cosa:** intestazione, nome del file della chiave, esiti, gravità, cause, motivi e percorso delle rotte sono
  costanti nello script; un test le confronta con quelle del backend.
- **Com'era:** (richiesta dell'incarico, non della spec).
- **Prova:** `test_names_match_backend`.

## Tappa F3: la finestra

Fonte: `docs/superpowers/specs/2026-12-05-finestra-collaudo-mockup.html` e spec «Finestra del collaudo». Per ogni
voce: cosa, com'era, cosa è cambiato, perché e la prova. «Prova» = test unitario (`frontend/tests/unit/collaudo.test.tsx`)
o E2E (`frontend/tests/collaudo.spec.ts`, eseguito dalla CI).

| Cosa | Com'era (mockup o spec) | Cosa ho fatto | Perché | Prova |
|---|---|---|---|---|
| Caratteri | Inter e Geist Mono da Google Fonts | `'Inter','Segoe UI',system-ui` e `'Geist Mono','Cascadia Mono',ui-monospace`, nessun file di carattere | Niente CDN e niente file nuovi (decisione dell'incarico); i caratteri veri arrivano con #96 | unitario «tema.css usa i token del prototipo» |
| Colori e caratteri: dove stanno | Spec: variabili ridefinite in `tema.css` | Dopo l'unione di R1 (#143) `tema.css` non definisce più nulla: usa i token di `styles/tokens.css` (stessi nomi `--bg`, `--s1`…; `--field` è `#757679` invece di `#737477`, scelta di R1). Il bianco del pulsante primario al passaggio del mouse è `brightness(1.1)` e l'ombra del menu è `--shadow-win` | Il lint dei colori di R1 (`scripts/design/colori.mjs`) rifiuta colori scritti nei file; la spec stessa diceva di richiamare i token appena ci fossero | lint dei colori in CI; unitario «nessun colore scritto nei componenti» |
| Colori delle righe del Monitor | Righe del Monitor con i colori del mockup | Il componente `Monitor/EventList` legge i colori dell'app (`--success`, `--destructive`…): sotto `.collaudo` li ridefinisco con i colori della finestra | Il componente è riusato com'è (spec), ma non deve portare dentro la tavolozza dell'app | E2E «scheda» (righe visibili); controllo a occhio da fare nella prova reale |
| Righe del Monitor: «4 di 7 · Mostra tutte» | Quattro righe e un link per le altre | Riquadro di 240 px con scorrimento e tutte le righe, come nella finestra del Monitor | Il componente `EventList` ha già lo scorrimento; «Mostra tutte» sarebbe codice in più per lo stesso risultato | E2E |
| Stato della PR («unita», «aperta») | Mockup: «PR #134 unita» | Solo «PR #134» | Il registro salva il numero e non lo stato: non c'è un dato da mostrare, e leggerlo da GitHub vorrebbe dire chiamare la rete dalla finestra | unitario «Riprova (dopo PR #134)» |
| Titolo della testata | «Collaudo» e il menu del giro a destra | «Collaudo SearchJob» (come il titolo della finestra nella spec) e a destra il giro, «Nuovo giro» | La finestra non ha la cornice del browser del mockup: il titolo serve anche al lettore di schermo | E2E (apertura) |
| Menu del giro | Menu a comparsa disegnato | Elenco nativo (`select`) con «Giro N · v. abc1234» e «(sola lettura)» per i giri passati | Accessibile e da tastiera senza codice nuovo; stesso contenuto | E2E «giro nuovo» |
| «Nuovo giro» | Non disegnato (la spec dice «con conferma») | Pulsante nella testata e riga di conferma («Apri il giro» / «Annulla») sotto di essa, senza finestra a parte | La conferma resta nella finestra piccola e non copre l'elenco | E2E «giro nuovo» |
| Esito «Tolta» | Il mockup disegna ok, difetto, attesa, bloccata, saltata, da fare | Aggiunto «Tolta» (icona cestino, grigio) e nel filtro «Fatte» | La spec e i dati lo prevedono; una voce tolta dal repo vale «tolta» in tutte e due le colonne | unitario «una voce tolta vale tolta» |
| Chip «Ok» nei filtri | Non c'è | Non l'ho aggiunto | Il mockup ha Tutte, Da fare, Fatte, Difetti, In attesa, Bloccate, Saltate: «Fatte» comprende ok | unitario «esito e colonna si combinano» |
| Ricerca | Su id, nome e «esce» | Su id, pagina, elemento, passi, difetti noti e note di tutte e due le colonne | Spec «Filtri» | unitario «ricerca su id, pagina, elemento, passi e note» |
| Testo cercato | Resta tra una visita e l'altra (spec: filtri) | Si ricordano i filtri del menu (nel browser della finestra), non il testo cercato | Riaprendo la finestra con un testo vecchio si vedrebbe un elenco quasi vuoto senza capire perché | — (si vede aprendo la finestra) |
| Cambiate dal giro precedente | Non spiegato come si calcola | Una voce è «cambiata» se è nuova o se la sua riga differisce da quella del giro precedente (si leggono le voci di quel giro) | Il registro tiene una copia delle voci per giro: nessun dato in più | unitario «cambiate dal giro precedente» |
| Storia | Una riga per colonna del giro passato | Tutte le prove del giro in vista (la più recente in alto) e tutte le prove dei giri passati, queste ultime in sola lettura e non selezionabili | La spec dice «tutte le prove della voce nel giro» e «i giri passati in sola lettura» | E2E «difetto … poi riprova con la storia» |
| Colonne mentre si segna | «Carlo» si riduce a una riga | Una riga sopra il modulo con esito, numero di prova e PR dell'altra colonna | Come nel terzo riquadro del mockup | E2E |
| Segnare senza «Inizia prova» | Possibile: inizio stimato | Il modulo si apre solo dal pulsante «Inizia prova» / «Riprova»; se la chiamata di inizio non riesce, il modulo si apre lo stesso e l'inizio è stimato | Un solo percorso per segnare; l'errore non blocca il lavoro | unitario sul pulsante; il caso senza inizio è già provato in F2 (server) |
| Anteprima dell'immagine | Icona disegnata | Immagine vera: le miniature si leggono con il client generato (che manda il token) e un indirizzo locale `blob:` | La rotta degli screenshot vuole l'amministratore: un `<img src>` diretto non manda l'intestazione | E2E «miniatura» e «vista grande» |
| Gancio del flusso | Piano: `useLiveStream<T>(path, {onEntry, onReset}) -> {connected}` | `useLiveStream<T>({open, entryEvent, onEntry, onReset, onClear}) -> {connected, denied, deny}` | Il client generato non si chiama con un percorso ma con la funzione del servizio; il Monitor ha bisogno anche di `denied` e `deny` per il suo comportamento invariato | `monitor.test.tsx` invariato e verde |
| Avvisi (toaster) | — | Spenti anche in `/collaudo` | Come nel Monitor: coprirebbero la testata di una finestra piccola; gli errori si mostrano dove nascono | unitario `app-toaster.test.tsx` |

## Correzioni dopo la revisione e la critica indipendente (PR #145)

| Cosa | Com'era | Cosa ho fatto | Perché | Prova |
|---|---|---|---|---|
| Soglia del layout compatto (critica 1) | `@media (max-width: 600px)`: la finestra si apre a 560 px e restava sempre stretta (solo icone, colonne una sotto l'altra) | Soglia a 440 px | A 560 px la finestra deve essere come nel mockup | E2E «a 560 px la finestra ha il layout largo» (parola dell'esito visibile, Carlo e Capo affiancate) |
| Conteggi difetti e attese (critica 3) | Testo | Pulsanti che filtrano per colonna ed esito; aggiunto «Da fare (mia colonna)»; «Azzera filtri» nello stato vuoto | Un clic per il compito più frequente | E2E «esito scritto via API» |
| Ritorno all'elenco (critica 4) | Nessuna evidenziazione, fuoco perso | L'ultima voce aperta è evidenziata e riprende il fuoco | Da tastiera si riparte da dove si era | nessuna automatica: da verificare nella prova reale |
| «Salva e vai alla prossima da fare» (critica 5) | Solo «Salva prova» | Pulsante nel modulo, se c'è una voce da fare dopo (nell'ordine dei filtri) | Meno clic su 775 voci | nessuna automatica: da vedere nella prova reale |
| «cambiata» (critica 6) | Stessa classe di INVIO/CANC (pallino rosso) | Classe `chg` con pallino neutro, come nel mockup | Non deve sembrare un pericolo | grafica, a occhio |
| Testi (critica 9) | «Senza Inizia prova l'inizio è stimato» e «Sola lettura» su ogni voce; titolo «Collaudo SearchJob» | Tolta la prima frase (falsa: il modulo si apre solo da «Inizia prova»); «Sola lettura» solo se la colonna è vuota; titolo «Collaudo» come nel mockup | Testi falsi o ripetuti | E2E (titolo) |
| Elenco (critica 10, in parte) | Nessun «Carico…», errore delle voci senza «Riprova» | Aggiunti «Carico le voci…» e «Riprova» | Poco costo | nessuna automatica |
| Tasti nella scheda (revisione 1) | Esc e Alt+frecce agivano anche con il modulo aperto | Ignorati con il modulo o la vista grande aperti; `preventDefault` su Alt+frecce | Una prova scritta a metà non si perde | unitario `collaudo-flusso.test.tsx` |
| Giro nuovo (revisione 3) | Gli esiti del giro vecchio restavano fino al rinfresco | `reset()` degli esiti al successo del «Nuovo giro» | Nessun esito vecchio sulle voci nuove | unitario «reset» |
| Screenshot (revisione 4 e 5) | Si ricaricavano a ogni nuovo tentativo; filtro `image/*` | Nomi già caricati ricordati per file; solo PNG, JPEG, WebP, con messaggio sui file scartati | Niente doppioni sul server; messaggio chiaro | unitario «oltre 10 MB serve un messaggio» (tipo e dimensione) |

Non applicati (costo o rischio non giustificati in questa PR; da riprendere se la prova reale li chiede):
- **Critica 5, tasti 1-5 e Ctrl+Invio**: scorciatoie nuove da scrivere e da insegnare; «Salva e vai alla prossima» copre il caso comune.
- **Critica 7 (Monitor con limite «Mostra tutte»)**: già motivato sopra, il riquadro scorre.
- **Critica 8 (celle cliccabili)**: vanno tenute fuori dall'ordine del Tab, con un test di tastiera; idea per dopo.
- **Critica 10, `aria-label` della riga senza gli esiti e clic sul gruppo con filtro attivo**: da valutare con un lettore di schermo vero.

## Secondo giro del critico (06/12/2026)

Un secondo critico indipendente ha dato 7,5/10 alla finestra (letta dal codice, non dal vivo) e proposto 8 migliorie.
Applicate 1-4 e 6, in parte la 5; scartate 7 e in parte 8. Prove: `frontend/tests/unit/collaudo-migliorie.test.tsx`
(13 test) e, a 560×820, l'ultimo test di `frontend/tests/collaudo.spec.ts` (eseguito dalla CI: Ollama acceso in locale).

### Applicate
1. **Scorciatoie per l'esito (critica 1).** Com'era: 4-5 clic a voce. Ora: nel modulo i tasti 1-5 scelgono Ok, Difetto,
   In attesa, Bloccata, Saltata (solo fuori da input, textarea e select) e Ctrl+Invio salva e passa alla prossima da
   fare (senza «prossima» salva e basta). I titoli dei pulsanti dicono «Ok (tasto 1)» e «Ctrl+Invio»; il fuoco entra nel
   modulo all'apertura, così i tasti funzionano subito. Scostamento dal mockup: nessun elemento nuovo, solo titoli.
   Prova: unit sui tasti e sui titoli; E2E (cifra fuori dal campo sceglie, nel campo si scrive, Ctrl+Invio salva).
2. **Righe che dicono il difetto (critica 2).** Com'era: solo «difetto» e #PR. Ora: dopo l'elemento, lettera della
   gravità (B/M/G/C) e titolo tagliato con ellissi (max 45% della riga), tooltip «Grave: titolo». Senza gravità o
   titolo la riga non si rompe. Scostamento dal mockup: elemento in più nella riga (colore `--er` da `tema.css`).
   Scartata l'età per le righe «in attesa»: nella riga non c'è un dato affidabile di quando la voce è passata in attesa.
   Prova: unit su tre casi; E2E controlla il taglio (`scrollWidth > clientWidth`).
3. **Chip «Da fare mie» e «Difetti» (critica 3).** Com'era: scorciatoie solo dai conteggi in testata. Ora: due chip
   sotto la ricerca con contatore; un tocco applica solo quel filtro (la ricerca resta), il secondo lo toglie.
   Scostamento dal mockup: riga di chip nuova. Prova: unit (contatori, applica e toglie, assenza senza colonna propria) ed E2E.
4. **Gruppi (critica 4).** Com'era: solo il primo aperto, nessuna memoria. Ora: «Apri tutti», «Chiudi tutti»,
   «Prossimo gruppo con voci da fare» (cerca nella propria colonna, gira in tondo, apre e porta in vista) e gruppi aperti
   in `localStorage` (`collaudo-gruppi`; memoria rotta = come prima). Scostamento: i tre comandi stanno in una riga sopra
   i gruppi, non dentro la riga `colhead` (è «sticky» e a 560 px non c'era spazio). Prova: unit (ricordo tra due visite,
   giro in tondo, memoria rotta) ed E2E con ricaricamento.
5. **Sintesi tra colonne (critica 5, parte).** Ora sopra le colonne: «Carlo: difetto · Capo: da fare» (`collaudo-sintesi`).
   Scartato l'esito compresso con dettaglio comprimibile: cambia il modo di leggere la scheda, 3 ore e rischio su una
   schermata già approvata. Prova: E2E (la sintesi dice «da fare»).
6. **Stato vuoto con i filtri attivi (critica 6, parte).** Ora «Nessuna voce con questi filtri.» seguita da
   «Attivi: ricerca «x», esito «Difetti»…». Scartati i chip rimovibili: «Azzera filtri» e il menu bastano.
   Prova: unit su `describeFilters`.

### Scartate
- **Critica 8, contrasto 11-12 px.** Non verificabile senza vedere la pagina; i colori sono quelli del mockup. Da guardare
  nella prova reale della regia.
- **Critica 8, bozza della nota con Alt+frecce.** Già coperto: con il modulo aperto i tasti di navigazione non fanno nulla
  (`ItemSheet`, controllo `writing`), quindi una bozza non si perde.

### Limite dei test
happy-dom con React non regge un `keydown` su input e textarea (errore interno `inst.tag`), per questo «il numero nel
campo di testo si scrive» e «Ctrl+Invio dentro un campo» sono provati solo nell'E2E in Chromium.

### Correzioni dopo la revisione e terzo critico (voto 8/10, dal codice)
- **Celle della striscia (critica 7 del secondo giro, critica 1 del terzo): ora applicata.** Prima scartata (7×12 px,
  decorative); due critici indipendenti le chiedono, quindi sono pulsanti che aprono la voce, `aria-label`
  «<id> <elemento>: Carlo: … · Capo: …», fuori dall'ordine del Tab (`tabIndex=-1`; resta l'elenco per la tastiera).
  Non più `aria-hidden`. Negli E2E la riga si cerca per `data-testid` perché il nome della cella inizia come quello
  della riga. Prova: unit `collaudo-gruppi.test.tsx` ed E2E.
- **Contatore difetti nell'intestazione del gruppo (terzo critico 2).** Pallino rosso (`--er`) con il numero di voci con
  difetto in una colonna qualsiasi, visibile a gruppo chiuso; a zero non compare. Il chip «Difetti» è nella riga sotto
  la ricerca, fuori dal menu, sempre visibile (provato nell'E2E). Prova: unit e E2E.
- **Sintesi con icona e parola** (revisione): usa `OutcomeMark`, mai solo la parola.
- **Salto di gruppo** (revisione): il cursore vale solo finché non si apre un'altra voce.
- **Memoria dei gruppi** (revisione): si tengono solo gli id che esistono ancora; se non ne resta nessuno, come la prima
  volta (primo gruppo aperto). Conseguenza voluta: «Chiudi tutti» non si ricorda tra due visite. Prova: `"{}"`, `"x"`,
  id vecchi, `[]`.
- **J e K (terzo critico 5).** Voce successiva/precedente anche con J/K, fuori dai campi e con modulo chiuso, senza il
  conflitto di Alt+frecce con «indietro» del browser (Alt+frecce resta).
- **Già coperti:** terzo critico 3 (sintesi, fatta) e 7 («Azzera filtri» è già nel corpo dello stato vuoto).
- **Scartati:** 4 (Invio/«n»/frecce destra-sinistra e legenda «?»: tasti nuovi da insegnare, la finestra ha già
  scorciatoie nei titoli; da riprendere se servono), 6 (striscia compressa: cambia il disegno approvato nel mockup),
  8 (contrasto, ring e troncamenti: da vedere dal vivo nella prova reale della regia).

## Voci aperte (decisione di Carlo, 06/12/2026: blocco chiuso a 8/10, niente F3c)
Le giudicherà dal vivo il capo nel suo collaudo; nessun critico ha visto la finestra dal vivo (Ollama acceso).
- **Salto da tastiera alla prossima voce da fare o con difetto.** Oggi le frecce passano una voce per volta e
  «Prossimo gruppo con voci da fare» salta per gruppo; le celle sono fuori dal Tab. Dove: `GroupList.tsx`
  (`moveFocus`, `nextWithTodo`), `ItemRow.tsx` (la riga non dice quale colonna ha il difetto). Critico finale, 8/10.
- **Un filtro attivo apre tutti i 16 gruppi** (`isOpen = filtering || …` in `GroupList.tsx`): con testata e filtri in
  820 px lo scorrimento dei risultati è faticoso. Idea: aprire solo i gruppi con risultati e tenere ferma la testata
  (`RoundHeader.tsx`, `tema.css`). Critico finale, 8/10.
