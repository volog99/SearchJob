# Critica degli agenti al prototipo (variante F, «bordi marcati»)

**Stato (05/12/2026, verifica finale):** 130 voci su 130 nel registro: 109 fatte, 18 fatte diversamente, 3 non fatte
(C123, C129, C130). `crawl.py` 5022 elementi su 81 rotte, 0 guasti; `keys.py` 102 OK; `tinte.py` 0 errori. Versione
pubblicata: nessuna nuova; la live resta `1796504333-f690` perché contiene modifiche dell'utente non ancora nel
sorgente (dettagli in `README.md`).

Data: 05/12/2026. Rapporti uniti in un solo documento; i rapporti originali stanno nella cartella temporanea
indicata in fondo («Le prove»).

## I cinque critici
Ognuno ha aperto il prototipo (`index.html`) con Playwright a 1366×768 e ha verificato i problemi con screenshot o DOM.

| Sigla | Critico | Cosa ha guardato |
|---|---|---|
| G | Grafica | Coerenza visiva, tipografia, colori, spaziature, aspetto «premium» (35 rotte, 70 immagini, con Google Fonts caricati) |
| U | Usabilità | 10 compiti eseguiti cliccando (Nielsen, Hick, Fitts, carico cognitivo) |
| A | Accessibilità | WCAG 2.2 AA e solidità tecnica: tastiera, focus, zoom 200%, contrasti, ARIA (35 rotte, font esterni bloccati) |
| R | Utente reale | Una settimana di tre persone: Franco (47 anni, magazziniere, NASpI), Giulia (24, neolaureata, ibrido), Luca (38, sviluppatore, remoto estero) |
| F | Fattibilità | Verità del prototipo rispetto a codice reale, spec e `BACKEND-NUOVO.md` (78 rotte) |

Nella colonna «Critici» il numero dopo la sigla è il numero della voce nel rapporto originale (G5 = voce 5 della
grafica; «U-manca» = elenco «Cosa manca» dell'usabilità).

## Conteggio dopo l'unione dei doppioni
Voci di partenza: 142 (133 nelle tabelle dei cinque rapporti più 9 «cosa manca» scritti fuori tabella).
16 voci sono confluite in righe di altri critici (doppioni); 4 voci contenevano più problemi e sono state divise.

| Critico | Alto | Medio | Basso | Manca | Totale |
|---|---|---|---|---|---|
| 8 | 36 | 48 | 26 | 12 | **130** |

## Le 10 cose da fare per prime
Scelte per impatto sull'utente (fiducia, privacy, blocchi, uso quotidiano).
1. **C5 (+C35, C36, C37)** Fedeltà ai fatti: nel CV nessun dato non confermato, l'AI non propone numeri, nessuna risposta o distanza attribuita all'utente.
2. **C6** Cassaforte chiusa: il prototipo promette ricerche che il codice ferma; decidere DPAPI o dire la verità.
3. **C7 (+C38)** Promesse di privacy false: «il provider non sa mai chi sei» e «l'indirizzo resta sul PC».
4. **C4** Aggiungere a mano annunci e candidature fatte fuori, con il Registro per il CPI completo.
5. **C3 (+C14)** Layout che regge lo zoom 125–200% e testo più grande (oggi la pagina Annunci diventa illeggibile).
6. **C1** La ricerca salvata deve essere quella impostata (filtri attivi e nome dai filtri reali).
7. **C8 (+C33)** Primo avvio: lettura del CV senza AI, scelta dell'AI subito dopo, stato «senza AI» chiaro.
8. **C29 (+C30)** Righe di Annunci, Candidature, Aziende e Contatti raggiungibili con la tastiera; focus al cambio pagina.
9. **C21 (+C22, C23)** Finestra della candidatura: azione sempre visibile, lettera modificata prima della compilazione, Annulla e contatori aggiornati dopo l'invio.
10. **C2 (+C17)** Apprendimento di un sito con login: pulsante che apre davvero la pagina di accesso, anteprima del sito giusto.

## Tabella unica

Colonna «Dove»: P = prototipo, S = spec, B = backend, BN = `BACKEND-NUOVO.md`.

### Critico

| # | Gravità | Area | Rotta / elemento | Problema | Soluzione | Dove | Critici |
|---|---|---|---|---|---|---|---|
| C1 | Critico | usabilità | `#annunci` › Nuova ricerca › «In minuti di viaggio» (45 minuti) | Scelti 45 minuti, Carrellista e Indeterminato: «Filtri attivi» mostra solo «Carrellista, Indeterminato»; il nome salvato e il toast dicono «Carrellista, Bologna e 30 km». Si salva una ricerca diversa da quella impostata. | Ogni controllo cambiato diventa subito un chip in «Filtri attivi», distanza compresa («entro 45 min da Bologna»). Nome automatico ricalcolato dai filtri reali finché l'utente non lo scrive a mano. Passando da km a minuti si converte il valore e si evidenzia il chip. | P | U1 |
| C2 | Critico | usabilità | Apprendimento sito › «Accedi tu nella finestra, io aspetto» | Nessuna finestra si apre: a sinistra c'è un'anteprima disegnata. Le azioni sono solo «Salva le credenziali», «Ho fatto l'accesso», «Rispondi dopo»: chi non sa dove accedere resta bloccato o mente con «Ho fatto l'accesso». | Pulsante principale «Apri la pagina di accesso» che apre la finestra vera del browser controllato; stato «Finestra aperta: accedi lì»; l'app riconosce da sola l'accesso riuscito e riprende. «Ho fatto l'accesso» solo come secondario. | P | U2 |
| C3 | Critico | accessibilità / utente | Zoom 125% (1093×614 effettivi) e 200% (683×384), tutte le rotte | A 125% la colonna «Annuncio» si stringe a una lettera, linguette su 3 righe, «Mappa» tagliata, 20 testi tagliati. A 200% la barra laterale resta a 231 px; in Candidature l'elenco sparisce (4 px); in Annunci tabella fuori a destra e scroll in due direzioni; in AI › ruoli intestazioni sovrapposte e nomi spariti; barra di stato tagliata su 35/35 rotte; il «6» rosso sopra la campanella. WCAG 1.4.4 e 1.4.10. | Punto di rottura sotto ~1000–1200 px: barra laterale a sole icone (56 px) o a cassetto; elenco a tutta larghezza e dettaglio come pannello sovrapposto o pagina con «← Elenco»; colonna titolo `min-width:260px` che va a capo; tabella ruoli a schede; barra di stato su una riga con ellissi; intestazione a sole icone. Aggiungere 1093×614 e 911×512 (150%) al crawler come viewport di prova. | P | R1, A4 |
| C4 | Critico | utente | `#candidature` «Candidati da un annuncio»; `#obblighi` Registro delle ricerche | Nessun modo di aggiungere un annuncio o una candidatura trovati fuori dall'app (link LinkedIn o Subito, cartello, passaparola, visita di persona, agenzia). Il Registro per il CPI prende solo da Candidature: mancano proprio le ricerche di persona o al telefono che la NASpI chiede. | In Candidature «Aggiungi» con 3 vie: incolla link, incolla testo o foto (l'AI estrae i campi, poi la stessa valutazione); «Candidatura fatta fuori» con canale e data. Ogni voce entra nel Registro. Bookmarklet locale «Salva in SearchJob». | P (+ B) | R2 |
| C5 | Critico | fattibilità | `#cv-rossi`, anteprima A4 e scheda «Fedeltà ai fatti» | L'anteprima stampa «Carico e scarico di 40 mezzi al giorno», mentre `#sistemare` dice «Finché non confermi, il CV non lo usa» e la scheda segna «1 da confermare». Il CV da inviare contiene un dato non confermato. | Finché il dato non è confermato: niente riga nel CV, al suo posto un segnaposto tratteggiato «da confermare… [Conferma] [Togli]» visibile solo nell'editor. «Usa per la candidatura» e «Scarica» spenti finché ci sono dati da confermare, con il motivo. | P | F1 |
| C6 | Critico | fattibilità | Stato «Cassaforte chiusa»; `#impostazioni-sicurezza` › Cassaforte | Il prototipo dice «Le ricerche continuano; gli invii aspettano». Nel codice è falso: `ai/runner.py:113` legge la chiave AI dalla cassaforte, `core/keys.get_key` (Adzuna, Jooble) alza `VaultLocked`, la `PiiMap` è cifrata nella cassaforte, Indeed (`jobspy/indeed.py:81`) si ferma. Con il blocco dopo 30 minuti la ricerca delle 14:30 di un PC inattivo non valuta niente. BN #45 non lo annota. | (a) Backend: chiavi delle fonti e dei provider AI in un secondo livello sbloccato all'avvio con DPAPI di Windows, separato dalla cassaforte di password dei portali e documenti. (b) Prototipo: la striscia dice la verità («restano EURES, InPA e le fonti senza chiave») e blocco automatico predefinito «Mai». Il critico consiglia (a). Vedi «Decisioni». | S + B + P | F2 |
| C7 | Critico | fattibilità | `#impostazioni-sicurezza` › «Cosa esce dal PC» | «Il provider non sa mai chi sei» è falso: la pseudonimizzazione (`privacy/recognizers.py`) toglie nome, email, telefono, indirizzo, CF, IBAN, luogo di nascita, ma datori di lavoro, date, comune e dettagli unici delle esperienze partono così come sono e bastano a identificare una persona. | Togliere la frase. Scrivere: «Il provider non riceve nome, contatti, indirizzo, codice fiscale e IBAN. Riceve aziende, date e mansioni: servono per scrivere il CV.» Elencare i tipi davvero sostituiti. | P | F3 |
| C8 | Critico | fattibilità | Primo avvio, passo 1 «Il tuo CV» prima di «Scegli come usare l'AI» | Il CV si legge e se ne propongono i dati prima che esista un provider AI, ma nel backend le proposte vengono da `analista_documenti`. Con «Lo faccio dopo» la pagina dice «La prima ricerca è partita da sola», ma senza AI non c'è punteggio. BN #1–#4 non annota la dipendenza. | Passo 1: lettura deterministica (Europass e LinkedIn con `profiles/imports/`, regex per contatti, date, patenti), poi subito la scelta dell'AI («Per leggere il resto serve un'AI»). Con «Lo faccio dopo» la prima ricerca raccoglie e filtra senza punteggi e lo dice («ordinati per data e distanza»). | P + S + BN | F4 |

### Alto

