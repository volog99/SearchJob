# Critica del prototipo vista dall'utente (variante F, 05/12/2026)

Chi scrive fa la parte di una persona in Italia che cerca lavoro come magazziniere. Usa solo il PC, a 1366×768.
Vuole un tool personale che le faccia risparmiare tempo, fatica e soldi.

## Come è stata fatta

- Prototipo costruito con `build.py` e servito da `python -m http.server` (porta riservata) e aperto con Playwright
  (Chromium) a 1366×768. Il Playwright del plugin era occupato da un'altra sessione: si è usato quello del backend.
- 12 compiti eseguiti con clic veri, da script. Tempi e clic misurati dallo script. Le attese animate del
  prototipo sono comprese, la digitazione è istantanea: per una persona vera i tempi vanno almeno raddoppiati.
- Prima di proporre sono stati letti: `docs/idee/quaderno.md`, `docs/roadmap.md`, lo spec principale (§1, §2,
  §7.3–§9, §16), `BACKEND-NUOVO.md`, `README.md`, `docs/design/critica-mockup.md` e `docs/design/ricerca-ux.md`.
  Quello che c'è già è segnato nelle tabelle.
- Ricerca online su Teal, Huntr, Simplify, Jobscan, Kickresume, Careerflow, InfoJobs, Indeed e sulle truffe del
  lavoro in Italia (fonti in fondo).

### Misure per compito (dal Pannello, salvo dove indicato)

| Compito | Clic | Cambi di pagina | Tempo misurato | Esito |
|---|---|---|---|---|
| 1. Primo avvio e CV | 13 | 0 (5 passi) | 11 s | Finito, ma il CV arriva per ultimo e poi si apre un Pannello già pieno |
| 2. I 5 migliori vicino a casa | 3–4 | 1 | 4 s | Non riesce: niente filtro di tragitto o di distanza nella pagina, niente mappa |
| 3. CV per Rossi e stampa | 3 | 1 | 4 s | Finito, ma il modello predefinito ha l'ATS a 50 e non c'è «Stampa» |
| 4. Candidatura con l'ATS | 3 | 2 | 6 s | Non riesce: l'unico canale è l'email, anche se l'annuncio viene da Indeed |
| 5. Colloquio delle 16:30 | 2 | 2 | 5 s | Parziale: una chat con 3 punti, niente domande probabili |
| 6. Offerta Coop | 2 | 1 | 4 s | Parziale: una chat; niente confronto, netto, risposta o negoziazione |
| 7. Ricerca salvata e ripetuta | 8 + 1 | 1 | 6 s + 1 s | Finita; la lista delle ricerche è solo sul Pannello, sotto la piega |
| 8. Insegnare un sito nuovo | 4 | 1 | 36 s | Solo per il sito già proposto: manca il campo per incollare un indirizzo |
| 9. Spese AI e privacy | 1 + 1 | 3 | 2 s | Le pagine sono alte 3714 e 2806 px; la regola sui documenti d'identità è vecchia |
| 10. Azienda di un mese fa | 0 (Ctrl K) | 1 | 3 s | Finito con il nome; con il comune («Anzola») o il mese non trova nulla |
| 11. La settimana dopo | — | — | — | Non riesce: non c'è «cosa è cambiato» né una pagina dei risultati |
| 12. Errore o fonte rotta | 1–3 | 1–2 | 2 s | Parziale: errori sparsi in 6 posti; il triangolo porta in Admin |

**Dopo le correzioni (05/12/2026)**, stesso metodo (Playwright, 1366×768, 0,6 s di attesa dopo ogni clic):

