# Finestra del collaudo — spec (05/12/2026)

Stato: **approvata dal capo il 05/12/2026** con una correzione: grafica, colori, caratteri e componenti uguali al
prototipo del capo (sezione «Grafica»). Carlo, 05/12/2026: sì al registro condiviso in `SearchJob-collaudo\registro`
e a una colonna per server (punti 2–3); sì alla pagina di claude.ai con soli esiti e PR (punto 5). Mockup: https://claude.ai/artifact/DWbVAeZRfGk4JxaKTueoR8
(sorgente `2026-12-05-finestra-collaudo-mockup.html`).
Confrontata con `main` (f7dda977). Riuso: `docs/riuso/2026-12-05-ricerca-finestra-collaudo.md`. Errori del blocco:
`docs/ottimizzazione/errori-finestra-collaudo.md`.

## Scopo
Una finestra di SearchJob, piccola e a parte come il Monitor, dove si legge e si segna il collaudo: che cosa provare,
come, che cosa deve succedere, com'è andata per Carlo e per il capo, con le prove (screenshot, ora, righe del
Monitor) e la storia dei difetti fino alla seconda prova. Sostituisce, per l'uso sul PC, la checklist di claude.ai
(https://claude.ai/artifact/NJU4HnSsNbcwPnmF8jmXVX), che resta come vista pubblica senza dati personali.

Deve essere pronta prima della fase B del collaudo (`docs/superpowers/plans/2026-12-05-collaudo-carlo.md`) e
servire ai collaudi futuri: a ogni versione un giro nuovo sulla checklist aggiornata, con lo storico dei giri.

**Non è:** un gestore di test generico (niente utenti, permessi, piani multipli, esportazioni a strumenti esterni),
né un posto dove si scrivono o cambiano le voci (le voci si cambiano nel repo, con una PR), né un esecutore di prove
automatiche.

## Scelte del capo (05/12/2026)
- Finestra piccola a parte, come il Monitor, solo per l'amministratore; riusa la finestra del Monitor e il suo
  meccanismo dal vivo (`docs/superpowers/specs/2026-12-05-monitor-design.md`).
- Due colonne di esito per voce, «Carlo» e «Capo»: tutti e due spuntano, ognuno nel suo collaudo.
- Per ogni voce: screenshot veri (solo sul PC); passi e risultato atteso; difetto, PR che lo corregge e seconda prova;
  ora della prova e righe del Monitor di quel momento; avanzamento per gruppo, filtri, ricerca; lettura umana ordinata.
- Resta per i collaudi futuri, con lo storico dei giri.

## Proposte da decidere (Carlo)
Ogni punto ha la scelta consigliata; le alternative sono in «Approcci considerati».
1. **Dove sta la verità.** Voci in `docs/collaudo/voci.json` (versionato). Esiti, screenshot e note nel registro
   `<cartella dati>/collaudo/`, mai nel repo. Consigliato.
2. **Un registro solo per le due colonne, fuori da `data/`.** Carlo prova sulla copia (`SearchJob-collaudo\dati`,
   porta 8010), il capo sulla sua installazione (`data/`, porta 8000): due cartelle dati. Il registro si sceglie con
   `SEARCHJOB_COLLAUDO_DIR`; per questo collaudo tutti e due gli avvii lo puntano su
   `C:\Users\volob\Desktop\SearchJob-collaudo\registro`, così la finestra del capo vede le due colonne e `data/` del
   capo resta intatta (piano del collaudo, «Ambiente della copia separata»). Senza variabile vale
   `<cartella dati>/collaudo`, escluso dal backup all'avvio e dal ripristino (sotto). Consigliato.
3. **Ogni server scrive una colonna sola:** `SEARCHJOB_COLLAUDO_COLONNA` (`capo` di serie, `carlo` sulla copia). Il
   server rifiuta l'altra colonna, chiunque sia l'amministratore collegato. Consigliato.
4. **Come scrive la sessione `collaudo`.** Uno script (`scripts/collaudo.py`, sola libreria standard) che chiama
   l'API locale della copia con una chiave locale (sotto). Le righe del Monitor le prende il server, che le ha in
   memoria. Consigliato (tappa complessa: sicurezza).
5. **La pagina di claude.ai** non riceve mai testo scritto a mano: `scripts/collaudo.py pubblica` produce
   `checklist.json` con i soli campi delle voci, l'esito per colonna e i numeri di PR (schema sotto). Note, difetti,
   screenshot e righe del Monitor restano sul PC. Consigliato.
6. **Esiti possibili** (dai gestori di test, file di riuso): ok, difetto, in attesa (manca un dato o un permesso),
   bloccata (la ferma un altro difetto: si indica quale voce), saltata (per scelta, con motivo), tolta. «Fatta» vuol
   dire ok, difetto, saltata o tolta; in attesa e bloccata contano come da fare. Consigliato.

## La finestra
Circa 560×820, ridimensionabile, aperta con `window.open` dalla voce «Collaudo» (solo amministratore, sotto
«Monitor»), riaperta nella stessa finestra. Pagina `/collaudo` senza barra laterale. Due viste nella stessa finestra:
elenco e scheda della voce (Esc o «‹ Elenco» torna all'elenco nella stessa posizione).

```
┌ Collaudo SearchJob ─────────── Giro 2 · v. 3f2a91c ▾ ┐
│ Carlo ███████████░░░░░ 412/775   12 ✕  5 ⏸           │
│ Capo  ███░░░░░░░░░░░░░  98/775    3 ✕  0 ⏸           │
│ [Cerca id, pagina, elemento…        ] [Filtri · 2 ▾] │
├───────────────────────────────────────── Carlo  Capo ┤
│ ▾ G01 Avvio e accesso               63/63  20/63     │
│   ▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪           │
│   AVV-01 Avvia SearchJob.bat         ✓ ok   ✓ ok     │
│   AVV-05 Ferma SearchJob.bat  #134   ✕ dif  – fare   │
│   AVV-06 Email (login)               ✓ ok   – fare   │
│ ▸ G02 Onboarding e profilo          40/88   0/88     │
│ ▸ G09 Candidature e invii ⚑          0/52   0/52     │
└──────────────────────────────────────────────────────┘
```
- **In alto:** il giro (menu con i giri passati, in sola lettura), avanzamento per colonna con barra (voci fatte su
  totale), difetti aperti e attese. Cifre in mono tabulare. Testata compatta: con 820 px si vedono almeno 16 voci.
- **Filtri** in un menu «Filtri · N» accanto alla ricerca (si combinano, restano tra una visita e l'altra): esito,
  colonna, «Esce dal PC» (INVIO, CANC, AI cloud, rete), «cambiate dal giro precedente». Ricerca su id, pagina,
  elemento, passi e note. Conteggio «N di 775 voci». Con un filtro attivo i gruppi si aprono da soli.
- **Gruppi** nell'ordine d'uso del piano (G01…G16): intestazione con «fatte/totale» sotto le intestazioni fisse
  «Carlo» e «Capo», una fila di celle colorate (una per voce, idea della pagina di claude.ai), segno ⚑ se il gruppo
  invia o cancella.
- **Riga della voce:** id, elemento, numero della PR se c'è un difetto, due esiti (icona e parola breve) nelle
  colonne «Carlo» e «Capo». Mai solo colore.
- **Tastiera:** ↑↓ tra le voci, Invio apre la scheda, `/` va alla ricerca; nella scheda `Alt+→`/`Alt+←` voce
  vicina.

### Scheda della voce
```
┌ ‹ Elenco                     AVV-05  ·  G01  ‹ › ┐
│ Ferma SearchJob.bat                               │
│ cartella del programma · script · esce: no        │
│ PASSI                                             │
│ 1. Avvia SearchJob e apri il Pannello             │
│ 2. Doppio clic su «Ferma SearchJob.bat»           │
│ ATTESO  Il server si ferma; la pagina non risponde│
│ Difetti noti: stallo del server su Windows        │
├────────────── Carlo ───────┬──────── Capo ────────┤
│ ✕ Difetto · prova 1        │ – Da fare            │
│ 05 dic, 14:32 (2 min)      │ [Inizia prova]       │
│ «Il processo resta vivo»   │                      │
│ Grave · app · PR #134 unita│                      │
│ [▣ ▣ 2 screenshot]         │                      │
├────────────────────────────┴──────────────────────┤
│ MONITOR (prova 1 di Carlo) · 7 righe              │
│ 14:31  Lavoro: Ferma server     ✕ errore · 30 s   │
├───────────────────────────────────────────────────┤
│ STORIA  prova 1 · Carlo · ✕ · 05 dic 14:32        │
└───────────────────────────────────────────────────┘
```
Mentre il capo segna una prova la colonna «Capo» prende tutta la larghezza e quella di Carlo si riduce a una riga
(esito e PR). Le righe del Monitor stanno a tutta larghezza sotto le colonne, per la prova scelta.
- Testata: id, gruppo, frecce per la voce vicina (rispettano i filtri), elemento, pagina, tipo, «esce dal PC» con
  badge rosso per INVIO e CANC.
- **Passi** numerati e **Atteso**, più i difetti noti collegati alla voce (dal file delle voci).
- **Due colonne**, Carlo e Capo. Ogni server scrive una colonna sola (`SEARCHJOB_COLLAUDO_COLONNA`): l'installazione
  del capo la colonna «Capo», la copia la colonna «Carlo» (dallo script). L'altra colonna è in sola lettura. Ogni
  colonna mostra l'ultima prova: esito, ora e durata, nota, difetto (gravità, causa, titolo, PR con stato
  aperta/unita), screenshot.
- **Segnare una prova (capo):** «Inizia prova» fissa l'ora d'inizio; poi Ok, Difetto, In attesa, Bloccata (da quale
  voce), Saltata (motivo), con nota facoltativa. Difetto apre gravità (Banale, Medio, Grave, Critico, come
  `errori.md`), causa (app, prova, ambiente), titolo, PR facoltativa. Screenshot con Ctrl+V (Win+Maiusc+S),
  trascinandoli o scegliendo il file (aggancio nostro su `ClipboardEvent`, circa 25 righe); in anteprima prima di
  salvare, si possono togliere. Nessun campo obbligatorio: un esito senza nota, ora o screenshot è valido (senza
  «Inizia prova», o se il server si è riavviato nel frattempo, l'inizio è l'ora del salvataggio meno 2 minuti,
  segnato «stimato», e le righe del Monitor «parziali»).
- **Seconda prova:** dopo un difetto il pulsante diventa «Riprova (dopo PR #134)»: la prova nuova si aggiunge, la
  vecchia resta nella storia. Un esito non si cancella mai; si corregge con una prova nuova (motivo «correzione»).
- **Storia:** tutte le prove della voce nel giro, per tutte e due le colonne, la più recente in alto; i giri passati
  dalla voce in sola lettura.
- **Screenshot:** miniature; un clic apre la vista grande nella finestra (frecce, Esc). **Righe del Monitor:** le
  voci del Monitor tra inizio e fine della prova, con le stesse righe e frasi della finestra del Monitor
  (componenti riusati), in sola lettura.

### Dal vivo
Quando lo script di Carlo segna un esito, la finestra del capo lo mostra entro 2 secondi senza ricaricare: stesso
meccanismo del Monitor (SSE con `fastapi.sse`, lettura con il client generato che manda il token, ricollegamento con
`Last-Event-ID`, chiusura del flusso dopo 25 s). Il flusso legge `esiti.jsonl` del giro corrente su disco (scritto
anche da un altro processo), non il buffer del Monitor: id dell'evento `<giro>:<posizione in byte>`; si mandano solo
righe che finiscono con un a capo; giro cambiato o posizione oltre la fine del file → evento «azzera» e stato intero.

## Dove sta la verità
### Voci: `docs/collaudo/voci.json` (repo)
Array JSON con un oggetto per riga (diff leggibili, come la checklist di oggi), ordinate per gruppo e id; campi:
`id` (stabile, mai riusato), `g`, `pagina`, `elemento`, `tipo`, `passi` (lista), `atteso`, `esterno` (no, AI, AI-cloud,
rete, INVIO, CANC), `api`, `noti` (difetti noti, testo breve; nella migrazione vuoto tranne le voci della riga
«Difetti noti aperti» del piano del collaudo), `tolta` (vero se la funzione non c'è più: l'id resta).
Nomi dei gruppi in `docs/collaudo/gruppi.json` (id, nome, ordine, dati necessari, irreversibile). Niente `stato` né
`nota`: gli esiti non stanno nel repo. Un test di contratto controlla schema, id unici, gruppi esistenti, nessun
dato personale ovvio (email, numeri lunghi). Migrazione una tantum da
`docs/superpowers/plans/2026-12-05-collaudo-carlo-checklist.json` (`prova` → `passi[0]`); da lì l'inventario
(`scripts/collaudo_inventario.py`) legge il file nuovo. B0 del piano del collaudo scrive i passi dettagliati qui.

### Registro: `<SEARCHJOB_COLLAUDO_DIR>` (di serie `<cartella dati>/collaudo/`, mai nel repo)
Con il registro dentro `data/`: `collaudo` si aggiunge a `SKIP_IN_BACKUP` (`scripts/setup_env.py`, backup a ogni
avvio, che con un file scritto durante la copia farebbe fallire l'avvio) e alle esclusioni di `Restore-Data`
(`scripts/windows/aggiorna.ps1`, che altrimenti cancellerebbe gli esiti); al suo posto `collaudo.py copia` fa uno
zip del giro in `<registro>/copie/`, a mano o alla chiusura del giro. Test per tutte e due le esclusioni.
```
giri/<n>-<aaaammgg>/giro.json        versione (commit), data, hash di voci.json, nota del giro
giri/<n>-<aaaammgg>/voci.json        copia delle voci all'apertura del giro (il giro resta leggibile)
giri/<n>-<aaaammgg>/esiti.jsonl      una riga per prova, solo in aggiunta
giri/<n>-<aaaammgg>/screenshot/<id>/<prova>-<k>.webp
giri/<n>-<aaaammgg>/monitor/<id>/<prova>.json
```
- **Riga di `esiti.jsonl`** (modello Pydantic, `extra="forbid"`): `voce`, `colonna` (carlo, capo), `prova` (numero),
  `esito` (ok, difetto, attesa, tolta), `inizio`, `fine`, `inizio_stimato`, `nota`, `difetto` (`gravita`, `titolo`,
  `pr`, `causa`), `bloccata_da`, `dopo_pr`, `screenshot` (nomi), `motivo` (prova, riprova, correzione). Stato di una
  voce = ultima riga per (voce, colonna).
- **Blocco:** file `<registro>/.lock` a parte, scritto con la sola libreria standard (`msvcrt.locking` su Windows,
  `fcntl.flock` su Linux, attesa massima 5 s poi errore 503 «registro occupato»); niente dipendenze nuove. Le letture
  non prendono il blocco. Dentro il blocco: legge l'ultima prova della voce, aggiunge la riga intera, `fsync`. Stesso
  blocco per aprire un giro (numero = massimo + 1). Righe rotte in coda si saltano; l'avviso nel log dice solo giro,
  numero di riga e lunghezza, mai il contenuto.
- **Giro corrente** = quello col numero più alto. Elenco ed esiti si controllano contro `giri/<n>/voci.json`, non
  contro il repo (i due server possono essere su versioni diverse): un id fuori dal giro → 422.
- **Giro nuovo:** dalla finestra («Nuovo giro», con conferma) o dallo script; copia `voci.json` del repo di quel
  server e la versione. Voci nuove compaiono «da fare», voci tolte in grigio; filtro «cambiate dal giro precedente».
- **Screenshot:** PNG, JPEG o WebP fino a 10 MB; il server li ricodifica tutti con Pillow (già dipendenza) in WebP,
  1600 px di lato al massimo, senza metadati; un file che non si decodifica → 415. Serviti solo all'amministratore,
  con `image/webp` e `nosniff`; nomi generati dal server (mai quelli del file caricato), percorsi controllati dentro
  il registro. Restano sul PC.
- **Righe del Monitor:** alla fine della prova il server copia dal buffer del Monitor le voci tra `inizio − 30 s` e
  `fine` (al massimo 300). Sono già senza dati personali per costruzione (spec del Monitor). Se il buffer non arriva
  così indietro, la scheda lo dice («righe parziali»). Il Monitor del server che riceve l'esito: per Carlo la copia,
  per il capo la sua installazione.

## Come scrive la sessione `collaudo`
`scripts/collaudo.py` (sola libreria standard, `py -3 -I`), contro la copia sulla porta 8010:
- `inizia AVV-05` — segna l'inizio (il server tiene l'ora, nessun file);
- `esito AVV-05 ok|difetto|attesa [--nota …] [--gravita … --titolo … --pr 134] [--screenshot a.png …] [--dopo-pr 134]`;
- `stato [--gruppo G01] [--difetti]` — riepilogo breve per la regia: solo id, esito, conteggi e numeri di PR, mai
  note né titoli (la regia è una sessione AI cloud; il capo può scrivere dati personali nelle note);
- `giro-nuovo`, `copia`, `pubblica <cartella>` — giro nuovo; zip del giro; `checklist.json` e `meta.json` per la
  pagina di claude.ai.

Gli screenshot della colonna «Carlo» li produce la sessione stessa (Playwright), quindi li ha già visti; quelli del
capo non le arrivano mai (lo script non ha un comando per scaricarli).

**Chiave locale:** la scrive solo il server della colonna «carlo», all'avvio, in `<registro>/.chiave-carlo` (file
temporaneo + `os.replace`; il server del capo non la tocca, così un suo riavvio non la invalida). Lo script la
legge e la manda in un'intestazione; il server la confronta con `hmac.compare_digest` e la accetta solo se la
richiesta viene da 127.0.0.1 (anche con l'accesso dalla rete acceso) e solo su: `GET /collaudo/voci`,
`GET /collaudo/stato`, `POST /collaudo/inizio`, `POST /collaudo/esiti`, `POST /collaudo/screenshot`,
`POST /collaudo/giri`. Mai stampata, mai nel repo né negli esiti. Niente DPAPI: chi legge il file legge già
database e cassaforte della copia, la chiave non apre nulla di più. Alternativa scartata: la sessione segna dalla
finestra nel browser (lento e caro in token).

## Come è fatto
- **Modulo `backend/searchjob/collaudo/`**, interfaccia piccola: `items()`, `rounds()`, `open_round()`,
  `record(esito)`, `state(round)`, `history(voce)`, `save_shot(...)`, `tail(offset)`. Legge le voci dal repo e scrive
  solo nel registro. Importa `core` e `monitor.since` (lettura del buffer); niente database, niente migrazioni.
- **Rotte** (amministratore, più la chiave locale per la colonna «carlo»): `GET /collaudo/voci`, `GET /collaudo/giri`,
  `POST /collaudo/giri`, `GET /collaudo/stato`, `POST /collaudo/esiti`, `POST /collaudo/inizio`, `POST
  /collaudo/screenshot`, `GET /collaudo/screenshot/{…}`, `GET /collaudo/stream` (SSE).
- **Frontend:** `routes/collaudo.tsx` (stesso controllo di `routes/monitor.tsx`), `components/Collaudo/`; voce di menu
  con `popup` come il Monitor (`Sidebar/AppSidebar.tsx`); il lettore SSE di `Monitor/useMonitorStream.ts` diventa un
  aggancio comune (stesso comportamento, test del Monitor invariati); righe del Monitor con `Monitor/EventList`.
  Componenti shadcn già presenti (accordion, badge, progress, tabs, dialog, toggle-group).

## Grafica
Fonte (decisione del capo, 05/12/2026): l'artefatto «Prototipo SearchJob»
https://claude.ai/artifact/VFBbFEvLRQHKoyS6Z7nXcm, dalla sessione «Ridisegno grafico» del capo (PR #96), non la
guida di stile di oggi. Grafica, colori, caratteri e componenti della finestra sono quelli del prototipo; il mockup
li segue.
- **Token:** su `main` non ci sono ancora (in `frontend/src/index.css` c'è «Grafite e ambra»). Le variabili del
  prototipo (variante F) si scrivono una volta sola in `components/Collaudo/tema.css`, con gli stessi nomi, limitate
  alla finestra (`.collaudo { … }`): `--bg #141518`, superfici `--s1…--s4` `#191A1D/#1F2023/#25272A/#2A2C2F`, bordi
  `--line #2A2C2F`, `--line2 #35373A`, `--edge #303235`, `--field #737477`, `--zx #9C9EA2`, testo `--tx #EFF0F3`,
  `--tx2 #C9CBCD`, `--tx3 #B8B9BB`, `--txd #8B8C8F`, esiti `--ok #7BCBA1`, `--wa #E6C873`, `--er #EB817F`,
  `--info #8FBEE0` (con le tinte `-s`), `--acc #F67E42` (solo riferimenti su una scala: qui non serve). Quando #96
  porta i token nel repo, `tema.css` li richiama invece di ridefinirli: un cambio in un file.
- **Componenti:** pulsante primario bianco (`--tx`, testo `--bg`); badge e chip a pillola con bordo `--line2` e
  pallino colorato; selezione con fondo `--s4` e barra a sinistra di 2 px; focus anello `--tx` 2 px; raggi: pillola
  per badge, 6 px campi, 7 px pulsanti, 10 px riquadri, 14 px finestre; scala 12·13·14·15·20·26.
- **Caratteri:** Inter per testo e numeri (cifre tabulari), Geist Mono solo per id e codici. Non sono nel bundle e la
  regola vieta le CDN: la finestra usa `--sans: 'Inter', 'Segoe UI', system-ui` e `--mono: 'Geist Mono',
  'Cascadia Mono', ui-monospace`; i caratteri veri arrivano con #96 (file OFL del prototipo). Copiarli prima in
  `frontend/src/assets/fonts/` toccherebbe il lavoro di #96: lo decide Carlo.

## Approcci considerati
1. **Voci nel repo, esiti nel registro su file, API + script con chiave locale (scelto):** le voci hanno storia e
   revisione nel repo; esiti e prove restano sul PC; due processi scrivono senza database; righe del Monitor prese
   da chi le ha in memoria.
2. **Tabelle nel database dell'app:** query comode, ma servono migrazioni, i dati del collaudo si mescolano a quelli
   dell'utente e le due installazioni hanno due database: la finestra del capo non vedrebbe Carlo. Scartato.
3. **Solo file, scritti dallo script senza server:** semplice, ma senza le righe del Monitor (stanno nella memoria
   del server) e senza controllo del formato al centro. Scartato.
4. **Pagina di claude.ai con salvataggio:** i dati uscirebbero dal PC. Scartato (scelta del capo: solo sul PC).

Riuso (dettagli e licenze nel file di riuso): idea del modello piano/caso/giro/esecuzione con storico e difetto
collegato all'esecuzione dai gestori di test (Kiwi TCMS e TestLink, GPL-2.0: solo idea riscritta, (b)); esiti
«bloccata» e «saltata» da Squash TM e TestLink, causa del difetto da ReportPortal e id stabile come chiave dello
storico da Allure (Apache-2.0, idee); celle colorate e filtri
dalla pagina di claude.ai (nostra); finestra, SSE, righe e frasi dal Monitor (nostro).

Vale la pena: sì per il collaudo di Carlo e del capo e per i giri futuri; costo stimato quattro tappe.

## Dati personali
Note, titoli dei difetti e screenshot del registro possono contenerne (screenshot veri). Ogni percorso:

| Dato | Percorso | Controllo | Test |
|---|---|---|---|
| Note, titoli, screenshot | finestra → `POST /collaudo/*` → registro | solo amministratore o chiave locale, colonna del server | 401/403, colonna sbagliata 403 |
| Tutto il registro | backup all'avvio, `Restore-Data` | registro fuori da `data/`, o `collaudo` escluso da tutti e due | esclusioni presenti |
| Righe rotte | `server.log` | avviso con soli giro, riga, lunghezza | stringa-spia assente dal log |
| Esiti | `collaudo.py stato` → sessione AI | solo id, esito, conteggi, PR | stringa-spia assente dall'output |
| Esiti | `pubblica` → claude.ai | schema chiuso sotto | stringa-spia assente dal file |
| Screenshot del capo | sessione AI | nessun comando li scarica | — |
| Righe del Monitor | registro | già senza dati personali (spec del Monitor) | — |

Nessun testo del registro va al Monitor né a un provider AI. Voci nel repo: nessun dato personale (test di contratto).

**Schema di `pubblica`:** la `checklist.json` di oggi (id, g, pagina, elemento, tipo, prova = primo passo, atteso,
esterno, api) con `stato` = esito di Carlo (stessi valori di oggi), più `capo` (esito del capo) e `pr` (numeri);
`nota` sempre vuota. La pagina di claude.ai si aggiorna in F4 per mostrare la colonna `capo`.

## Prove
- Contratto di `voci.json` e `gruppi.json`; migrazione dalla checklist (775 voci, id uguali).
- Registro: scrittura concorrente da due processi, righe rotte, stato = ultima riga, storia, giro nuovo con voci
  cambiate; nessun campo obbligatorio.
- Rotte: 401/403 senza amministratore; chiave sbagliata, da fuori 127.0.0.1 o per la colonna «capo» rifiutata;
  screenshot con estensione finta rifiutato; percorsi con `..` rifiutati.
- Righe del Monitor: copiate nell'intervallo giusto, «parziali» quando il buffer è più corto.
- `pubblica`: stringhe-spia in note e titoli non compaiono nel file esportato.
- E2E: apertura dalla voce di menu, filtri e ricerca, scheda, esito con screenshot incollato, aggiornamento dal vivo
  da uno script, giro nuovo.
- Blocco: numero di prova e giro nuovo senza doppioni con due processi; registro occupato → 503.
- Esclusioni dal backup all'avvio e da `Restore-Data`; screenshot ricodificati senza metadati, file non immagine → 415.
- Prova reale su Windows: due server (8000 colonna capo, 8010 colonna carlo) sullo stesso registro.

## Tappe (proposta per il piano)
1. **F1** — voci nel repo, migrazione, inventario sul file nuovo, test di contratto.
2. **F2** — modulo `collaudo`, registro con blocco, rotte, colonna del server, chiave locale, screenshot, righe del
   Monitor, flusso, esclusioni dal backup (complessa: sicurezza e concorrenza).
3. **F3** — finestra: elenco, filtri, scheda, esiti del capo, screenshot, dal vivo, voce di menu, E2E.
4. **F4** — `scripts/collaudo.py` (`stato`, `copia`, `pubblica`), pagina di claude.ai con la colonna del capo,
   variabili negli avvii della copia e del capo, prova reale a due server, piano del collaudo aggiornato.
F1 e F2 su file disgiunti in parallelo; F3 dopo F2; F4 dopo F2 (in parallelo a F3).