| # | Gravità | Area | Rotta / elemento | Problema | Soluzione | Dove | Critici |
|---|---|---|---|---|---|---|---|
| C9 | Alto | grafica | Tutte · `.box` | Bordi a 4,45:1 più anello nero, ombra e filo colorato di 2 px: ogni riquadro è una cornice spessa; con 4–9 riquadri per pagina l'occhio legge le cornici prima dei dati. Opposto di «riposante» e di Linear/Attio (1,2–1,6:1). | Bordo esterno ≈1,5:1, niente anello nero, ombra solo sulle finestre; zone separate da spazio e fondo appena più chiaro; contorno forte solo per hover/focus/selezionato. | P | G1 |
| C10 | Alto | grafica | Tutte · tinte ghiaccio/salvia/sabbia | Il significato delle tinte cambia da pagina a pagina (Preferenze, Annunci, Candidature, finestre, Risultati): l'utente non può impararle. | O le tinte spariscono (consigliato: un solo neutro), o si applicano per regola nel codice (tipo di dato → tinta) con un test. Mai tinte sulle finestre. | P | G2 |
| C11 | Alto | grafica | Tutte · arancio `#F67E42` | Accento usato per interruttori, barre dei dati, avanzamento, spinner, focus, il valore «0» di «Sopra soglia», righe attive: non segna più «ora / soglia / selezionato»; Risultati diventa un grafico arancione (29 elementi). | Interruttore acceso bianco su grafite, barre in `--tx2`, avanzamento in `--tx`, focus ad anello bianco 2 px. Arancio solo per ora, soglia, riga selezionata; ≤ 3 elementi per schermata. (A misura il focus arancio a 7,9:1: regge come contrasto.) | P | G3 |
| C12 | Alto | grafica | Colloquio, Offerta, La settimana, Risultati, Da sistemare, Pannello vuoto | Il primo riquadro tocca il sottotitolo (0 px); in Offerta e Risultati i link a destra poggiano sul bordo. Altre pagine 16, 24 o 30 px. | Un solo componente «testata di pagina» con `margin-bottom:24px`; link a destra allineati alla linea di base del titolo. | P | G4 |
| C13 | Alto | grafica / usabilità / accessibilità | `#annunci` · barra dei filtri | A 1366 px al 100% le etichette vanno a capo dentro controlli alti 28 px («Nuovi da / oggi», «Sopra la / soglia», «Tragitto: / qualsiasi», «Contratto: / tutti», «Ordina: / punteggio»); il sottotitolo spezza «9 / dei 14». È la pagina più usata. | Viste a segmenti con `white-space:nowrap` ed etichette corte («Nuovi 14», «Sopra soglia 17»); menu che mostrano solo il valore («≤ 30 min»); i chip in un «Filtri (2)» se manca spazio; Elenco/Mappa come interruttore a icone o nella testata; sottotitolo su una riga. | P | G5, U17, A20 |
| C14 | Alto | grafica / utente | Tutte · tipografia; `#impostazioni-generale` | 15 dimensioni di carattere; il 12 px è la più usata, anche per frasi intere in grigio; il 52% dei caratteri di Annunci è a 12–13 px. Nessuna «Dimensione del testo» in Generale. Il contrasto va bene, la misura no (Franco, 47 anni). | Scala a 6 gradini: 12 (solo etichette brevi), 14 (corpo), 15/16, 20, 26, 44; spiegazioni a 13–14 px in `--tx2`. In Generale «Dimensione del testo: normale · grande · molto grande» (100/112/125%) con layout provati a quelle misure (vedi C3). | P | G6, R8 |
| C15 | Alto | grafica | Tutte · caratteri | Inter e Geist Mono da `fonts.googleapis.com`: ogni apertura manda l'IP a Google; offline si ripiega su Segoe UI e cambia tutta la grafica. | Inter variabile e Geist Mono in `woff2` nel bundle (OFL), `font-display:block` breve, `size-adjust` sul ripiego. Vedi «Decisioni». | P | G7 |
| C16 | Alto | grafica | Impostazioni · barra laterale | Il sottomenu si apre dentro la barra: 929 px in 744 visibili; Sicurezza, Manutenzione, Registro, Avanzate e «Stati dimostrativi» sotto la piega. | Seconda colonna di 200 px con il sottomenu (come Linear Settings), oppure barra principale a sole icone dentro Impostazioni. | P | G8 |
| C17 | Alto | usabilità | Apprendimento sito, anteprima e diario | Incollato `lavoro.magazzinifelsinei.example/posizioni`, l'anteprima mostra «Rossi Logistica» e il diario legge «/carriere»: si impara un sito diverso da quello dato. | Anteprima e diario usano sempre dominio e percorso inseriti; nel prototipo il sito finto prende il nome dal dominio. | P | U3 |
| C18 | Alto | usabilità | `#impostazioni-ai` › Budget › «Tetto mensile» | Accetta 0,30 € (sotto i 0,38 € spesi) e «abc» senza errore; «cioè a…» e la barra di stato non cambiano; non si capisce se è salvato. | Campo numerico con «€» e controllo immediato; sotto la spesa avviso in riga con conferma; ricalcolo dal vivo; toast «Tetto: 3,00 € · Annulla». | P | U4 |
| C19 | Alto | usabilità | Primo avvio, passi 1→2; Profilo | Passo 1 promette «4 esperienze, 1 attestato: al passo dopo controlli», il passo 2 mostra solo nome, telefono, email, indirizzo. Il Profilo dice «2 esperienze», la lettura «1 pagina» (altrove 2). | Il passo 2 mostra anche esperienze e attestato con «Giusto / Correggi»; un solo conteggio dalla stessa lettura. | P | U5 |
| C20 | Alto | usabilità | Primo giorno e «Pagine vuote»: barra laterale, intestazione, barra di stato | Il Pannello dice «la prima ricerca è partita», Annunci «Nessun annuncio», ma restano Annunci 3, Candidature 1, Da sistemare 6, campanella 3, «9 di 14 valutati», «Spesa AI 0,38 €». | Badge, contatori e barra di stato calcolati dallo stesso stato della pagina; controllo su ogni stato dimostrativo. | P | U6 |
| C21 | Alto | usabilità | Finestra della candidatura (`#candidature-rossi`) | Dopo le 5 fasi «Apri il modulo compilato» sta a y=778, sotto la piega; scorrendo escono intestazione e «Chiudi»; «Ho premuto Invia» si vede solo scorrendo. | Piè fisso con l'azione del momento; intestazione fissa; fasi finite ridotte a una riga («5 di 5 fatte ›»). | P | U7 |
| C22 | Alto | usabilità | Finestra della candidatura, «Titolo del messaggio» e «Lettera» | Si modificano dopo «Compilo i dati»: non si capisce se le modifiche arrivano nel modulo già compilato. | Rilettura e modifica prima della fase «Compilo»; dopo, sola lettura con «Modifica e ricompila». | P | U8 |
| C23 | Alto | usabilità | `#candidature` dopo «Ho premuto Invia» | Rossi diventa «Inviata» ma «14 inviate», «Tutte 15», «In attesa 9» e il badge non cambiano; il toast non ha Annulla. | Toast «Segnata come inviata · Annulla» (10 s); ricalcolo di contatori e badge; «Inviata (segnata da te)» finché non arriva una conferma email. | P | U9, U-manca (Annulla) |
| C24 | Alto | usabilità | `#annunci` › Ordina › «Migliori vicino a casa» | Il toast conferma ma l'ordine resta identico a «punteggio» (86-81-77-74-71-68): non si capisce se ha funzionato né cosa significa. | Nel menu una riga col criterio; nell'elenco il valore combinato o la penalità («−4 per il tragitto»); se coincide col punteggio lo si dice. | P | U10 |
| C25 | Alto | usabilità | `#annunci`, riga dell'elenco | Lo stato più importante («colloquio oggi 16:30», «offerta ricevuta») è in coda alla riga ed è tagliato con l'ellissi. | Stato come etichetta sulla riga del titolo o colonna «Stato»; si taglia il comune, mai lo stato. | P | U11 |
| C26 | Alto | usabilità | Ctrl K | Non trova «budget», «spesa», «documento», «carica», «confronta», «fonte rotta», «annulla»; «indirizzo» porta ad «Aggiungi un sito». A palette vuota i primi comandi sono manutenzione e Stati dimostrativi. | Indicizzare sezioni di Impostazioni e Profilo con sinonimi; a palette vuota «Recenti» e azioni frequenti; manutenzione solo cercandola. | P | U12 |
| C27 | Alto | usabilità | Annunci › «Candidati» (pulsante e tasto C) | Un clic crea subito una bozza e porta in Candidature (si perde il posto); la bozza non si può scartare; basta premere C per sbaglio. | Si resta in Annunci con toast «Bozza creata · Apri · Annulla»; nella bozza «Elimina bozza». (Vedi anche C76.) | P | U13, U-manca (Annulla) |
| C28 | Alto | usabilità | Intestazione: Attività, Da sistemare, campanella; «Dall'ultima volta»; barra di stato | Tre centri di stato con icone diverse; lo stesso evento (Lever) in 5 posti. | Un solo centro «Avvisi» con «Da fare tu (6)» e «Notizie (3)»; attività in corso solo nella barra di stato; ogni evento ha un posto principale, altrove un collegamento. | P | U14 |
| C29 | Alto | accessibilità | `#annunci`, `#candidature`, `#aziende`, `#contatti`: righe delle tabelle | Righe cliccabili solo col mouse: niente `tabindex` e nessun elemento focalizzabile (in Annunci solo «Salva»). Con la tastiera 13 candidature su 14 sono irraggiungibili; le frecce in Annunci funzionano solo se il focus è sul `body`. WCAG 2.1.1. | Nella prima cella un vero `<a href="#…-<id>">` che copre la riga (`::after{inset:0}`); frecce attive con focus dentro la tabella; «j/k per scorrere» nel piè; `aria-current` al posto di `aria-selected` sulle `tr`. | P | A1, A2 |
| C30 | Alto | accessibilità | Tutte le rotte, cambio di pagina | Dopo Enter su una voce di menu o un link il focus finisce sul `BODY`: lo screen reader non legge la pagina nuova, servono 22 Tab per tornare al contenuto. WCAG 2.4.3. | Dopo ogni `render()` da `hashchange`: focus sull'`h1` (`tabindex=-1`, `preventScroll`); nei cambi di selezione focus sulla riga scelta; regione `role=status` che legge «Annunci, pagina caricata». | P | A3 |
| C31 | Alto | utente | `#preferenze` «Zona e tragitto»; primo avvio passo 3 | In sede / ibrido / remoto esiste solo nella Nuova ricerca: il punteggio non sa che Giulia vuole l'ibrido né che Luca vuole solo remoto. | Prima voce di «Zona e tragitto»: «Dove vuoi lavorare: in sede · ibrido · da remoto»; con ibrido «giorni in ufficio al massimo»; con solo remoto zona e tragitto si nascondono. Stessa domanda nel primo avvio. | P (+ B) | R3 |
| C32 | Alto | utente | `#preferenze`, `#impostazioni-fonti` «Lavoro da remoto» | Nulla per il remoto all'estero (paese dell'azienda, fuso, autorizzazione al lavoro, valuta, lordo annuo, dipendente estero / B2B / EOR). Le fonti remote dicono «nessun annuncio adatto» senza dire perché. | Gruppo «Lavoro da remoto» nelle Preferenze; riga della fonte «0 adatti su 212 letti: 180 solo USA, 20 fuso incompatibile…». | P (+ B) | R4 |
| C33 | Alto | utente / usabilità | Primo avvio passo 4 «Come usare l'AI» | Gergo (Ollama, Claude Pro o Max, chiave a consumo, cassaforte, 16 GB), nessuna scelta consigliata; «Finisci» passa senza scelta e l'utente resta senza punteggi senza capirlo. | L'app legge la memoria del PC e consiglia una via («Il tuo PC ha 8 GB: ti consiglio la chiave a consumo, circa 2 € al mese, la paghi tu al fornitore»); nomi tecnici in piccolo; senza scelta «Finisci senza AI: niente punteggi finché non la imposti». | P | R5, U29 |
| C34 | Alto | utente | `#impostazioni-fonti` «Avvisi via email» | LinkedIn giustamente non è una fonte, ma la via lecita (leggere le email di avviso di LinkedIn, Indeed, Subito) non è spiegata: la riga dice solo «Letti dalla casella». | Riga «Avvisi di LinkedIn, Indeed, Subito via email» con guida in 3 passi e portali riconosciuti; annunci con la fonte vera («LinkedIn, avviso del 3 dic»). | P (+ B) | R6 |
| C35 | Alto | fattibilità | `#cv-rossi`, «Rendi più concreto» (dati `CVP`) | L'AI propone numeri inventati («ridotto del 30% gli errori», «circa 300 pallet al giorno») che l'utente conferma con un clic. Il backend (`cv/fidelity.check_fidelity`, `FidelityError`) li blocca: il prototipo disegna il contrario della regola. | «Rendi più concreto» non scrive numeri: fa una domanda («Quanti pallet movimenti in un turno?») e la risposta dell'utente diventa il fatto, con la fonte. Togliere dai dati finti le proposte inventate. | P + S | F5 |
| C36 | Alto | fattibilità | `#colloquio-gardini`, domanda 7 | Risposta già scritta «In autobus, circa 15 minuti»: un fatto mai detto dall'utente, calcolato da Bologna Centrale, mentre l'utente è automunito. | Campo vuoto con suggerimento «Stima: 15 min in autobus da Bologna Centrale. Scrivi tu come ci arrivi» e [Usa la stima] con conferma. | P | F6 |
| C37 | Alto | fattibilità / usabilità | `#annunci-rossi` «Perché 86»; dettaglio «Perché 74» | «Tu sei a 24 km» e «A 7 km da casa» senza indirizzo nel Profilo: i tragitti partono dalla stazione. È un fatto falso sull'utente e pesa sul punteggio. | «Da Bologna Centrale sono 24. Aggiungi l'indirizzo»; il motivo non tocca il punteggio finché la distanza è stimata. | P + B (score) | F7, U32 |
| C38 | Alto | fattibilità | Tragitti in `#annunci-*`, `#offerta-coop`, filtro «Entro 30 min»; testi del primo avvio | Tempi in treno e autobus promessi, ma il backend usa OSRM (solo auto, bici, piedi) su un server esterno (FOSSGIS); «li calcolo da casa; resta sul PC» è falso. Il punto di partenza senza indirizzo è «stazione di Bologna Centrale» nel prototipo e «centro della zona» in BN e nel primo avvio. | Mezzi pubblici con GTFS (TPER, Trenitalia) e router locale, oppure solo auto/bici/piedi con «mezzi: non ancora». Indirizzo: geocodifica locale e coordinate arrotondate verso OSRM, o OSRM locale; «resta sul PC» solo se vero. Un solo testo per la partenza senza indirizzo. | S + BN + P | F8, U29 |
| C39 | Alto | fattibilità | `#impostazioni-fonti` › Regole di lettura e riga Indeed | «Se un sito vieta la lettura automatica, SearchJob non lo legge», ma Indeed è attivo (21 annunci su 47) e `#impostazioni-avanzate` ammette che i suoi termini la vietano. Lo spec §7.1 non prevede lo scraping di Indeed. | Etichetta su Indeed «Eccezione accettata da te il …» con [Spegni]; regola «… salvo le eccezioni che accetti tu (1)»; decisione registrata nello spec. | P + S | F9 |
| C40 | Alto | fattibilità | `#impostazioni-ai`: Budget contro Modelli per ruolo | Proiezione 3,90 € contro stima dei ruoli 2,83 €; ripartizione «62% valutazione, 25% CV e lettere» contro 13% e 54% calcolati dai costi dei ruoli. | Una sola fonte di numeri (o la differenza spiegata: «uso tipico» contro «ritmo di questo mese»); percentuali ricalcolate dagli stessi dati. | P | F10 |
| C41 | Alto | fattibilità | `#impostazioni-ai` › «Tetto mensile» | Un solo tetto globale, mentre il backend ha un budget per collegamento (`monthly_budget_eur`) e un tetto per le chiamate automatiche (`auto_ai_monthly_cap_eur`, 2 €), persi. «Al tetto passa al modello sul PC» vale solo se Ollama c'è. | In BN: tetto globale nuovo o tetto per provider nelle Chiavi; il tetto automatico resta; testo condizionale («… si ferma: nessun modello sul PC»). Vedi «Decisioni». | BN + P | F11 |
| C42 | Alto | fattibilità / usabilità | Funzioni dell'app e del backend sparite dal prototipo | Nessun ingresso per: confronto di 2–3 annunci (`job_compare.py`, ruolo «Consigliere del confronto» in elenco); storie STAR+R e «dopo il colloquio» (`stories.py`); ruoli vicini ESCO e revisione LinkedIn (`career.py`); candidature spontanee (backend completo, nel prototipo solo impostazioni); ricerca corsi (`courses.py`); agenzie per il lavoro (`jobs/data/agencies.yaml`). | Prototipo: Confronta (2–3 righe in Annunci), «Candidatura spontanea» in `#aziende-<id>` e scheda «Spontanee», riga «Agenzie per il lavoro (7)» in Fonti, Storie nella Banca risposte, «Mansioni vicine» in Preferenze. Oppure lo spec registra la rimozione. Vedi «Decisioni». | P (o S) | F12, U-manca (confronto annunci) |
| C43 | Alto | fattibilità | `#impostazioni-candidature` («Nessuna parte senza il tuo ok») | Sparisce la modalità di invio dello spec §8.4 (Manuale / Con approvazione / Automatica sopra la soglia) e la `spont_mode` «C: automatica» del backend, senza una decisione. | Decisione nello spec: togliere la modalità automatica (anche dal backend) o mostrarla nel prototipo con i limiti. Vedi «Decisioni». | S + BN | F13 |
| C44 | Alto | fattibilità | `#risultati` («Niente esperimenti sui selezionatori»), correzione #47 | La correzione toglie gli esperimenti A/B, ma backend (`insights/experiments.py`, `stats.py`) e spec li hanno: codice vivo senza interfaccia, BN non dice nulla. | Voce in BN: esperimenti spenti di default e sezione dello spec tolta, oppure opzione avanzata. Vedi «Decisioni». | BN + S | F14 |