| Compito | Clic | Tempo | Esito |
|---|---|---|---|
| 1. Primo avvio e CV | 8 | 5,7 s | Finito: CV per primo, dati letti da confermare, AI in tre schede, Pannello del primo giorno con la ricerca partita |
| 2. I 5 migliori vicino a casa | 4 | 3,2 s | Finito: «Entro 30 min» e «Migliori vicino a casa»; c'è anche la mappa |
| 3. CV per Rossi e stampa | 2 | 1,8 s | Finito: predefinito «Per inviare online» (ATS 88), «Stampa» usa la versione per la carta |
| 4. Candidatura con l'ATS | 5 | 12,6 s | Finito: modulo InRecruiting compilato, una domanda nuova, «Invia» premuto dall'utente (3,5 s sono l'animazione) |
| 5. Colloquio delle 16:30 | 1 | 1,2 s | Finito: scheda con 8 domande e fonti, cosa chiedere, cosa chiarire, simulazione |
| 6. Offerta Coop | 2 | 1,9 s | Finito: confronto con netto, lordo stimato, CCNL, prova, tragitto; risposta pronta |
| 7. Ricerca salvata e ripetuta | 6 | 5,4 s | Finito: creata, salvata e ripetuta da «Le mie ricerche» in Annunci |
| 8. Insegnare un sito nuovo | 3 | 3,9 s | Finito con un indirizzo qualsiasi: controllo di robots, termini e costo, poi l'apprendimento |
| 9. Spese AI e privacy | 0 | 1,5 s | Finito: spesa per uso in cima; pagina AI alta 726 px (prima 3714); Sicurezza 2971 px (prima 2806) |
| 10. Azienda di un mese fa | 0 (Ctrl K) | 2,3 s | Finito: trova anche «Anzola», «ottobre», «un mese fa» |
| 11. La settimana dopo | 1 | 1,2 s | Finito: «Dall'ultima volta» sul Pannello, pagine Settimana e Risultati |
| 12. Errore o fonte rotta | 2 | 1,8 s | Finito: «Da sistemare» dall'intestazione, ogni riga con la sua azione |

## 1. Sintesi

### I 10 problemi più gravi
1. **Candidatura con ATS impossibile** (#20): «Controlla e invia» prepara solo un'email, anche per un annuncio di
   Indeed. Non c'è un percorso per i moduli online (Workday, InRecruiting, Greenhouse…), cioè il caso più comune.
2. **Non si insegna un sito proprio** (#33): si impara solo il sito proposto. Non c'è il campo «Incolla l'indirizzo».
3. **Regola sui documenti d'identità superata** (#36): la pagina dice «Mai al cloud, nessuna impostazione lo
   cambia». La decisione del 05/12/2026 è: cloud solo con conferma, ogni volta. L'utente riceve un'informazione falsa.
4. **«Vicino a casa» non si può chiedere** (#9, #10, #11): non c'è l'indirizzo di casa (si parte da Bologna
   Centrale), la mappa non c'è più, nella pagina Annunci non c'è un filtro di distanza o di tragitto.
5. **Colloquio e offerta finiscono in una chat** (#24, #26): mancano la scheda colloquio e il confronto delle
   offerte promessi dallo spec §8.5. Per le due decisioni più importanti della settimana la risposta è di 3 righe.
6. **Il CV predefinito per la candidatura non passa l'ATS** (#16): «Stampa elegante» dà 50/100, eppure
   «Usa per la candidatura» lo propone.
7. **Fatti che non tornano nel CV** (#17, #18, #19): il testo del CV dice «31 min in treno» senza fonte;
   «Inglese scolastico» diventa «A2»; l'esperienza vale 6, 5, 4 o 3 anni a seconda della pagina.
8. **Nessun «cosa è cambiato»** (#40): dopo una settimana non c'è un riassunto. Il riepilogo settimanale esiste
   solo come interruttore nelle Impostazioni, e la pagina Risultati è sparita.
9. **Numeri delle fonti diversi in 4 posti** (#13): 15 su 16, 8, 6 su 8, 6 su 6. Anche i numeri per fonte cambiano
   (Indeed 21 o 11). Una persona smette di fidarsi dei numeri.
10. **Primo avvio nell'ordine sbagliato** (#1, #2, #3): prima password e chiave AI, poi nome e mansioni, solo alla
    fine il CV, che li avrebbe compilati da solo. Alla fine non parte la prima ricerca.

### Le 10 idee di maggior valore
1. **Assistente ai moduli ATS sul PC** (Simplify lo fa per oltre 100 portali): Playwright compila, l'utente
   controlla e preme Invia.
2. **Indirizzo di casa e tragitto vero**, con auto, mezzi o bici, filtro «entro N minuti» e mappa in Annunci.
3. **Netto dal lordo e confronto delle offerte**: RAL ↔ netto mensile, CCNL e livello, periodo di prova, tragitto,
   scadenza della risposta e bozza «accetto / chiedo / rifiuto».
4. **Scheda colloquio**: domande probabili, risposte dalla Banca risposte, cosa chiedere, cosa portare, .ics,
   simulazione e «Com'è andata?» dopo.
5. **«Dall'ultima volta»** in cima al Pannello: risposte arrivate, annunci nuovi buoni, scadenze, cose saltate.
6. **Copia dell'annuncio salvata**: gli annunci spariscono prima del colloquio (Teal salva il testo).
7. **Truffe**: badge sull'annuncio e «Chi ti ha contattato?». Si incolla un messaggio WhatsApp o un numero e
   SearchJob dice se ti sei mai candidato lì.
8. **Statistiche che aiutano a decidere**: quali fonti e quale CV portano risposte, tempo medio di risposta.
9. **Una sola casella «Da sistemare»** per errori, chiavi rifiutate, fonti rotte e fatti da confermare, con
   l'azione su ogni riga.
10. **Percorsi italiani completi**: InPA con scadenza del bando, collocamento mirato (L. 68/99), GOL e Garanzia
    Giovani, agenzie per il lavoro (a quali hai già dato il CV).

## 2. Tabella dei problemi

Gravità: bloccante (il compito non si finisce), alta, media, bassa. «Backend nuovo» = serve codice nuovo nel
backend, oltre a quello già annotato in `BACKEND-NUOVO.md`.

| n. | Pagina o compito | Problema | Gravità | Prova: clic e tempi | Soluzione migliore | Costo | Backend nuovo? | Stato |
|---|---|---|---|---|---|---|---|---|
| 1 | Primo avvio (1) | Il CV si carica per ultimo (passo 5). Prima si chiedono nome, mansioni e zona, che il CV contiene già. | alta | 13 clic, 11 s; passi 3 e 4 doppi | Ordine: 1) carica il CV (o «non ce l'ho»), 2) conferma i dati letti, 3) cosa cerchi, precompilato dal CV, 4) AI, 5) password solo se servono chiavi o documenti. | M | no | fatto |
| 2 | Primo avvio (1) | Primo passo: «Master password», in inglese, senza «mostra», senza misura di forza. Si chiede impegno prima di dare valore. | media | Passo 1 di 5 | «Password della cassaforte», occhio «mostra», misura semplice, «Stampa su carta il promemoria». Chiederla quando la cassaforte serve davvero (prima chiave o documento d'identità). | S | no | fatto |
| 3 | Primo avvio (1) | Con il campo chiave vuoto «Continua» va avanti senza dire nulla. Non spiega dove si prende una chiave, quanto costa, né offre l'abbonamento Claude (già nel progetto, PR #94). | alta | 1 clic, nessun avviso | Tre schede: «Gratis sul PC (Ollama)», «Abbonamento che hai già», «Chiave a consumo (≈1–3 €/mese)», ognuna con passi guidati e verifica. Senza scelta: «Lo faccio dopo» esplicito. | M | no | fatto |
| 4 | Primo avvio (1) | «Finisci» porta al Pannello pieno di dati e dice «la prima ricerca la avvii dal Pannello»: non parte niente da sola. | alta | 13° clic, toast | «Finisci» avvia la prima ricerca e mostra il Pannello del primo giorno: lista «Per cominciare» (indirizzo, preferenze, fonti, posta), con la ricerca che avanza. | M | no | fatto |
| 5 | Pagine vuote | Lo stato vuoto del Pannello ha un solo pulsante. Preferenze e Collegamenti dicono «si riempie con le ricerche», cosa falsa, e mostrano «Torna ai dati», che è del prototipo. | media | 9 pagine vuote viste | Testo e azione per pagina: Preferenze «Dimmi cosa cerchi (2 min)»; Collegamenti «Collega la posta per inviare e leggere le risposte». Pannello vuoto = lista «Per cominciare» con 4–5 voci spuntabili. | S | no | fatto |
| 6 | Profilo, CV (1) | Il CV letto dice «Inglese: scolastico», la scheda propone «A2». L'AI assegna un livello QCER che il documento non dà. | alta | Esempio «CV» della lettura animata | Si propone «scolastico (livello da confermare)» con le opzioni A1–C2 e la frase «Il CV non dice il livello». Niente livello senza fonte. | S | sì | fatto in modo diverso: nella proposta resta «scolastico · livello da confermare»; il livello A1–C2 lo sceglie l'utente nel Profilo, così la proposta non suggerisce un valore |
| 7 | Profilo, CV | Il file di partenza si chiama CV_2024.pdf nel Profilo e CV_2026.pdf nella lettura animata. | bassa | Profilo e «Carica documento» | Un solo nome nei dati finti. | S | no | fatto |
| 8 | Annunci (2) | «Apri i 14 annunci di oggi» apre la linguetta «Sopra la soglia 17», non «Nuovi da oggi 14». | media | 1 clic, 0,8 s | Il link apre la vista che nomina. Il testo segue la vista: «Apri i 14 nuovi». | S | no | fatto |
| 9 | Annunci (2) | Non c'è un filtro di distanza o di tragitto nella pagina. «Contratto» e «Ordina» cambiano valore a ogni clic, senza mostrare le scelte. | alta | 3–4 clic; ordine «per distanza» trovato solo per caso | Barra filtri con menu veri: «Entro 30 min ▾», «Contratto ▾», «Ordina ▾» con elenco visibile. Ordinamento «migliori vicino»: punteggio pesato per minuti. | M | no | fatto |
| 10 | Annunci (2) | La mappa (Leaflet, già nell'app) non compare. Per «vicino a casa» è lo strumento più veloce. | alta | Nessun controllo «Mappa» | Interruttore «Elenco / Mappa» in Annunci; sulla mappa casa, raggio e linee dei mezzi. | M | no | fatto in modo diverso: interruttore Elenco / Mappa con casa e raggio; le linee dei mezzi servono dati GTFS (BACKEND-NUOVO.md) |
| 11 | Annunci, Profilo (2) | Senza indirizzo i tragitti partono da «Bologna Centrale». Il dettaglio dice «31 min in treno da Bologna Centrale», cosa diversa da «da casa». | alta | Dettaglio Rossi; Profilo «Indirizzo: non indicato» | Chiedere indirizzo o via e numero civico (restano sul PC) al primo avvio. Finché manca, una striscia in Annunci: «Tragitti stimati dalla stazione: aggiungi il tuo indirizzo». | S | no | fatto |
| 12 | Annunci (2) | Nell'elenco mancano comune, contratto e stipendio. Ci sono solo km e fonte. Per scegliere bisogna aprire ogni annuncio. | media | 6 righe, 1 clic per riga | Riga su due linee: «Rossi Logistica · Castel San Pietro · 31 min» e «Indeterminato · 1.650 € netti». La fonte va in grigio. | S | no | fatto |
| 13 | Pannello, Annunci, Fonti (2, 12) | Conteggi delle fonti diversi: «15 attive su 16» (Fonti), «8 fonti attive» (Nuova ricerca), «6 su 8» (Dettagli), «6 di 6» (Dal vivo). Indeed 21 o 11, Adzuna 9 o 14. | alta | 4 pagine confrontate | Un solo insieme di dati finti per le fonti, letto da tutte le viste; nell'app un solo conteggio dal backend. | S | no | fatto |
| 14 | Dal vivo (2) | «Guarda dal vivo» mostra Gardini e Coop come «da valutare», ma sono candidature già in corso. | media | 1 clic, 2,5 s | Le righe già note hanno il badge «già candidato» e non contano tra i nuovi. | S | no | fatto |
| 15 | Nuova ricerca (7) | La tendina «Aziende da escludere» contiene 13 voci «undefined». | media | Gruppo «Azienda» aperto | Correggere la lista (bug del prototipo) e usare un campo con ricerca. | S | no | fatto |
| 16 | CV (3, 4) | Il modello predefinito è «Stampa elegante», con ATS 50/100, ed è proprio quello che va alla candidatura con «Usa per la candidatura». | alta | 1 clic da Annunci, 1,2 s | Due uscite separate e sempre pronte: «Per inviare online» (ATS, una colonna) e «Per stampare». La candidatura usa sempre la prima, la stampa la seconda. | M | no | fatto |
| 17 | CV (3) | Il testo del profilo nel CV dice «posso raggiungere Castel San Pietro Terme in 31 min in treno». Questo fatto non è tra i 14 controllati dalla fedeltà. | alta | Linguetta Fedeltà: 14 dati, la frase manca | Ogni frase del riassunto ha una fonte o non entra. Il tragitto non va nel CV: è una stima, non un fatto dell'utente. | S | sì | fatto |
| 18 | CV, Admin (3) | L'esperienza vale 6 anni (Profilo), «lo hai fatto per 4 anni» (proposta di adattamento), 3 anni di retrattile (errore in Admin). | alta | 3 pagine | Un solo calcolo deterministico degli anni per mansione, nel Profilo, citato da tutti. Nessun numero di anni scritto dall'AI. | S | sì | fatto |
| 19 | Assistente (5, 6) | «Fedeltà: 3 fatti su 4 verificati» sotto la risposta sull'offerta, senza dire quale fatto non lo è. | media | 2 clic | Il fatto non verificato è sottolineato nel testo e ha «Conferma / Togli». Con un fatto non verificato la risposta lo dice per prima. | S | no | fatto |
| 20 | Candidatura (4) | «Controlla e invia» prepara solo un'email («destinatario dall'annuncio»), anche per un annuncio di Indeed. Non c'è il caso del modulo online con ATS. | bloccante | 3 clic, 6 s; canale email per un annuncio di un portale | Il canale viene dall'annuncio: email, modulo ATS o portale. Per l'ATS: Playwright apre il modulo, compila dal profilo e dalla Banca risposte, si ferma sulle domande nuove e davanti all'Invia; screenshot per passo; «Serve intervento» se blocca (spec §8.1–§8.2). | L | sì | fatto |
| 21 | Candidatura (4) | Nel flusso non si legge la lettera prima dell'invio: si vede solo «Controllo la lettera». | alta | Finestra a 5 fasi | Ultimo passo = anteprima affiancata di CV, lettera e oggetto, modificabili, con il pulsante finale. | M | no | fatto |
| 22 | Candidatura (4) | «Quando la invii, la segno come inviata»: con l'email aperta nel programma di posta l'app non può saperlo. | media | Testo finale | Pulsante «L'ho inviata» più lettura IMAP della cartella Inviati, che è già prevista. Finché non c'è conferma: stato «Pronta, da inviare». | S | sì | fatto in modo diverso: «L'ho inviata» / «Ho premuto Invia» con stato «Da inviare»; la lettura IMAP degli Inviati è backend (BACKEND-NUOVO.md) |
| 23 | Candidature, Contatti (10) | Per Rossi Logistica la candidatura dice «Contatto: da trovare nell'annuncio», Contatti dice «Giulia Montanari, indicata nell'annuncio». | media | 2 pagine | Il contatto dell'annuncio si lega subito alla bozza. | S | no | fatto |
| 24 | Colloquio (5) | Pannello «Prepara il colloquio» porta in Candidature, dove c'è un secondo «Prepara il colloquio» che apre una chat con 3 punti. Il Pannello prometteva «domande probabili». | alta | 2 clic, 5 s | Pagina o pannello «Colloquio» (lo spec §8.5 lo prevede): chi chiama, annuncio salvato, 8–10 domande probabili con la tua risposta dalla Banca, 3 domande da fare, cosa chiarire (sabato), «Simula 10 minuti», .ics, e dopo «Com'è andata?». | M | sì | fatto |
| 25 | Colloquio (5) | «Rileggi l'annuncio»: non si sa se c'è una copia salvata. Spesso l'annuncio originale sparisce prima del colloquio. | alta | Nessuna indicazione | Copia dell'annuncio salvata alla candidatura (testo e PDF), con la data di salvataggio. | M | sì | fatto |
| 26 | Offerta (6) | «Valuta l'offerta» apre una chat. Mancano confronto, netto, CCNL e livello, periodo di prova, ferie, tragitto, risposta e negoziazione. | alta | 2 clic, 4 s | Vista «Offerta»: tabella con l'offerta e le alternative (Rossi in attesa), righe netto/lordo, tragitto, contratto, prova, turni; «Chiedi di più» con argomenti dal CCNL; bozze «Accetto», «Chiedo tempo fino a…», «Rifiuto con garbo»; scadenza nel Pannello. | L | sì | fatto |
| 27 | Preferenze, Nuova ricerca (6, 7) | Unità diverse: «Netto mensile minimo € al mese» nelle Preferenze, «RAL minima € l'anno» nella Nuova ricerca, «1.650 € netti» negli annunci. | media | 2 pagine | Un solo campo con interruttore «netto al mese / lordo all'anno» e conversione mostrata accanto («≈ 23.500 € lordi»). | M | sì | fatto in modo diverso: una sola unità ovunque, netto al mese come negli annunci, con il lordo stimato accanto; niente interruttore, che sarebbe un controllo in più da capire |
| 28 | Nuova ricerca (7) | Il costruttore ripete Preferenze e Profilo: patenti, lingue, auto, ruoli, parole escluse. Due posti per la stessa cosa. | media | 5 gruppi, circa 45 controlli | Nella ricerca solo ciò che differisce: «come le Preferenze, tranne…». Patenti e lingue si leggono dal Profilo, con il link «Cambia nel Profilo». | M | no | fatto |
| 29 | Nuova ricerca (7) | 5 gruppi e circa 45 controlli in una finestra modale: troppo per chi non è esperto. | media | Finestra alta oltre 2 schermi | Prima una riga semplice («Cosa · Dove · Entro quanto»), poi «Altri filtri (n)». Stima «≈ N annunci» sempre visibile. | M | no | fatto |
| 30 | Pannello, Annunci (7) | Le ricerche salvate stanno solo sul Pannello, sotto la piega (pagina alta 1227 px). Annunci, dove si cerca, non le mostra. | media | Ripeti: 1 clic, ma con scorrimento | Ricerche salvate come linguette o menu in Annunci («Le mie ricerche ▾»); sul Pannello solo lo stato. | S | no | fatto in modo diverso: «Le mie ricerche» in Annunci; sul Pannello la lista resta sotto i numeri, perché lì si vede lo stato della ricerca in corso |
| 31 | Pannello | Su 768 px «Nuovi annunci migliori» e «Ricerche» finiscono sotto la piega. | media | Screenshot del Pannello | Barra della giornata più bassa e i 4 numeri in una riga sottile; i 3 annunci migliori sopra la piega. | S | no | fatto |
| 32 | Intestazione | Icone senza testo (Appunti, Assistente, triangolo «2», campanella «3»). C'è anche «Modifica» del prototipo. | bassa | Snapshot dei pulsanti | Etichetta visibile al passaggio e nome accessibile; triangolo = «Da sistemare (2)». «Modifica» solo nella modalità tecnica. | S | no | fatto in modo diverso: triangolo con la scritta «Da sistemare» e il numero, icone con nome accessibile e titolo; «Modifica» resta: è lo strumento di revisione del prototipo, non dell'app |
| 33 | Fonti (8) | Non si può incollare l'indirizzo di un sito da imparare: si impara solo «lavora.rossilogistica.example», già proposto. | bloccante | 0 campi; flusso proposto in 4 clic, 36 s | «Aggiungi un sito» in Fonti (e in Ctrl K): campo indirizzo, controllo robots e costo stimato, poi lo stesso apprendimento guidato. | S | no | fatto |
| 34 | Apprendimento (8) | La domanda sui cookie offre «Sì, solo i necessari» e «Rifiuta tutti»: per chi non è esperto sono la stessa cosa. | bassa | 1 clic | «Solo i necessari (consigliato)» e «Lascia decidere a me ogni volta». | S | no | fatto |
| 35 | Impostazioni › AI (9) | Pagina alta 3714 px: 21 ruoli, 27 modelli, chiavi. La domanda «quanto spendo e per cosa?» non ha risposta in cima. | media | 1 clic da «Budget» | In cima: «Dicembre: 0,38 € · 62 % valutazione annunci · 25 % CV · ultimo giorno 0,04 €», grafico a barre per giorno. Ruoli e modelli in «Avanzate». | M | no | fatto |
| 36 | Sicurezza e privacy (9) | «Documenti d'identità: Mai al cloud. Nessuna impostazione lo cambia. Regola fissa». La decisione del 05/12/2026 dice: al cloud solo con conferma, ogni volta. | alta | Pagina Sicurezza | Testo allineato: «Restano sul PC. Verso un'AI cloud solo se confermi tu, ogni volta, documento per documento». Registro delle conferme. | S | no | fatto |
| 37 | Sicurezza (9) | Nel registro degli invii il ruolo si chiama «Copywriter», nell'elenco dei ruoli «Autore delle lettere». | bassa | 2 sezioni | Un solo nome per ruolo, preso dal `role.yaml`. | S | no | fatto |
| 38 | Sicurezza (9) | «Registrazione aperta» spiega che chiunque nella rete può registrarsi e usare le chiavi AI. Non si vede il valore predefinito. | media | Testo della voce | Spenta di predefinito; accesa solo con il server legato alla rete di casa; avviso rosso con il numero di registrazioni. | S | no | fatto |
| 39 | Ricerca (10) | Ctrl K trova «Zanardi» (3 s, 0 clic), ma non «Anzola» né «ottobre». In Aziende non c'è un campo di ricerca né un filtro per data di contatto. | media | 2 ricerche vuote | Ctrl K cerca anche comune, mansione, persona e date («ottobre», «un mese fa»). Aziende con campo filtro e ordinamento per ultimo contatto. | M | no | fatto |
| 40 | Pannello (11) | Non c'è «cosa è cambiato dall'ultima volta». Il riepilogo settimanale è solo un interruttore delle Notifiche, senza una pagina dove leggerlo. | alta | Nessuna vista | Riquadro «Dall'ultima volta (7 giorni fa)» in cima al Pannello e pagina «Settimana» archiviata, con i numeri e le 3 cose da fare oggi. | M | sì | fatto |
| 41 | Statistiche (11) | La pagina Risultati (imbuto, fonti) del vecchio mockup non c'è. Non si capisce cosa funziona. | alta | Nessuna rotta | Pagina «Risultati» o linguetta in Candidature: imbuto, risposte per fonte, per tipo di CV, per lettera sì/no, tempo medio di risposta. | M | no | fatto |
| 42 | Errori (12) | Il triangolo «2» porta in Admin, che è per l'amministratore. Gli errori sono sparsi in 6 posti: Admin, Collegamenti, Fonti, Attività, Notifiche, AI (chiave 401). | alta | 1–3 clic per ognuno | Una casella «Da sistemare» dall'intestazione: ogni riga con causa in italiano e l'azione (Riprova, Spegni, Sostituisci chiave, Conferma fatto). Admin resta per gli utenti. | M | no | fatto |
| 43 | Admin (12) | L'errore «Grave» sulla lettera a Tecnoservice (fatto inventato) sta in Admin come errore tecnico. Per l'utente è una notizia importante: è partita o no? | alta | Pagina Admin | Nella candidatura: «Bozza bloccata: diceva 5 anni, sono 3. Correggi e invia». In Admin resta la regola. | S | no | fatto in modo diverso: con i dati coerenti la bozza diceva «8 anni», il Profilo dice 5: banner nella candidatura e riga in «Da sistemare» con «Correggi e invia» |
| 44 | Errore di pagina (12) | Sul Pannello in errore c'è «Torna al Pannello». | bassa | Stato dimostrativo | Sul Pannello: «Riprova» e «Apri Annunci». | S | no | fatto |
| 45 | Cassaforte (12) | Dopo 30 minuti si chiude e blocca tutta l'app, anche la lettura degli annunci. Il testo dice però che «le ricerche continuano». | media | Stato dimostrativo | Chiusa la cassaforte, l'app resta usabile. Si chiede la password solo per inviare, per le chiavi o per i documenti. | M | sì | fatto |
| 46 | Collegamenti | Gergo da sviluppatore nella pagina dell'utente: MCP, uv, Node.js, GitHub, `claude_desktop_config.json`. | media | Pagina alta 1250 px | Collegamenti per l'utente: Posta, Calendario, Portali. Connettori, plugin e Claude Desktop vanno in Impostazioni › Avanzate. | S | no | fatto |
| 47 | Impostazioni › Candidature | «Esperimenti A/B» con «probabilità per dichiarare un vincitore». Con 14 candidature al mese non arriva mai un risultato valido. | bassa | Pagina 1500 px | Togliere. Al suo posto in Risultati: «Con la lettera 2 risposte su 6, senza 0 su 8 (pochi dati)». | S | no | fatto |
| 48 | Impostazioni › Candidature | «Spontanee al giorno da 1 a 50»: 50 lettere al giorno rischiano di sembrare spam alle aziende della zona. | media | Campo | Massimo 5 al giorno, ognuna con anteprima. Mai due volte alla stessa azienda in 6 mesi. Avviso sul rischio per la reputazione. | S | no | fatto |
| 49 | Candidature, Impostazioni | InfoJobs è tra i portali, ma InfoJobs Italia ha chiuso il 31/12/2025 (annuncio di Adevinta). | media | Impostazioni › Candidature | Togliere InfoJobs da portali, spec e fonti; elenco dei portali verificato ogni 6 mesi. | S | no | fatto in modo diverso: tolto dal prototipo (portali, impostazioni, siti vietati); spec e documenti delle fonti fuori da docs/design/prototipo restano da aggiornare in una PR a parte |
| 50 | Annunci | Nessun segno di truffa sugli annunci. Il filtro anti-truffa si vede solo nelle Impostazioni. | alta | 6 annunci, nessun badge | Badge «⚠ Controlla» con il motivo nel dettaglio (spec §7.4), e «Candidati» che chiede conferma. | S | no | fatto |
| 51 | Pannello | «Sollecita» dopo 7 giorni; lo spec dice 10. Per le agenzie 7 giorni lavorativi sono pochi. | bassa | Pannello e Impostazioni | Predefinito 10 giorni lavorativi, uguale tra spec, testo e impostazione. | S | no | fatto |
| 52 | Assistente (5, 6) | Colloquio e offerta aprono la chat; il sollecito apre una bozza di email. Lo stesso tipo di azione ha forme diverse. | media | 3 flussi | Regola: azioni = schermata dedicata con un risultato salvato; chat = solo domande libere. | M | no | fatto |
| 53 | Annunci, Pannello | Concorsi: InPA e Gazzetta ci sono, ma nell'elenco un concorso sembra un annuncio normale. Mancano scadenza del bando, requisiti e domanda con SPID. | media | Riga InPA in «Dal vivo» | Badge «Concorso», scadenza in evidenza, requisiti (titolo, età) controllati col profilo, link alla domanda su InPA. | M | sì | fatto |
| 54 | Pannello, Obblighi | Obblighi chiari, ma la catena del Patto di servizio non torna: «fatto il 15 ott», convocazione il 9 dic «Firma del patto di servizio», «Da fare 31 dic se non firmato». | bassa | Pagina Obblighi | Un solo stato del Patto (firmato sì o no, data) da cui derivano le righe. | S | no | fatto |

Conteggio: bloccante 2, alta 21, media 23, bassa 8 (totale 54).

## 3. Tabella delle funzioni nuove

| Idea | Valore per l'utente | Chi lo fa già (prodotto o fonte) | C'è già nel progetto? | Costo | Priorità |
|---|---|---|---|---|---|
| Assistente ai moduli ATS (compila, ti fermi tu su Invia) | Il canale più comune diventa possibile; ore risparmiate | Simplify Copilot (Workday, Greenhouse, Lever, iCIMS, Taleo…) | Previsto in spec §8.2; nel prototipo manca | L | P1 |
| Indirizzo di casa, tragitto vero, filtro «entro N minuti» | Il filtro più usato da chi non ha l'auto | Google Jobs, Indeed (tragitto); Transitous | Minuti stimati sul PC sì; Transitous è un'idea aperta nel quaderno | M | P1 |
| Mappa in Annunci | «Vicino a casa» in un colpo d'occhio | Indeed, Subito | Sì nell'app (Leaflet); manca nel prototipo | S | P1 |
| Netto ↔ lordo (RAL, 13 o 14 mensilità, regione) | Confronti onesti tra annunci e offerte | Calcolatori online (PMI.it, money.it, fiscomania) | No | M | P1 |
| Confronto delle offerte e bozze di risposta | Decidere entro la scadenza senza ansia | Teal (tabella offerte, parziale) | Ruolo «Consigliere del confronto» sì; vista no | L | P1 |
| Scheda colloquio, simulazione, «Com'è andata?» | Arrivare preparati; imparare da ogni colloquio | Huntr (interview tracker), Careerflow | Ruoli 16–17 sì; scheda no | M | P1 |
| Copia dell'annuncio salvata alla candidatura | Rileggere l'annuncio anche se sparisce | Teal, Huntr (salvano il testo) | No | S | P1 |
| Badge truffa sull'annuncio + VIES per la partita IVA | Evitare furti di dati e soldi | Polizia Postale (segnali), Randstad | Filtro §7.4 sì; VIES idea aperta | S | P1 |
| «Chi ti ha contattato?»: incolli numero o messaggio, dice se ti sei candidato lì | Difesa dalla truffa WhatsApp «abbiamo ricevuto il tuo CV» | Nessuno che conosca | No | S | P2 |
| «Dall'ultima volta» e pagina della settimana | Riprendere dopo una pausa in 1 minuto | LinkedIn (novità), Teal (dashboard) | Riepilogo settimanale previsto in §8.5; vista no | M | P1 |
| Risultati: imbuto, fonti, CV, tempi di risposta | Smettere di fare ciò che non funziona | Huntr (metriche), Teal | Board «Risultati» nel vecchio mockup; nel prototipo no | M | P2 |
| Casella unica «Da sistemare» | Errori capiti e risolti in 1 clic | Linear (inbox), VS Code (Problemi) | Errori sparsi; ricerca-ux propone raggruppamento | M | P1 |
| Annuncio ancora aperto prima di candidarsi | Niente lettere per posti già chiusi | AIHawk `liveness.py` (MIT) | Idea aperta nel quaderno; §7.3 controllo link | S | P2 |
| Bozze dei solleciti nella cartella Bozze della posta | Invio dal proprio programma, senza copiare | Gmail «bozze» | Idea aperta nel quaderno | S | P2 |
| Pulsante «Aggiungi al calendario» (.ics) su colloqui e scadenze | Promemoria anche fuori dall'app | Tutti i tracker | .ics citato in Collegamenti; pulsante no | S | P2 |
| Concorsi InPA completi (scadenza, requisiti, SPID) | Non perdere i bandi | inPA.gov.it | Fonte InPA sì; vista no | M | P2 |
| Collocamento mirato (L. 68/99): elenchi, quote, annunci riservati | Accesso ai posti riservati | Siti regionali del collocamento mirato | Filtro sì (dato solo sul PC); percorso no | M | P2 |
| GOL e Garanzia Giovani: idoneità per età e stato, cosa chiedere al CPI | Corsi e bonus gratuiti | ANPAL, Regioni | GOL linkato in Obblighi; Garanzia Giovani no | S | P2 |
| Agenzie per il lavoro: a quali hai dato il CV, filiali vicine, doppioni | Evitare la doppia candidatura agenzia + azienda | Nessuno | Filtro «Anche agenzie» sì | M | P2 |
| Revisione del profilo LinkedIn | Farsi trovare dai selezionatori | Jobscan, Careerflow | Ruolo «Revisione di LinkedIn» sì; UI no | S | P3 |
| Rete di contatti: chi conosci nelle aziende, ultimo contatto | Il passaparola conta molto nella logistica | Careerflow (networking tracker) | Pagina Contatti sì (solo aziende) | M | P3 |
| Obiettivo settimanale gentile (es. 5 candidature) e pausa | Ritmo sostenibile, meno ansia | Careerflow (goal tracking), Teal | No | S | P3 |
| Backup cifrato fuori dal PC (chiavetta o cloud cifrato) con promemoria | Non perdere mesi di lavoro | Tutti i gestori di password | Backup su disco locale sì | M | P2 |
| Modalità semplice con glossario (ATS, RAL, CCNL, DID) | Utilizzabile da chi non è esperto | Nessuno nel settore | Assistente sì | S | P2 |
| Costo di ogni azione AI accanto all'azione | Sapere se un CV costa 0,01 € o 0,30 € | Nessuno | Stima per ricerca sì | S | P3 |

## 4. Rischi

### Privacy
- La pagina Sicurezza descrive una regola sui documenti d'identità che non vale più (#36). Il rischio è la fiducia:
  l'utente crede che non partano mai, invece partono con un clic.
- I nomi dei datori di lavoro, le date e i luoghi del CV vanno al cloud in chiaro. Insieme possono identificare
  una persona anche senza nome. Si propone di sostituire anche aziende piccole e date precise, oppure di dirlo
  nella tabella «Cosa esce dal PC».
- Con la registrazione aperta chiunque nella rete di casa usa le chiavi AI (#38).
- Il backup sta su `D:\` dello stesso PC: un furto o un guasto porta via tutto. La password del backup «su carta»
  va bene, ma serve una copia fuori dal PC.
- Categorie protette: dato sensibile (art. 9 GDPR). Il prototipo lo tiene sul PC, bene; va tenuto fuori anche da
  CV, lettere e riepiloghi per email, salvo scelta esplicita.

### Legalità
- JobSpy per Indeed: Collegamenti dice «i termini di Indeed vietano la lettura automatica: l'hai accettato tu». Il
  rischio legale resta all'utente. Si propone: spento di predefinito, avviso chiaro, Adzuna e Jooble (API ufficiali)
  prima.
- LinkedIn: l'invio automatico è già escluso. Va escluso anche lo scraping del profilo con l'account dell'utente.
- Candidature spontanee in massa (#48): le email alle aziende sono ammesse se mirate. Decine al giorno possono
  finire in spam e far mettere in blacklist il dominio di posta dell'utente.
- Banner dei cookie scelto da SearchJob durante l'apprendimento: va bene «solo necessari», mai «accetta tutti».
- InfoJobs Italia è chiusa (#49): portali citati che non esistono più.

### Reputazione verso i datori di lavoro
- Fatti sbagliati in CV o lettere (#17, #18, #43): è il danno peggiore, perché il selezionatore lo scopre al
  colloquio.
- CV a due colonne inviato a un ATS (#16): la candidatura viene scartata senza che nessuno la legga.
- Doppia candidatura allo stesso posto tramite agenzia e azienda: alcune agenzie la considerano una scorrettezza.
- Solleciti troppo presto (#51), lettere spontanee ripetute alla stessa azienda, esperimenti A/B fatti sui
  selezionatori (#47).
- Modalità «Automatica» (spec §8.4): un errore si moltiplica su molti invii. Si propone un tetto di 3 invii al
  giorno e un riepilogo serale da approvare.

## 5. Ordine consigliato di intervento

1. **Correzioni da fare subito nel prototipo, tutte di costo S:** #13, #15, #23, #36, #37, #49, #7, #8, #44 e #34.
   Sono numeri, testi e regole sbagliate che oggi falsano il giudizio dell'utente.
2. **Fedeltà dei fatti:** #6, #17, #18, #19 e #43. È la regola non negoziabile del progetto e il rischio
   principale per la reputazione.
3. **I due compiti bloccati:** #33 («Aggiungi un sito», costo S) e #20 (assistente ai moduli ATS: nel prototipo
   come schermata, poi spec e piano).
4. **Vicino a casa:** #11 (indirizzo), #9 (filtri veri), #10 (mappa) e #12 (righe più ricche).
5. **CV per inviare e CV per stampare:** #16 e #21 (anteprima prima dell'invio), #22 («L'ho inviata»).
6. **Primo avvio:** #1, #3 e #4. Dopo il primo avvio rifare il compito 1 e misurarlo di nuovo: obiettivo meno di
   10 minuti, come nello spec §1.
7. **Colloquio e offerta:** #24, #25, #26 e #27, con il netto dal lordo.
8. **Riprendere dopo una pausa:** #40 («Dall'ultima volta»), #41 (Risultati), #42 («Da sistemare»).
9. **Pulizia per chi non è esperto:** #29, #28, #30, #31, #35, #46, #45 e #32.
10. **Funzioni P2 e P3** dalla tabella, dopo una nuova prova dei 12 compiti.

Prima dello spec del riordino si dovrebbe chiedere all'utente un sì o un no su tre punti: l'assistente ATS
(costo L), il confronto delle offerte (costo L) e la mappa nel layout.

## Fonti

- [Teal vs Huntr (Teal)](https://www.tealhq.com/post/teal-vs-huntr); [Teal vs Huntr 2026 (CloudColleague)](https://cloudcolleague.com/blogs/job-hunting/teal-vs-huntr/)
- [Simplify Copilot, autofill](https://simplify.jobs/autofill); [Simplify Copilot](https://simplify.jobs/copilot)
- [Careerflow Networking Tracker](https://www.careerflow.ai/networking-tracker); [Careerflow, estensione](https://help.careerflow.ai/en/articles/9954835-browser-extension-features-overview)
- [Jobscan vs Kickresume](https://jobscan.co/blog/jobscan-vs-kickresume/)
- [InfoJobs Italia chiude (il Fatto Quotidiano, 12/11/2025)](https://www.ilfattoquotidiano.it/2025/11/12/infojobs-chiusura-italia-lavoro-notizie/8190997/); [money.it](https://www.money.it/chiude-la-famosa-piattaforma-per-la-ricerca-di-lavoro-in-italia-offerte-sempre-piu-scarse-e-deludenti)
- [Calcolo stipendio netto 2026 (PMI.it)](https://www.pmi.it/servizi/292472/calcolo-stipendio-netto.html); [fiscomania](https://fiscomania.com/calcolo-stipendio-netto/)
- [Truffa WhatsApp sulle offerte di lavoro (AGI)](https://www.agi.it/cronaca/news/2025-02-01/truffa-via-whatsapp-29825440/); [il Fatto Quotidiano, 21/03/2025](https://www.ilfattoquotidiano.it/2025/03/21/abbiamo-ricevuto-il-tuo-curriculum-vogliamo-parlare-di-lavoro-attenzione-alla-nuova-truffa-telefonica-che-promette-lavoro-e-svuota-il-conto/7923064/); [Randstad: riconoscere le truffe](https://www.randstad.it/come-trovare-lavoro/sicurezza-nella-ricerca-di-lavoro-riconoscere-le-truffe/)