### Medio

| # | Gravità | Area | Rotta / elemento | Problema | Soluzione | Dove | Critici |
|---|---|---|---|---|---|---|---|
| C45 | Medio | grafica | Candidature, Contatti, Aziende, Obblighi, La settimana, contatori | Geist Mono per date e testo («oggi 16:30», «mai») e contatori, mentre in Annunci gli orari sono in Inter; colore delle date che cambia per riga senza legenda. | Date in Inter con `tabular-nums`; mono solo per tasti, chiavi API, file; urgenza con pallino o «oggi» in 600, non col colore. | P | G9 |
| C46 | Medio | grafica | Pannello · fascia dei 4 numeri | Quattro micrografici diversi in una riga: «dashboard da template». | Numero grande + variazione in testo; al massimo la stessa sparkline a barre (7 giorni) per tutti. | P | G10 |
| C47 | Medio | grafica | Pannello «Dall'ultima volta»; Profilo; Obblighi; Registro | Righe di link sottolineati (5–8 per pagina, «CV_2024.pdf» ripetuto a ogni campo). | «Dall'ultima volta» come chip; fonti dei campi come icona documento con nome al passaggio; sottolineato solo nei link dentro le frasi. | P | G11 |
| C48 | Medio | grafica | Invio candidatura; Nuova ricerca; Dal vivo | Riquadri dentro riquadri dentro finestre (tre cornici e due segnali per la stessa cosa); in Nuova ricerca bordo sabbia dentro finestra sabbia e rientro di 42 px senza motivo. | Nelle finestre niente `.box`: sezioni separate da filo e 24 px; domanda aperta come riga con fondo `--wa-s` e una sola etichetta. | P | G12 |
| C49 | Medio | grafica | «Guarda dal vivo» | Stati che si sovrappongono nella dissolvenza («in leggo»); 7 righe vuote senza scheletro; 140 px vuoti; «Sopra soglia 0» in arancio. | Uscita prima dell'entrata (o una cella `aria-live`); righe scheletro o testo «Arrivano qui mentre le fonti rispondono»; finestra alta quanto il contenuto. | P | G13 |
| C50 | Medio | grafica | Risultati | Barre a segmenti con numero di segmenti diverso per riga; «Altre 0 su 1» barra piena; «nessuna ancora» a capo; buchi di 100 px nella griglia. | Barre continue proporzionali con «n su m» in `tabular-nums`; riquadri con `align-items:stretch`; barre in `--tx2`. | P | G14 |
| C51 | Medio | grafica / usabilità | `#offerta-coop` › Confronto | Tabella uniforme: nessun valore migliore evidenziato, numeri a sinistra, «non indicato» col peso dei dati; colonne fisse (Coop, Gardini, Rossi), non si sceglie cosa confrontare; Rossi resta «non ancora candidato» dopo l'invio; le 4 risposte sembrano linguette. | Numeri a destra in `tabular-nums`; il migliore per riga in 600 con un segno; «non indicato» attenuato; «Confronta con…» per aggiungere o togliere colonne; stato letto dalla candidatura; risposte come 4 pulsanti secondari. | P | G15, U22 |
| C52 | Medio | grafica | Da sistemare | Categorie come capsule grigie che sembrano campi disabilitati e non dicono la gravità; pagina larga 960 px contro intestazione 1078. | Categoria come testo con icona; pallino di gravità (rosso blocca un invio, giallo rallenta); larghezza uguale alle altre pagine. | P | G16 |
| C53 | Medio | grafica | Larghezze di pagina | 1078, 960 e 1134 px: i bordi destri non stanno mai allo stesso posto. | Due sole larghezze: «piena» (1078) e «lettura» (760), per tipo di pagina. | P | G17 |
| C54 | Medio | grafica | La settimana; Colloquio; Offerta | La barra laterale resta su «Pannello» o «Candidature»: nessun segno di dove sei oltre alle briciole. | Voce madre in stato «aperta» e briciole sempre presenti; oppure «La settimana» come linguetta del Pannello. | P | G18 |
| C55 | Medio | grafica | Preferenze | Barra di salvataggio fissa che copre il campo «Aggiungi»; in Impostazioni invece «si salvano da sole»: due modelli di salvataggio. | Salvataggio automatico ovunque con «Ultima modifica · Annulla»; se la barra resta, `padding-bottom` pari alla sua altezza. | P | G19 |
| C56 | Medio | grafica | Impostazioni › Fonti | 4 controlli incorniciati per riga × 16 righe (campo bordato senza freccia, campo numerico, interruttore arancio, badge). | Valori come testo con `▾` al passaggio (modifica in linea, stile Attio); bordo dei campi solo al focus. | P | G20 |
| C57 | Medio | grafica | Stati sovrapposti (senza connessione + cassaforte + stato dimostrativo) | Tre strisce impilate prendono 114 px su 696; testo giallo su giallo scuro. | Una sola striscia riassuntiva con le azioni; testo `--tx`, icona gialla. | P | G21 |
| C58 | Medio | grafica / usabilità | Pannello vuoto e fine del primo avvio · «Per cominciare» | Le caselle «fatto» non sembrano cose da fare. **I due critici hanno visto segni diversi:** G pallini grigi pieni (sembrano radio disabilitati), U interruttori arancioni usati come spunte. | Cerchio vuoto con bordo 1,5 px e spunta bianca quando fatto; contatore «0 di 5» come barra sottile. | P | G22, U29 |
| C59 | Medio | grafica | Primo avvio | Schermata generica: scheda centrata, icona da 12 px, nome in testo semplice, pulsante col focus arancio già acceso. | Marchio vero, anteprima di cosa si ottiene (un annuncio valutato finto), zona di rilascio grande con icona 32 px; focus visibile solo da tastiera. | P | G23 |
| C60 | Medio | grafica | Tutta l'app · identità | Nessun marchio: in alto solo «MG» e il nome; l'unica idea propria è il quadrante della giornata nel Pannello. | Logotipo nella barra laterale e favicon, avatar in basso come in Linear; portare il quadrante altrove (punteggio a quadrante, tacca della soglia) invece di micrografici da template. | P | G24, G-manca |
| C61 | Medio | usabilità | `#sistemare` › «Spegni la fonte» | Qui è un collegamento che porta in Fonti, in Fonti è un pulsante che agisce; «Riprova adesso» agisce subito. | In Da sistemare tutte le azioni agiscono sul posto con toast e Annulla; se un'azione porta altrove lo dice («Apri la fonte ›»). | P | U15 |
| C62 | Medio | usabilità | Indietro del browser con una finestra aperta | Da Annunci con «Nuova ricerca» aperta, Indietro porta alla pagina precedente: finestra e filtri persi. | Aprire una finestra aggiunge un passo alla cronologia; Indietro la chiude, con «Scarti i filtri?» se ci sono modifiche. | P | U16 |
| C63 | Medio | accessibilità / usabilità | `#annunci-*` dettaglio, «Apri l'originale su Indeed» | Pulsante compresso a 18×32 che sporge dal riquadro (x=1330 contro 1317): icona tagliata, bersaglio sotto i 24 px, attaccato a «Rivaluta». WCAG 2.5.8. | `flex:none;width:32px` e `flex-wrap:wrap` sulla riga, oppure azioni secondarie in un menu «⋯». | P | A9, U17 |
| C64 | Medio | usabilità | Nuova ricerca › «Cosa» | I chip «Dal profilo» non sono selezionati ma il riepilogo dice che si usano; aggiungendo «Carrellista» le mansioni del profilo spariscono in silenzio (stima da ≈140 a ≈77). | Mansioni del profilo già scelte come chip togliibili; aggiungere somma; una riga spiega i grandi cambi di stima. | P | U18 |
| C65 | Medio | usabilità | Nuova ricerca › «Entro quanto», «Quando ripeterla», «Avvisami» | Nessun chip km selezionato ma riepilogo «30 km»; «Dove, in dettaglio» ripete altri campi; «Solo a mano» con «Avvisami» acceso. | Valore predefinito visibile come scelto; «Dove, in dettaglio» solo zone, remoto, trasferte; «Avvisami» spento e disattivato con «Solo a mano». | P | U19 |
| C66 | Medio | usabilità | Toast dopo «Salva ricerca» | «La ripeti dal Pannello, in Ricerche» mentre «Le mie ricerche» è a un clic in Annunci. | «Salvata: la trovi in Le mie ricerche, qui sopra», con il menu evidenziato un momento. | P | U20 |
| C67 | Medio | usabilità | `#colloquio-gardini`, risposte | Modificando una risposta nessun segnale di salvataggio; la barra di stato resta su «Salvato alle 10:41». | Sotto la casella «Salvata nella Banca risposte · 10:52»; aggiornare la barra di stato. | P | U21 |
| C68 | Medio | usabilità | `#offerta-coop` › Rispondi › «Chiedo di più» | «Apri l'email pronta» sta a y=907, fuori schermo, e nulla scorre fino lì. | Scorrimento automatico all'azione, o azione accanto alle linguette. | P | U23 |
| C69 | Medio | usabilità | Apprendimento sito: intestazione e lessico | A ricetta pronta restano «Pausa» e «Avanti un passo»; gergo («Ricetta», «robots.txt consente…», «Correggi a mano» citato ma invisibile). | A fine apprendimento solo «Salva fonte» e «Chiudi»; «Avanti un passo» in «Avanzate»; «istruzioni di lettura»; «Il sito permette la lettura automatica». | P | U24 |
| C70 | Medio | usabilità | `#sistemare`, `#impostazioni-ai`: testi | «Fetch non parte: sul PC manca uv», «risponde 401», «sk-ant-…4f2c»: la correzione n. 46 della critica utente ha spostato il gergo, non l'ha tolto. | «Manca un componente per leggere le pagine web. [Installa]»; «La chiave non è più valida», codice in «Dettagli». | P | U25 |
| C71 | Medio | usabilità | `#impostazioni-ai` › «Elimina la chiave di Anthropic» | La conferma parla di «consigliato successivo» ma restano solo OpenRouter (rifiutata) e Ollama: non dice che tutto andrà sul PC, più lento. | «Tutto passa a Ollama sul tuo PC: gratis ma più lento (circa 3× per annuncio)». | P | U26 |
| C72 | Medio | usabilità | Nomi incoerenti | «soglia 65» in Annunci e «Soglia di affinità» nel riquadro Budget; «Salvati» = segnati in Annunci, «Annuncio salvato» = copia archiviata in Colloquio, Offerta, Pannello. | «soglia» ovunque, spostata in Impostazioni › Valutazione; «Salvati» per i segnati; «Copia dell'annuncio» per l'archivio. | P | U27 |
| C73 | Medio | usabilità | Pulsante «Salvato S» e tasto S | L'etichetta mostra lo stato ma il clic agisce (toglie dai salvati); toast senza Annulla. | Interruttore con icona piena/vuota e «Salva» / «Salvato ✓»; toast con Annulla. | P | U28, U-manca (Annulla) |
| C74 | Medio | usabilità | `#risultati`, stato vuoto | «Ancora niente qui…» e «Torna ai dati» del prototipo: stesso difetto della correzione n. 5, rimasto qui. | «Apri gli annunci» oppure «Risultati dopo 5 candidature: ne hai 0». | P | U30 |
| C75 | Medio | usabilità | `#impostazioni-fonti`, sito imparato | Il sito salvato compare solo in «Siti da imparare», non nella tabella Fonti («15 attive su 16»); la testata fissa copre la riga di errore di Lever. | Fonti imparate nella tabella con l'etichetta «imparata»; «Siti da imparare» solo proposte; testata fissa che si ferma a fine tabella. | P | U31 |
| C76 | Medio | accessibilità | Tutte le rotte, scorciatoie da un tasto | `c`, `s`, `d`, `j/k`, `g`+lettera, `?`, `/` senza modificatore e senza modo di spegnerle; con dettatura o un tasto per sbaglio parte `doApply()`. WCAG 2.1.4. | In Generale interruttore «Scorciatoie da un solo tasto» (acceso, spegnibile) ed elenco modificabile nella finestra «?»; `c` con toast «Bozza creata · Annulla» (vedi C27). | P | A5 |
| C77 | Medio | accessibilità | Tutte le rotte | Nessun «Vai al contenuto»: sempre 22 Tab prima del contenuto. WCAG 2.4.1. | Primo elemento `<a class="skip" href="#page">Vai al contenuto</a>` visibile al focus, `main` con `tabindex=-1`. | P | A6 |
| C78 | Medio | accessibilità | `#toasts` | Toast di 3,2 s fissi senza pausa, testi fino a 86 caratteri, non restano da nessuna parte; `role=status` dentro `aria-live`: doppia lettura. WCAG 2.2.1. | Durata 4 s + 60 ms per carattere (5–10 s), pausa al passaggio e al focus, pulsante di chiusura; conferme anche nella campanella o nel registro; un solo livello live. | P | A7 |
| C79 | Medio | accessibilità | Barra di stato, spinner, pulsanti «Apro…» | L'avanzamento della ricerca non è annunciato, gli spinner sono `aria-hidden` senza testo, i pulsanti cambiano testo in silenzio. WCAG 4.1.3. | Barra di stato `role=status` che annuncia solo i passaggi; `aria-busy` sulle aree in caricamento; pulsanti in attesa con `aria-disabled` e testo in regione live. | P | A8 |
| C80 | Medio | accessibilità | Campi di `#preferenze`, `#impostazioni-*`, cassaforte `#gl-f` | 0 `aria-invalid` e 0 `aria-describedby`: errori e note non sono collegati al campo. WCAG 3.3.1 e 1.3.1. | Errore con `id`, campo con `aria-invalid="true"` e `aria-describedby`. | P | A10 |
| C81 | Medio | accessibilità | Interruttori `button.ai-sw` | 28×16 px, il controllo più usato delle Impostazioni; il testo della riga non è un'etichetta cliccabile. | Tutta la riga come `<label>` che attiva l'interruttore, oppure interruttore alto 20 px con area attiva 32×32. | P | A11 |
| C82 | Medio | utente | `#collegamenti` «Posta per le candidature» | «Usa una password per le app di Gmail o Outlook»: richiede la verifica in due passaggi, non detto; non si dice che si può inviare anche senza. | Procedura guidata (passo 1 verifica in due passaggi con link, passo 2 password per le app); ben visibile «Senza posta collegata: preparo il testo, lo copi e lo invii tu». | P | R7 |
| C83 | Medio | utente | `#preferenze` «Stipendio minimo»; Nuova ricerca «Netto minimo» | Una sola unità (netto mensile in euro); conversione solo nelle Preferenze e solo verso la RAL. | Unità scelta una volta (netto mensile / RAL / lordo annuo, valuta) mostrata uguale ovunque; le altre come stima. | P (+ B) | R9 |
| C84 | Medio | utente | `#preferenze` «Contratto» | «Tirocinio» solo nella ricerca; nessun livello junior / graduate program; «Partita IVA» toglie punti anche al contractor estero ben pagato. | «Livello: junior · intermedio · senior»; «Tirocinio» e «Graduate program» tra i contratti; «libero professionista: solo se ≥ X €». | P (+ B) | R10 |
| C85 | Medio | utente | `#colloquio` | Solo domande da colloquio HR in italiano: niente inglese, tecnico, neolaureati. | Tipo di colloquio nella scheda (HR, tecnico, in inglese, gruppo/assessment) con domande e simulazione nella lingua scelta. | P (+ B) | R11 |
| C86 | Medio | utente | `#aziende` | Nessun collegamento alla reputazione dell'azienda (recensioni Indeed, Glassdoor). | Riga «Recensioni» con link di ricerca già pronti (nessuna lettura automatica) e campo «cosa ho sentito». | P | R12 |
| C87 | Medio | fattibilità | `BACKEND-NUOVO.md`, «Correzioni della critica utente» | Segna come nuove funzioni che esistono già (elenco in «Correzioni da fare fuori dal prototipo»). | Per ogni voce «c'è già: …» come nella sezione «Variante F». | BN | F15 |
| C88 | Medio | fattibilità | `#pannello`, `#annunci`, `#settimana`, `#candidature`, `#risultati`, `#impostazioni-sicurezza` | Conteggi in contrasto: «Raccolti 47» contro «Tutti 43»; «Sopra la soglia 17» fisso contro 3 e 7; «2.318 voci» contro 43 annunci; «Altre 3 in attesa» contro 9; «Colloqui 2» contro un colloquio e un'offerta. | Un solo insieme di dati finti: Tutti ≥ Raccolti, «Sopra la soglia» calcolato da `SOGLIA`, «Altre 9 in attesa», colloqui coerenti, 2.318 coerente con lo storico. | P | F16, F17 |
| C89 | Medio | fattibilità | `#impostazioni-ai`, avviso OpenRouter | «Coach colloquio intanto usa Anthropic»: nessun ruolo si chiama così (è «Preparatore ai colloqui») e nessun ruolo in tabella usa OpenRouter. | Nome giusto; nella tabella quel ruolo mostra OpenRouter scelto con «ora su Anthropic (riserva)». | P | F18 |
| C90 | Medio | fattibilità | Stati dimostrativi (`DEMO`) | Mancano gli stati dello spec §12: nessun provider AI disponibile, budget esaurito, Ollama assente o PC lento (i ruoli predefiniti chiedono circa 10 GB di RAM e non si dice mai), posta con password revocata, backup fallito o disco pieno, fonte bloccata da robots.txt o CAPTCHA. | Quattro voci nuove: «AI non disponibile», «Budget finito», «Modello sul PC assente», «Posta scollegata», ognuna con striscia, voce in Da sistemare ed effetto sulle pagine. | P | F19 |
| C91 | Medio | fattibilità | `#impostazioni-sicurezza` › Registro degli invii al cloud e delle conferme | «Dati sostituiti 27» e «Redattore CV · Rossi Logistica»: `AiCall` non salva né il numero di sostituzioni né l'oggetto; la riga della patente non dice se è partita l'immagine o solo il testo (distinzione imposta dallo spec §8). | In BN colonne `pii_count` e `subject` in `AiCall` e «testo / testo e immagine» nel registro delle conferme; nel prototipo colonna «Cosa è partito». | BN + P | F20 |
| C92 | Medio | fattibilità | Spec §7.1 e §8.4, `applications/forms/run.py:2,75`, `jobs/dedup.py`, `email_alert.py` | InfoJobs Italia ha chiuso il 31/12/2025; il prototipo non lo cita più, ma spec e backend sì, anche nei messaggi all'utente. | Toglierlo da spec, testi del backend e catalogo dei portali (BN #49 lo dice per spec e documenti, non per il codice). | S + B | F21 |

### Basso

| # | Gravità | Area | Rotta / elemento | Problema | Soluzione | Dove | Critici |
|---|---|---|---|---|---|---|---|
| C93 | Basso | grafica | Candidature, Contatti | Colonne mal ripartite: stati che toccano il bordo o vanno a capo, nomi troncati mentre «Azienda» ha spazio. | Larghezze per contenuto; stato come pallino + testo; nome e ruolo su due righe senza troncare. | P | G25 |
| C94 | Basso | grafica | Contatti · riga selezionata | Il sottotitolo della riga selezionata diventa arancio. | Sottotitolo `--tx3`; selezione solo con fondo e barra a sinistra. | P | G26 |
| C95 | Basso | grafica | Colloquio | Risposte in `textarea` con maniglia e bordo: sembra un modulo, non uno strumento di ripasso; 5 riquadri impilati a destra. | Risposta come testo con «Modifica» al passaggio; colonna destra in un solo riquadro con sezioni. | P | G27 |
| C96 | Basso | grafica | Sicurezza · interruttore «Più utenti» bloccato | Arancio spento (marrone): sembra un difetto di colore. | Interruttore normale con lucchetto 12 px e `opacity:.5`. | P | G28 |
| C97 | Basso | grafica | Candidature · toast | Il toast copre l'angolo del dettaglio e sta sopra la barra di stato. | In basso al centro sopra la barra, o in alto a destra sotto l'intestazione. | P | G29 |
| C98 | Basso | grafica | Dettagli della ricerca | Fasi distribuite su tutta l'altezza (60 px tra una e l'altra); «Fatto» ripetuto in 5 capsule. | Fasi in alto a 16 px; «Fatto» come spunta verde; capsula solo per «In corso» ed «Errore». | P | G30 |
| C99 | Basso | grafica | Intestazione · «Modifica» | Il pulsante «Modifica» dell'artefatto è ancora nell'intestazione: la correzione #32 della critica utente non è applicata. | Fuori dall'app (pulsante flottante del prototipo) o nel menu «Stati dimostrativi». | P | G31 |
| C100 | Basso | usabilità | Mappa | L'indicatore «74» copre la scritta «Stazione di Bologna Centrale». | Etichette che non si sovrappongono. | P | U33 |
| C101 | Basso | usabilità | Apprendimento, anteprima | I pulsanti di pagina 1-2-3 stanno sopra il banner dei cookie. | Banner come striscia separata in fondo all'anteprima. | P | U34 |
| C102 | Basso | usabilità | Tasto C su un annuncio già candidato | Non succede nulla, senza segnale. | Toast «Hai già una candidatura: Vai alla candidatura». | P | U35 |
| C103 | Basso | usabilità | `#sistemare` › «Conferma» del dato | Toast senza Annulla; la voce sparisce subito. | Toast con Annulla, come per i documenti. | P | U36, U-manca (Annulla) |
| C104 | Basso | usabilità | Simulazione del colloquio | «Domanda 1 di 5» ma la pagina elenca 8 domande; non si dice quali né perché. | «5 delle 8 domande, le più probabili», oppure tutte e 8. | P | U37 |
| C105 | Basso | usabilità | Eliminazione di un documento normale | Conferma in riga e poi toast con Annulla: doppia protezione inutile per un diploma. | Solo toast con Annulla; conferma in riga solo per CV e documenti d'identità. | P | U38 |
| C106 | Basso | accessibilità | Chip Tragitto, Contratto, Ordina in `#annunci` | Con il menu aperto `aria-expanded` resta `"false"`. | `aria-expanded` vero all'apertura, falso alla chiusura. | P | A12 |
| C107 | Basso | accessibilità | Tutte le finestre (`#overlay`), Ctrl K | Sfondo non `inert`; la barra comandi ha `role=dialog` senza `aria-modal`. | `inert` su `#root .app` con un dialogo aperto; `aria-modal="true"` sulla barra comandi. | P | A13 |
| C108 | Basso | accessibilità | Finestra «Scorciatoie da tastiera» (`?`) | Alla chiusura il focus va sul `BODY`. | Salvare `document.activeElement` anche in `gKeys()`, come in `openPop()`. | P | A14 |
| C109 | Basso | accessibilità | `#colloquio` `textarea#cq-*`, `#aziende` `#co-note` | Segnaposto a 3,78:1 (serve 4,5). WCAG 1.4.3. | Segnaposto da `--txd` a `--tx3`. | P | A15 |
| C110 | Basso | accessibilità | `#cv`, `#cv-rossi` anteprima A4 | Anteprima larga 380 px con testo da 9,5 a 12,5 px; clausola privacy a 9,5 px e 3,25:1; niente comando per ingrandire; due `h1`. | «Ingrandisci» a 100% in una finestra; clausola a 10 px e `#6B7280` (4,8:1); nome nel foglio come `div`. | P | A16 |
| C111 | Basso | accessibilità | 21 tabelle su 16 rotte; Sicurezza | Nessuna `caption` o `aria-label`; «Accessi» e «Documenti inviati» senza `th`. | `aria-labelledby` verso l'`h2` del riquadro; `th scope="col"` in Sicurezza. | P | A17 |
| C112 | Basso | accessibilità | `#annunci`, `#candidature` schede `role=tab` | Ogni scheda è una fermata di Tab e le frecce non le muovono. | Tabindex mobile con frecce e `aria-controls`, oppure pulsanti `aria-pressed` senza `role=tab`. | P | A18 |
| C113 | Basso | accessibilità | `#pannello` › Ricerche (barre), linea del giorno `.f-tr` | Barre a 1,46:1 e traccia a 1,21:1: quasi invisibili (il numero accanto salva il 1.4.11). | Barre a `--tx3` (≥ 3:1) oppure solo i numeri. | P | A19 |
| C114 | Basso | utente | Impostazioni, filtro truffe | «Contatto solo su WhatsApp o Telegram» rischia falsi allarmi: in Emilia molte agenzie e piccole ditte scrivono su WhatsApp. | Il solo WhatsApp non basta: serve un secondo segnale (numero estero, denaro, sede non verificabile); scriverlo così. | P (+ B) | R13 |
| C115 | Basso | utente | Barra di stato «Spesa AI» | Il costo compare ovunque ma nessuna frase dice chi paga e come. | Al passaggio: «La paghi tu al fornitore con la tua chiave; SearchJob non ha la tua carta. Limite 5 € al mese, poi mi fermo». | P | R14 |
| C116 | Basso | fattibilità | Soglia: spec §7.3 «default 70», `settings/models.py:11`; registro del prototipo «60 → 65» | Il valore precedente nel registro (60) non è il predefinito (70). | Registro «70 → 65», oppure annotare nello spec che il predefinito diventa 65. | P o S | F22 |
| C117 | Basso | fattibilità | `#impostazioni-fonti` › Lavoro da remoto | 5 fonti remote accese per un magazziniere, con «nessun annuncio adatto negli ultimi 7 giorni»: richieste inutili. **Contraddizione:** R conta le fonti remote già accese tra ciò che Luca capisce e apprezza, e chiede di spiegare il «nessun annuncio» (C32). | Spente di default se le mansioni del profilo non sono lavorabili da remoto (lista ESCO), con «Accendile se cerchi lavoro da remoto». Vedi «Decisioni». | P + B | F23 |
| C118 | Basso | fattibilità | `#impostazioni-fonti` › Adzuna «212 richieste su 250 al mese» | Limite reale del piano gratuito non verificato; il codice non ha un contatore mensile per Adzuna. | Verificare il limite e collegare il numero a `KeyUsage`, o toglierlo. | BN | F24 |

### Manca (funzioni assenti)

| # | Gravità | Area | Rotta / elemento | Problema | Soluzione e quanto vale la pena | Dove | Critici |
|---|---|---|---|---|---|---|---|
| C119 | Manca | utente / fattibilità | Agenzie per il lavoro | Nessuna gestione delle agenzie (iscrizione in filiale, referente, ultima chiamata, missioni). Per un magazziniere in Emilia è il canale numero uno; il backend ha già l'elenco (`jobs/data/agencies.yaml`, 7 agenzie). | Tipo «Agenzia» in Aziende/Contatti con iscrizione, referente, «richiama ogni 2 settimane»; riga in Fonti (C42). Vale molto per Franco, poco per Luca; nessun concorrente lo fa per l'Italia. | P (+ B) | R15, F12 |
| C120 | Manca | utente | Compilazione dei moduli ATS | Il prototipo compila solo InRecruiting; non Greenhouse, Lever, Ashby, Workday, SmartRecruiters, Zucchetti/Altamira. (F15: nel backend l'assistente ATS con Playwright esiste già.) | Compilazione Playwright sui 4–5 ATS più comuni, «Invia» sempre all'utente. Media: 4–5 ATS bastano, ma ognuno va mantenuto. | P + B | R16 |
| C121 | Manca | utente | Limiti d'età negli annunci | «max 29 anni» o solo apprendistato non segnalati: candidature a vuoto. (Da verificare: apprendistato senza limite d'età per chi ha la NASpI, art. 47 c. 4 d.lgs. 81/2015.) | Riga nel «Perché» dell'annuncio. Valore per Franco; costo basso. | P + B | R17 |
| C122 | Manca | utente | Rete di contatti e presentazioni | Nessun «chi conosco in questa azienda» né referral. | «Chi conosco qui» in Aziende da Contatti e da un CSV delle connessioni LinkedIn esportato a mano. Media, conta per Giulia e Luca. | P + B | R18 |
| C123 | Manca | utente | Notifiche sul telefono | Solo PC ed email: chiamate dell'agenzia e scadenze viste tardi. Sospeso dalla decisione del 03/12/2026 (solo PC). | Quando si riprende il mobile: bot Telegram personale per scadenze e annunci sopra la soglia. Da rimandare. | B | R19 |
| C124 | Manca | utente | Stipendi di mercato e offerte estere | Offerta senza fascia di mercato; niente valute né netto di un contratto estero. | Fascia dagli annunci già raccolti, senza dati inventati; conversione con la data del cambio; netto estero stimato e marcato. Alta se solo dati già raccolti. | P + B | R20 |
| C125 | Manca | usabilità | Modifica del Profilo | «Modifica» dei dati personali e delle esperienze è un segnaposto: il flusso più usato dopo il primo avvio non è disegnato. | Disegnarlo. Indispensabile. | P | U-manca |
| C126 | Manca | usabilità | «Ferma la ricerca» | Segnaposto: una ricerca lunga non si ferma né si rimanda. | Disegnare ferma e rimanda. Utile, costo basso. | P | U-manca |
| C127 | Manca | usabilità | Storico delle azioni dell'utente | Il registro c'è solo in Impostazioni. | Storico delle proprie azioni a portata di mano (legato agli Annulla di C23, C27, C73, C103). | P | U-manca |
| C128 | Manca | grafica | Sistema di design | Ogni pagina inventa i suoi valori (4 distanze testata→contenuto, 3 larghezze, 15 dimensioni). | Token di spaziatura (4/8/12/16/24/32), scala tipografica e regole delle tinte in `docs/design/guida-stile.md`, controllati da uno script come i lint dei colori. Alta: evita il ritorno di C9–C14. | P + guida stile | G-manca |
| C129 | Manca | grafica | Movimento curato | Solo spinner e dissolvenze: niente transizioni di pagina, comparsa a scaglioni (40 ms), conteggi che salgono, scheletri. | Aggiungerli con `prefers-reduced-motion` rispettato. Media: dà il carattere «Linear/Raycast». | P | G-manca |
| C130 | Manca | grafica / utente | Variante chiara per il giorno | Nessun tema chiaro né variante più calda; il fondo antracite non stanca, stancano contorni e testo piccolo. | Tema chiaro in Generale, dopo C9 e C14. Media. | P | G-manca, R8 |

## Contraddizioni tra critici
- **C58 «Per cominciare»:** G ha visto pallini grigi pieni, U interruttori arancioni usati come spunte. Va controllato quale stato mostra cosa; la soluzione è la stessa.
- **C117 fonti remote:** F vuole spegnerle per un profilo non remotizzabile; R le cita come un punto che Luca capisce e chiede solo di spiegare perché non trovano nulla (C32). Le due cose stanno insieme se lo spegnimento dipende dal profilo.
- **Focus arancio (C11):** G vuole il focus ad anello bianco per liberare l'arancio; A misura il focus arancio a 7,9:1 e lo considera superato. Nessun problema di accessibilità nel cambiarlo, purché il bianco resti ≥ 3:1.
- **Caratteri:** G ha giudicato con Google Fonts caricati, A con i caratteri bloccati (ripiego): larghezze e a capo misurati da A possono differire di qualche pixel.
- **C120 ATS:** R dice che si compila solo InRecruiting (nel prototipo); F15 dice che nel backend l'assistente ATS con Playwright esiste già. Non è un conflitto di fatti: il prototipo mostra meno del backend.

## Decisioni che spettano all'utente

### Scelte dell'utente (05/12/2026)
1. Cassaforte: **chiavi separate**, sbloccate all'avvio con DPAPI; password e documenti restano in cassaforte.
2. Caratteri: **dentro l'app** (Inter e Geist Mono in woff2).
3. Inserimento manuale: **completo subito** (link, testo, foto con estrazione AI, candidatura fatta fuori, bookmarklet).
4. Funzioni perse: **caso per caso**; tornano almeno confronto annunci, candidature spontanee e agenzie.
5. Invio delle candidature: **l'agente AI invia da solo**, del tutto automatico entro regole dell'utente (punteggio
   minimo, tetto al giorno, aziende escluse), avviso dopo ogni invio e Annulla dove il sito lo permette. Restano
   valide le regole non negoziabili: CAPTCHA mai risolti in automatico (la candidatura si ferma e chiede), l'AI non
   dichiara fatti non confermati, nessun documento d'identità allegato senza conferma. Va cambiato lo spec.
   **Sostituita il 06/12/2026 (decisione del capo, spec R0 §5.0 A):** «Candidatura veloce» chiede sempre «Confermi
   l'invio?» (PR #133); l'invio da solo è un interruttore «Da solo» spento di serie (3 al giorno, voto minimo, 10
   minuti per annullare le email); le spontanee in modalità C restano automatiche.
6. Esperimenti A/B: **opzione avanzata**, spenti di default.
7. Indeed: **eccezione dichiarata** nello spec, con etichetta e Spegni.
8. Tragitti: **auto, bici, piedi**, «mezzi pubblici: non ancora», posizione arrotondata al comune.
   **Sostituita il 06/12/2026 (spec R0 §5.0 F):** si tiene Transitous (PR #124), con la sola posizione arrotondata al
   centro del comune, e l'app lo dice.
9. Tetto AI: **per provider** (già nel backend), mostrato nelle Chiavi.
10. Tinte delle zone: **si tengono con una regola** fissa per significato, controllata da un test.
11. Altri profili: **tutto ora** (sede/ibrido/remoto, fuso, paesi, valuta, lordo annuo, B2B, livello, colloquio tecnico).
12. Fonti remote: **sempre accese**, con la spiegazione di «nessun annuncio adatto».
13. Salvataggio: **automatico ovunque** con «Ultima modifica · Annulla».
14. Invio automatico: **predefiniti confermati**, al massimo 3 candidature al giorno e punteggio minimo 75 (già così).
    Correzione del 06/12/2026: nel backend `daily_apply_cap` e `min_apply_score` valevano `None`, non 3 e 75; con la
    decisione A dello spec R0 i limiti valgono per l'interruttore «Da solo», spento di serie.
15. Movimento (C129): **dissolvenza breve tra le pagine**, 160 ms, curva (.2,0,0,1), spenta con prefers-reduced-motion.
16. Tema (C130): **solo scuro**, niente tema chiaro.
17. Titolo e lettera (C22): **modificabili prima di «Compilo»**; con l'invio automatico l'agente usa come modello la
    versione approvata dall'utente. Dopo «Compilo» restano in sola lettura (con «Modifica e ricompila»).

Proposte iniziali dei critici:
1. **Cassaforte chiusa e chiavi (C6).** (a) Chiavi delle fonti e dell'AI in un livello sbloccato all'avvio con DPAPI di Windows, separato dalla cassaforte di password e documenti: le ricerche continuano davvero. (b) Nessun cambio nel backend; il prototipo dice la verità e il blocco automatico predefinito diventa «Mai». **Consigliata (a)** (anche dal critico F): è l'unica che mantiene la promessa «le ricerche continuano».
2. **Caratteri (C15).** (a) Inter e Geist Mono in `woff2` dentro l'app (OFL, si copiano). (b) Google Fonts come oggi. (c) Caratteri di sistema. **Consigliata (a):** niente IP a Google a ogni apertura, stessa grafica anche offline.
3. **Inserimento manuale di annunci e candidature (C4).** (a) Completo: link, testo, foto con estrazione AI, «candidatura fatta fuori» con canale, bookmarklet. (b) Solo link e testo incollato più «candidatura fatta fuori», foto e bookmarklet dopo. (c) No. **Consigliata (b) come primo passo verso (a):** chiude il buco del Registro per il CPI; R stima 1–2 giorni per bookmarklet più «incolla link o testo».
4. **Funzioni del backend perse dal prototipo (C42, C119).** Confronto annunci, storie STAR+R, ruoli vicini ESCO e revisione LinkedIn, candidature spontanee, corsi, agenzie. (a) Rimetterle nel prototipo. (b) Registrare nello spec la rimozione e togliere il codice. (c) Caso per caso. **Consigliata (c):** almeno confronto, spontanee e agenzie tornano (esistono già e servono al profilo principale); per le altre una riga di decisione nello spec.
5. **Modalità di invio automatica (C43).** (a) Toglierla da spec e backend («nessuna parte senza il tuo ok»). (b) Mostrarla nel prototipo con i limiti. **Consigliata (a):** è coerente con il prototipo attuale, ma la scelta è dell'utente.
6. **Esperimenti A/B (C44).** (a) Spenti di default e sezione dello spec tolta. (b) Opzione avanzata. **Consigliata (a)**, coerente con la correzione #47 già accettata.
7. **Indeed letto nonostante i termini (C39).** (a) Eccezione dichiarata e registrata nello spec, con etichetta e [Spegni]. (b) Spegnere Indeed. **Consigliata (a)** se l'utente vuole tenere la fonte principale (21 annunci su 47): la regola mostrata deve dire la verità.
8. **Tragitti e privacy dell'indirizzo (C38).** Mezzi pubblici: GTFS con router locale oppure solo auto/bici/piedi. Indirizzo: OSRM locale o coordinate arrotondate al comune. **Consigliata:** solo auto/bici/piedi con «mezzi: non ancora» e coordinate arrotondate finché non c'è un router locale; il testo «resta sul PC» solo quando è vero.
9. **Tetto della spesa AI (C41).** (a) Tetto globale nuovo nel backend. (b) Tetto per provider (già nel backend) mostrato nelle Chiavi. In entrambi i casi resta il tetto delle chiamate automatiche. **Consigliata (b):** usa ciò che c'è già.
10. **Tinte delle zone (C10).** (a) Togliere le tinte, un solo neutro. (b) Tinte per regola nel codice con un test. **Consigliata (a)** (anche dal critico G).
11. **Profili diversi dal magazziniere (C31, C32, C83, C84, C85).** (a) Solo «Dove vuoi lavorare: in sede · ibrido · remoto» ora, il resto dopo. (b) Tutto il gruppo remoto estero, unità di stipendio, livello e colloquio tecnico ora. **Consigliata (a):** costo basso e cambia il punteggio per tutti; il resto conta per profili che oggi non sono l'utente.
12. **Fonti remote accese di default (C117).** (a) Spente se il profilo non è remotizzabile. (b) Accese con spiegazione del «nessun annuncio adatto». **Consigliata (a) con (b):** spente per i profili non remotizzabili, e quando sono accese dicono perché scartano.
13. **Salvataggio (C55).** (a) Automatico ovunque con «Ultima modifica · Annulla». (b) Barra di salvataggio ovunque. **Consigliata (a)**, già usata nelle Impostazioni.

## Correzioni da fare fuori dal prototipo
- **`BACKEND-NUOVO.md` segna come nuove funzioni che esistono già (C87):** assistente ATS con Playwright (`applications/forms/run.py`, `agent.py`, screenshot cifrati); scheda del colloquio e `.ics` (`applications/interview.py`, `ics.py`); bozze di trattativa (`offers/negotiate.py`) e tabella offerte (`offers/service.py`); riepilogo settimanale (`applications/summary.py`, `insights/weekly.py`); segnali di truffa (`jobs/scam.py`, `scam_flags`); anni di esperienza deterministici (`cv/fidelity.experience_years`); canale di candidatura dall'annuncio (`apply_channel` nel Valutatore); limite delle spontanee e blocco di 6 mesi (`companies/exclusions.py`); frequenza e limite per fonte (`api/routes/sources_limits.py`); indice di Ctrl K (`quicksearch/index.py`, FTS5); controllo IMAP (`mail_check.py`). Aggiungere «c'è già: …» a ogni voce.
- **`BACKEND-NUOVO.md`, voci mancanti:** dipendenza del primo avvio dall'AI (#1–#4, C8); cassaforte chiusa che ferma chiavi e pseudonimizzazione (#45, C6); tetto globale e cambio di modello al tetto (C41); esperimenti A/B da spegnere (C44); `pii_count` e `subject` in `AiCall`, «testo / testo e immagine» nel registro delle conferme (C91); mezzi pubblici e privacy dell'indirizzo, non solo GTFS «per la mappa» (C38); modalità di invio (C43); contatore Adzuna da `KeyUsage` (C118).
- **InfoJobs chiuso il 31/12/2025 (C92):** ancora nello spec (§7.1, §8.4) e nel backend (`applications/forms/run.py:2,75`, `jobs/dedup.py`, `email_alert.py`), anche nei messaggi all'utente. BN #49 copre spec e documenti, non i testi del codice.
- **Spec:** decisione su cassaforte e DPAPI (C6); lettura del CV senza AI nel primo avvio (C8); «Rendi più concreto» che chiede e non propone (C35); eccezione Indeed in §7.1 (C39); modalità di invio §8.4 (C43); esperimenti A/B in «Analisi dei risultati» §3 (C44); tragitti con mezzi pubblici e indirizzo (C38); soglia predefinita 70 o 65 (§7.3, C116); funzioni rimosse o tenute (C42).
- **Backend:** punteggio che non usa una distanza stimata come fatto sull'utente (C37); fonti remote spente per profili non remotizzabili (C117); testi senza InfoJobs (C92).
- **Guida di stile (`docs/design/guida-stile.md`):** token di spaziatura, scala tipografica, regole d'uso di tinte e arancio, con uno script di controllo (C128, C10, C11, C14).
- **Strumenti del prototipo:** viewport 1093×614 e 911×512 nel crawler (C3).

## Le prove
Cartella base: `C:\Users\volob\AppData\Local\Temp\claude\0f87262152d09371\21c45361-fda8-4674-9ca5-93b20ea5c2bc\scratchpad\critica-agenti\`
(cartella temporanea: può essere cancellata da una pulizia o da un riavvio).

| Critico | Rapporto | Screenshot e dati |
|---|---|---|
| Grafica | `grafica.md` | `grafica\shots\` (83 png); script `measure.py`, `m2.py`, `m3.py`, `m6.py` in `grafica\` |
| Usabilità | `usabilita.md` | `usabilita\` (64 png, nomi come `12-ric-contratto.png`; output dei compiti `t*`) |
| Accessibilità | `accessibilita.md` | `accessibilita\` (61 png con prefissi `zoom-`, `s-`; `measure.json`, `zoom.json`, `kbd.json`, `probe*.json`, `motion.json`) |
| Utente reale | `utente-reale.md` | `utente-reale\` (36 png e testi `.txt` con lo stesso nome; `shot.py`, `drive.py`, `zoom.py`) |
| Fattibilità | `fattibilita.md` | `fattibilita\` (3 png) e `fattibilita\txt\` (testo visibile di 68 rotte) |
| Regole comuni | `BRIEF-COMUNE.md` | — |

## Registro correzioni

### Blocco A: grafica e accessibilità (05/12/2026)
Regole fissate per i blocchi dopo (commento «REGOLE GRAFICHE» in cima alla variante F di `preciso.css`, sintesi in
`docs/design/guida-stile.md`):
- tinte solo per significato e solo sui `.box` di pagina, mai sulle finestre; `tinte.py` le controlla su tutte le rotte;
- arancio = lancetta, un solo uso (il segno di riferimento su una scala); selezione, focus, interruttori e barre dei
  dati sono neutri;
- caratteri dentro l'app (`fonts/`), Geist Mono solo per chiavi, codici e file (classe `.code`; `.mono` = cifre
  tabulari in Inter); scala 12/13/14/15–16/20/26/44; spazi 4/8/12/16/24/32; testata → contenuto 24 px;
- righe delle tabelle: link `a.rowa` nella prima cella; niente `role=status` nei toast (c'è una sola regione `#sr`
  con `say()`); un controllo nuovo con errore usa `.help.er` accanto al campo (lo collega `errLink`).

- C3: fatto diversamente — riduzione con le classi `#root.w-m`/`w-s` calcolate sulla larghezza effettiva e
  «Dimensione del testo» in Impostazioni; provata a 1366, 1093×614 e 683×384, ma `crawl.py` non gira ancora a quelle
  misure.
- C9: fatto
- C10: fatto
- C11: fatto
- C12: fatto
- C13: fatto
- C14: fatto diversamente — scala ridotta a 7 misure con `.sm` a 13 px invece di eliminarla.
- C15: fatto
- C16: fatto
- C29: fatto
- C30: fatto
- C45: fatto
- C46: fatto
- C47: fatto
- C48: fatto diversamente — riquadri appiattiti via CSS dentro le finestre (`.pop .box`, `.nb-g`), senza riscrivere
  il codice delle finestre.
- C49: fatto
- C50: fatto
- C51: fatto
- C52: fatto
- C53: fatto
- C54: fatto
- C55: fatto (con la scelta 13: salvataggio automatico e «Annulla» al posto della barra).
- C56: fatto
- C57: fatto
- C58: fatto
- C59: fatto
- C60: fatto
- C63: fatto
- C76: fatto diversamente — interruttore «Scorciatoie da un solo tasto» in Generale; niente elenco modificabile e
  niente toast per `c` (è C27, di un altro blocco).
- C77: fatto
- C78: fatto diversamente — durata secondo la lunghezza (5–10 s), pausa e chiusura; gli avvisi non vengono copiati
  nelle notifiche.
- C79: fatto diversamente — i passaggi della ricerca e «Apro…» si annunciano nella regione `#sr`; niente `aria-busy`.
- C80: fatto
- C81: fatto
- C93: fatto
- C94: fatto
- C95: fatto
- C96: fatto
- C97: fatto
- C98: fatto
- C99: fatto
- C106: fatto
- C107: fatto
- C108: fatto
- C109: fatto
- C110: fatto
- C111: fatto
- C112: fatto
- C113: fatto
- C128: fatto — regole in `preciso.css`, in `docs/design/guida-stile.md` e controllo `tinte.py`.
- C129: non fatto — transizioni di pagina e comparse sono un giro a parte da decidere con l'utente; restano le
  animazioni che c'erano.
- C130: non fatto — lo spec prevede solo il tema scuro: un tema chiaro è una scelta dell'utente (i colori sono già
  tutti token, si aggiungerebbe con un blocco di variabili).

### Blocco C: fattibilità (05/12/2026)
Funzioni da backend in `BACKEND-NUOVO.md` («Blocco C»), modifiche allo spec in `SPEC-DA-AGGIORNARE.md`.

- C5: fatto
- C6: fatto (con la scelta 1)
- C7: fatto
- C8: fatto (4 passi: CV letto senza AI, AI, dati, cosa cerchi; il passo della password è tolto per la scelta 1)
- C35: fatto (corretta anche la chiave delle proposte sui punti delle esperienze, che non comparivano mai)
- C36: fatto
- C37: fatto diversamente — il motivo parla della sede rispetto al centro di Bologna, mai di dove abita l'utente;
  la distanza resta nel punteggio perché con la scelta 8 è sempre una stima dichiarata dal centro del comune.
- C38: fatto (scelta 8)
- C39: fatto (scelta 7)
- C40: fatto
- C41: fatto (scelta 9)
- C42: fatto diversamente — tornano confronto di 2–3 annunci, candidatura spontanea in Aziende (azione
  dimostrativa) e agenzie in Fonti; storie, mansioni vicine e revisione LinkedIn restano da decidere
  (`SPEC-DA-AGGIORNARE.md`), i corsi passano dai Suggerimenti del blocco D.
- C43: fatto (scelta 5)
- C44: fatto (scelta 6)
- C87: fatto
- C88: fatto
- C89: fatto
- C90: fatto
- C91: fatto
- C92: fatto diversamente — nel prototipo InfoJobs non compare più; spec e testi del backend annotati in
  `BACKEND-NUOVO.md` e `SPEC-DA-AGGIORNARE.md`.
- C116: fatto
- C117: fatto diversamente — scelta 12: le fonti remote restano accese, con la spiegazione di «nessun annuncio
  adatto».
- C118: fatto diversamente — tolto il limite «250 al mese» non verificato; il contatore mensile esiste già
  (`core/keys.record_use`).
- S1: fatto — chiavi delle fonti e dell'AI sbloccate da Windows all'avvio, spiegato in Sicurezza, nella striscia
  e nella finestra della cassaforte chiusa.
- S4: fatto in parte — vedi C42.
- S5: fatto — «Chi invia» (Da solo, predefinito), tetto, minimo, aziende escluse, avviso dopo ogni invio, Annulla,
  stop su CAPTCHA, dati da confermare e documenti; LinkedIn e Indeed come eccezione con rischio di blocco.
- S6: fatto — Impostazioni › Avanzate › Esperimenti, spenti.
- S7: fatto — vedi C39.
- S8: fatto — vedi C38; il backend manda già solo il centro del comune a OSRM (`commute/routing.py`).
- S9: fatto — vedi C41.
- S12: fatto — vedi C117.
- S13: fatto — esteso a Chiavi (nome, limite, uso) ed editor del CV; restano con un pulsante l'indirizzo di casa
  (un solo campo) e la modifica di un utente in Admin.

### Blocco B: usabilità (05/12/2026)

- C1: fatto — ogni controllo cambiato diventa un chip, distanza compresa; il nome salvato usa minuti e un solo contratto.
- C2: fatto — «Apri la pagina di accesso» (e «Apri la finestra del CAPTCHA»); l'app si accorge da sola dell'accesso riuscito e riprende.
- C17: fatto — anteprima e diario usano dominio e percorso inseriti; il nome del sito finto viene dal dominio.
- C18: fatto — campi in € con controllo immediato («abc» dà errore); sotto la spesa avviso in riga con «Abbassa lo stesso» / «Lascia»; i totali si ricalcolano.
- C19: fatto diversamente — esperienze, patente e attestato al passo «dati» con Giusto / Correggi; il disaccordo «1 pagina / 2 pagine» non l'ho ritrovato: un solo conteggio, quello della lettura del CV.
- C20: fatto — primo giorno e pagine vuote: niente badge, «Prima ricerca in corso» nella barra, spesa 0,00 €, pagine vuote con l'azione giusta.
- C21: fatto — intestazione e piè fissi con l'azione del momento; fasi finite ridotte a «5 di 5 fasi fatte».
- C22: fatto diversamente — dopo «Compilo» titolo e lettera sono in sola lettura con «Modifica e ricompila»; prima della compilazione non ho aggiunto una fase di modifica.
- C23: fatto — toast «Segnata come inviata · Annulla», stato «Inviata (segnata da te)», contatori e badge ricalcolati.
- C24: fatto — criterio scritto nel menu (punteggio meno i minuti oltre 15), «−N tragitto» sotto il punteggio; il toast dice se l'ordine coincide con quello per punteggio.
- C25: fatto — lo stato è un'etichetta sulla riga del titolo (bozza compresa); si taglia il titolo, mai lo stato.
- C26: fatto — sezioni con sinonimi (budget, spesa, documento, indirizzo, rotta…), «Recenti» e «Azioni frequenti» a palette vuota; manutenzione e stati dimostrativi solo cercandoli.
- C27: fatto — «Candidati» e tasto C restano in Annunci con «Bozza creata · Apri · Annulla»; «Elimina bozza» nella candidatura.
- C28: fatto diversamente — un solo «Avvisi» con «Da fare tu» e «Notizie»; le attività in corso si aprono dalla barra di stato; la pagina Da sistemare resta, raggiunta da Avvisi.
- C61: fatto — «Spegni la fonte» agisce sul posto con Annulla; i collegamenti che portano altrove si chiamano «Apri … ›».
- C62: fatto — aprire una finestra aggiunge un passo alla cronologia; Indietro la chiude; con filtri cambiati toast «Filtri scartati» con Annulla che la riapre.
- C64: fatto — mansioni del profilo già scelte come chip; una riga spiega i cambi di stima oltre il 30 %.
- C65: fatto diversamente — distanza predefinita visibile («predefinito»), «Avvisami» spento e non attivabile con «Solo a mano»; «Dove, in dettaglio» non l'ho ridisegnato, solo il riepilogo.
- C66: fatto — «Salvata: la trovi in Le mie ricerche, qui sopra», con il menu evidenziato.
- C67: fatto — «Salvata nella Banca risposte · ora» sotto la risposta e «Salvato alle …» nella barra.
- C68: fatto — dopo la scelta della risposta la pagina scorre fino a «Apri l'email pronta».
- C69: fatto — «istruzioni di lettura», niente robots.txt; «Avanti un passo» in «Avanzate»; a fine apprendimento l'intestazione resta pulita e in fondo ci sono «Correggi a mano», «Chiudi», «Salva fonte».
- C70: fatto — «Manca un componente… [Installa]» con installazione in un clic; «Non più valida»; codici (401, uv) in «Dettagli».
- C71: fatto — la conferma nomina la chiave che resta oppure «tutto passa a Ollama sul tuo PC… circa 3 volte più lento».
- C72: fatto — «Soglia» ovunque, tolta dal Budget (collegamento a Valutazione); «Copia dell'annuncio» per l'archivio.
- C73: fatto — interruttore con icona piena o vuota, toast con Annulla.
- C74: fatto — stati vuoti di Risultati, Settimana e Da sistemare con un'azione utile («Apri gli annunci»).
- C75: fatto diversamente — il sito imparato entra nella tabella Fonti con l'etichetta «imparata» e i suoi comandi; per la testata fissa basta lo scorrimento con margine (la riga non finisce sotto).
- C100: fatto — etichette della mappa posate dove non coprono gli spilli; legenda «cerchio chiaro = sopra la soglia».
- C101: fatto — banner dei cookie come striscia in fondo all'anteprima.
- C102: fatto — «Hai già una candidatura» con «Vai alla candidatura».
- C103: fatto — «Conferma» del dato con toast e Annulla.
- C104: fatto — «le 5 più probabili delle 8».
- C105: fatto — documento normale: solo toast con Annulla; conferma in riga solo per CV e identità.
- C125: fatto — «Modifica» / «Fine» su Dati personali ed Esperienze, salvataggio quando lasci il campo, «Ultima modifica · Annulla».
- C126: fatto — «Ferma la ricerca» e «Rimanda» nei Dettagli della ricerca, con Annulla.
- C127: fatto — «Le mie azioni» dalla barra di stato («Salvato alle … · N azioni»), ogni Annulla registrato; anche in Ctrl K.
- Resto del blocco C (S13): fatto — salvataggio automatico con «Ultima modifica · Annulla» anche per l'indirizzo di casa (Profilo e Annunci) e per la modifica di un utente in Admin (con controllo dell'email).
- In più: classe `.f-tr` della riga degli annunci rinominata `.f-trow` (si scontrava con la linea del tempo e rompeva l'elenco).

Compiti del critico rifatti con Playwright (1366×768, `scratchpad/fix-B/tasks.py`):

| Compito | Prima: clic e vicoli ciechi | Dopo: clic e vicoli ciechi |
|---|---|---|
| 1. Primo avvio | 5; promessa diversa dalla realtà, badge rimasti | 7 (con Giusto e scelta dell'AI); 0: esperienze al passo dati, niente badge, «Prima ricerca in corso» |
| 2. Nuova ricerca | 7; ricerca salvata sbagliata | 8 (3 per togliere mansioni del profilo già scelte); 0: nome «Carrellista, Bologna e 45 min, indeterminato» |
| 3. Migliore vicino a casa | 2; stesso ordine del punteggio | 2; 0: ordine diverso (Emiliana, 15 min, sale) e criterio nel toast |
| 4. Candidatura | 5 + 2 scorrimenti; azione sotto la piega, niente Annulla, contatori fermi | 6 (Apri dal toast, risposta alla domanda); 0 scorrimenti, Annulla, contatori aggiornati |
| 5. Documento | elimina 2 + Annulla 1 | elimina 1 + Annulla 1; 0 |
| 6. Imparare un sito | 9; sito sbagliato, nessuna finestra | 11 (2 risposte + finestra di accesso); 0: sito giusto, finestra, intestazione pulita alla fine |
| 7. Colloquio | 1; nessun segnale di salvataggio | 1; 0: «Salvata nella Banca risposte · ora» |
| 8. Offerte | 1 + 2; pulsante sotto la piega | 1 + 1; 0: «Apri l'email pronta» visibile |
| 9. Cosa non funziona | 1; 3 centri, gergo | 2 (Avvisi › Apri Da sistemare); 0: un centro, niente uv/401/Fetch nei titoli |
| 10. Budget | 1 campo; fallisce in silenzio | 1 campo; 0: «abc» errore, 0,20 € avviso in riga, 3,00 € salvato con toast |

### Blocco D: utente e funzioni mancanti (05/12/2026)
Funzioni da backend in `BACKEND-NUOVO.md` («Blocco D»), modifiche allo spec in `SPEC-DA-AGGIORNARE.md`. Il prototipo ha
un solo utente finto (Marco, magazziniere): niente selettore di persone; i campi per gli altri profili si vedono
scegliendo «Ibrido» o «Da remoto» nelle Preferenze.

- C4: fatto (scelta 3) — Candidature › «Aggiungi»: link, testo, foto (stessa lettura animata dei documenti, poi la
  valutazione), «Candidatura fatta fuori» con canale e data; tutto entra nel Registro delle ricerche (anche da
  Obblighi › Registro). Segnalibro «Aggiungi a SearchJob» spiegato in Impostazioni › Fonti › Aggiungi dal browser.
- C31: fatto (scelta 11) — «Dove vuoi lavorare» prima voce di Zona e tragitto, giorni in ufficio con l'ibrido, zona e
  tragitto messi da parte con il solo remoto; stessa domanda nel primo avvio; criterio «Dove si lavora» nei pesi.
- C32: fatto — gruppo «Lavoro da remoto e all'estero» (fuso, paesi, dove lavori in regola, dipendente estero o EOR,
  B2B); la riga delle fonti remote dice i motivi dello scarto (27 lavori al computer, 5 solo USA, 2 fuso).
- C33: fatto — il passo AI consiglia la chiave a consumo leggendo la memoria del PC, nomi tecnici in piccolo, chi paga
  detto chiaro; senza scelta il pulsante è «Continua senza AI» con la conseguenza scritta.
- C34: fatto — riga «Avvisi via email» con i portali riconosciuti dal backend e «Come si attiva» in 3 passi; un annuncio
  arriva come «LinkedIn via email».
- C82: fatto — due passi guidati (verifica in due passaggi, password per le app) e «Anche senza posta collegata
  funziona» ben visibile.
- C83: fatto diversamente — unità (netto al mese o lordo all'anno) e valuta scelte nelle Preferenze e usate uguali in
  Nuova ricerca, l'altra come stima; gli stipendi dentro gli annunci restano nel testo dell'annuncio.
- C84: fatto — Livello (junior, intermedio, senior), Tirocinio e Graduate program, «Partita IVA senza punti in meno da
  … €» quando la partita IVA o il B2B sono scelti; criterio «Livello diverso».
- C85: fatto — tipo di colloquio nella scheda (risorse umane, tecnico, in inglese, di gruppo) con domande proprie e
  simulazione nel tipo e nella lingua scelti; risposte solo dalla Banca risposte e dal Profilo.
- C86: fatto — «Reputazione» in Aziende con link di ricerca alle recensioni (nessuna lettura automatica); le note
  diventano «Note e cosa hai sentito».
- C114: fatto — WhatsApp o Telegram da soli non bastano, serve un secondo segno.
- C115: fatto — la spesa nella barra di stato dice «la paghi tu al fornitore», con il tetto al passaggio, e porta al
  Budget.
- C119: fatto — aziende di tipo «Agenzia per il lavoro» (Gi Group, Randstad) con la scheda Agenzie in Aziende: iscrizione, referente nei
  Contatti, richiamo ogni 2 settimane con «Ho chiamato oggi» e Annulla, missioni; collegata dalla riga Agenzie in
  Fonti.
- C120: fatto diversamente — Impostazioni › Candidature dice quali sistemi di moduli l'agente conosce già e che sugli
  altri si ferma sui campi che non capisce; nessuna compilazione dimostrativa per ogni sistema.
- C121: fatto — riga del limite d'età nel «Perché» di Felsinea Trasporti; per l'eccezione della NASpI rimanda al
  Centro per l'impiego, perché la regola è da verificare.
- C122: fatto — «Chi conosco qui» in Aziende (dai Contatti e dal CSV delle connessioni LinkedIn, che resta sul PC), con
  «Chiedi una presentazione».
- C123: non fatto — notifiche sul telefono sospese dalla decisione del 03/12/2026 (solo PC).
- C124: fatto — «Rispetto al mercato» nell'Offerta, solo dagli annunci raccolti; la conversione delle valute sta nelle
  Preferenze.
- Corsi (C42, passati al blocco D): fatto — in Profilo › Suggerimenti, legati alle lacune che tornano (SAP, patente C),
  trovati solo al clic, con «Riassumi» e «Lo seguo» che entra nel Registro.
- Profilo › Suggerimenti (richiesta dell'utente): fatto — patente C, SAP, attestato HACCP, mese d'inizio mancante; per
  ognuno perché, peso, azione e «Non mi interessa» con Annulla. Il dato da confermare non si ripete: resta in cima al
  Profilo e in Da sistemare. Le righe «manca» del Profilo rimandano ai Suggerimenti.
- `keys.py`: da 94 a 90 controlli perché il blocco B ha spostato «Attività» dalla testata alla barra di stato e lo
  script cercava le finestre solo in testata e barra laterale. Ora le cerca anche nella barra di stato («Attività» e
  «Le mie azioni») e controlla la finestra «Aggiungi» delle Candidature.

### Scelte dell'utente portate (05/12/2026)
- Invio automatico: predefiniti confermati (3 al giorno, minimo 75): nessun cambio.
- C129: fatto — dissolvenza di 160 ms con curva (.2,0,0,1) solo quando cambia la pagina (`#page.pgf`), spenta con
  prefers-reduced-motion. Sostituisce il «non fatto» del blocco A.
- C130: deciso — solo tema scuro, niente tema chiaro. Sostituisce il «non fatto» del blocco A.
- C22: fatto — per modulo e portale, prima delle fasi una finestra «Prima di compilare: titolo e lettera» con i due
  campi modificabili e «Approva e compila»; dopo «Compilo» sola lettura con «Modifica e ricompila». In Impostazioni ›
  Candidature una riga dice che l'invio automatico usa come modello l'ultima versione approvata. Sostituisce il
  «fatto diversamente» del blocco B.

## Modifiche dell'utente portate (05/12/2026)
L'utente ha modificato l'artefatto pubblicato (versione `1796504333-f690`, fatta sopra `1796485337-6f1e`). Base
ricostruita dal commit `e84933d8` (stesso `build.py`), versione live letta tutta, diff base → live con difflib e
unione a tre vie (`git merge-file`) sul sorgente attuale. Modifiche trovate e portate in `index.src.html`:
- CSS in fondo allo stile del sorgente: griglie delle tabelle più visibili, testo più arioso, «scorre la pagina,
  non i riquadri» (niente barra orizzontale, testo intero che va a capo), Profilo più arioso (`pf-pg`),
  visualizzatore dei documenti (`dv-sheet`), pagina Statistiche (`st-*`), `.gen-2`, `.f-st.er`.
- Testata: data e ora del prototipo («Giovedì 3 dicembre 2026 · 10:42»).
- Pannello: titolo «Giovedì 3 dicembre» e «Dall'ultima volta» tolti (titolo nascosto per i lettori di schermo),
  riquadro dei numeri in cima (`order:-1`).
- Pagina «La settimana» tolta (route, dati `WK`, `lastBox`).
- «Risultati» diventa «Statistiche» (menu, titoli, collegamenti) e la pagina è rifatta per area.
- Profilo: classe `pf-pg`, sottotitolo tolto, pulsante «Visualizza» su ogni documento con il visualizzatore
  `docView` (anteprima disegnata pagina per pagina, «Apri l'originale», «Chiudi»).
- Impostazioni › Generale: «Mostra dettagli tecnici» acceso di serie e senza interruttore; tolti «Pagina che si apre
  per prima» (si apre sempre il Pannello), «Dati dai documenti» e «Voci che stanno altrove»; «Avvio e chiusura» e
  «Lingua e date» affiancati (`gen-2`).

Conflitti con le correzioni dei blocchi (vince l'utente; della correzione resta ciò che non contraddice):
- Testata: il blocco B aveva tolto «Attività» (spostata nella barra di stato); l'ora dell'utente si aggiunge alla
  testata attuale, «Attività» resta nella barra di stato.
- Pannello, «Dall'ultima volta»: il blocco B l'aveva reso a chip; l'utente l'ha tolto: tolto.
- Risultati: il blocco A aveva rifatto le barre (`rsBar` con `role="img"` ed etichetta); vince «Statistiche»
  dell'utente; `rsBar` accessibile resta definita. In Impostazioni › Candidature resta il testo del blocco C (con il
  collegamento agli esperimenti), con «Apri Statistiche».
- Documenti del Profilo: la riga del blocco A (nome file in carattere `code`) più il pulsante «Visualizza».
- Generale: il blocco A aveva aggiunto «Leggibilità e tastiera» (dimensione del testo, scorciatoie da un tasto):
  è accessibilità e non contraddice la scelta dell'utente, quindi resta, in fondo alla pagina dopo i suoi riquadri.
- Barra laterale: tolto il rimando a «La settimana».
- Tinte: la legenda di Statistiche dell'utente estende il ghiaccio a «candidature, tempi e scadenze»; i titoli dei
  suoi riquadri sono entrati nel catalogo di `tinte.py` con quel significato.
- Pubblicata `1796508196-1c8d` sopra `1796504333-f690`. Controlli: `crawl.py` 4999 elementi su 80 rotte, 0 guasti;
  `keys.py` 102 OK; `tinte.py` 0 errori.

## Modifiche dell'utente portate (seconda volta, 05/12/2026)
Decisione dell'utente: la fonte di verità è l'artefatto. La live `1796509077-cdd9` (fatta con i commenti applicati
da Claude nell'artefatto sopra la nostra `1796508196-1c8d`) è stata salvata su disco con `read_file` (`paths`) e
confrontata con la base ricostruita da `main` (`build.py`). Diff: 1 blocco di stile e 17 di script, tutti in
`index.src.html`, portati in automatico con un'ancora di una riga per blocco; nessun conflitto (il sorgente non era
cambiato dalla pubblicazione). Commenti letti: voto 1–10 (meteo rifiutato, scelto il quadrante «A»), criteri e pesi
a 4 livelli; quelli della prima volta erano già portati.
- Stile: `vchip`, `vpick`, `f-best` e `f-gauge` per il voto, `tr.cg` (gruppi di criteri), `f-seg.lvl` (4 livelli).
- Voto: `VLAB`, `vOf` (punteggio / 10 arrotondato, da 1 a 10), `vS` (soglia come voto), `vCol`, `dial` (quadrante
  SVG a 10 tacche con lancetta, doppio anello sul 10), `vChip`, `vPick` (10 pulsanti che salvano `soglia = voto×10−5`
  nel Registro con Annulla). `fScore` mostra quadrante, voto ed etichetta.
- Mappa: i cerchi mostrano il voto; legenda «numero = voto su 10». Pannello: «voto 7 o più» nel riquadro dei nuovi
  migliori e nel numero in alto. Annunci: colonna «Voto», riga «Sotto il voto 7», dettaglio con quadrante grande,
  «/10», scala 1–10 con «avvisi da 7», «Perché 9/10»; `wvEval` anima il voto.
- Preferenze › Soglia e Impostazioni › Valutazione › Soglia: `vPick` al posto del campo «su 100» e del metro.
- Criteri e pesi: `LVN`, `LVV` (punti per livello), `lvlc` (radiogroup a 4 livelli che salva con `stSet`); 6 criteri
  nuovi (`w.fresh`, `w.ben`, `w.plus`, `w.exp`, `w.agz`, `w.ora`) con valori iniziali e nomi per il Registro;
  gruppi «A favore», «Contro», «Tetto al punteggio».
- Annunci poco affidabili: stessi livelli, 3 segnali nuovi (`a.nopay`, `a.vague`, `a.mail`), gruppi «Annunci fermi o
  vecchi» e «Annunci fatti male»; il campo dei giorni di «annuncio vecchio» diventa testo.
- Statistiche: «Voti degli annunci», un riquadro per voto da 10 a 1 con il suo quadrante.

Fatto da noi sopra la live:
- Tolta dal Registro (`ST.log`, id 4) la voce «Profilo dai documenti», orfana dopo che l'utente ha tolto il riquadro
  «Dati dai documenti» da Impostazioni › Generale. Pubblicata `1796510537-181e` sopra `1796509077-cdd9`.
- `tinte.py`: nel catalogo «Voti degli annunci» (valutazione) sostituisce «Punteggi degli annunci»; la regola non
  cambia.
- Lasciate come le ha messe l'utente: 9 righe vuote con soli spazi dentro le tabelle dei criteri (resti delle righe
  tolte, innocue) e la voce del Registro «Soglia 70 → 65 su 100», che con il voto andrebbe riscritta: punto aperto
  in `MODIFICHE-UTENTE.md`.
- Controlli: `crawl.py` 5217 elementi su 80 rotte, 0 guasti; `keys.py` 102 OK; `tinte.py` 36 riquadri, 0 errori.
