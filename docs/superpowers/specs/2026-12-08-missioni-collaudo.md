# Missioni del collaudo — spec (08/12/2026)

Stato: **spec approvata dal capo l'08/12/2026**, con le due scelte qui sotto. Anteprima approvata lo stesso giorno (https://claude.ai/artifact/QqNQXBD6VnZmzL6dgwxZ4V, versione 4,
sorgente `2026-12-08-missioni-collaudo-mockup.html`). Grafica e disposizione sono quelle del mockup, salvo i
«Requisiti obbligatori». Estende `2026-12-05-finestra-collaudo-design.md` (qui «spec madre»). Riuso:
`docs/riuso/2026-12-08-ricerca-missioni-collaudo.md`.

**Scelte confermate dal capo l'08/12/2026, come consigliate.**
1. **PR unita su GitHub ma non ancora nel codice che gira.** Il difetto diventa «da riprovare» con il badge «Carlo aggiorna, poi riavvia» («Aggiornato: riavvia» se la PR è già nell'`HEAD` della cartella ma non in quello di avvio) e la missione va a «Tocca a Carlo»; «Riprova» resta spento finché la PR non è `qui` (sezione Git).
2. **Passi e verdetto di Carlo.** Si fanno a turno sulla 8010, come dice la guida, dalla stessa cartella del programma (decisione di regia): Carlo li segna quando è acceso il suo server (sezione «Un server alla volta»). Scartata l'alternativa di un server di Carlo sulla 8011 acceso insieme: si vedrebbe tutto dal vivo, ma con due server in memoria e la guida da cambiare.

**Esito sbagliato:** si salva subito; si corregge con una prova nuova (`motivo` `correzione`, schemas.py:68). Niente «Annulla» a tempo: l'invio ritardato creava casi (finestra chiusa, cambio di passo, orologi) senza valore.

## Scopo
Una **missione** è uno scenario d'uso vero che mette in fila più voci di `voci.json`: descrizione, risposta attesa
finale, avanzamento e chi la fa (capo, Carlo o tutti e due). Il capo segue la guida dentro la finestra del collaudo,
senza il documento di fianco. Non è un editor: le missioni si scrivono nel repo.

**Vale la pena:** sì, per uso personale (8 missioni, 51 passi senza saltare tra guida, ricerca e scheda). Per
guadagno no: Kiwi TCMS, TestLink, Qase e Gitoza hanno già scenari, run e assegnatari.

## Scelte
**Del capo (08/12):** significato di missione (sopra); tutto dal vivo (esiti, avanzamento, difetti e PR, voci e
missioni nuove appena entrano nel repo) senza riavviare né ricaricare; anteprima e poi spec.

**Di Carlo (08/12):** verdetto finale uno per tester («È andata così» / «No»); voci e missioni nuove entrano nel giro
aperto quando cambiano i file nella cartella del programma, nessun pull automatico; avviso «ci sono novità su
GitHub» (senza rete niente avviso e nessun errore), il pull lo fa Carlo; «PR unita» letta dal git locale e il difetto
diventa «da riprovare»; la finestra si apre su «Missioni», con «Tutte le voci» accanto; elenco largo 560, missione
aperta ~960 (passi a sinistra, passo di turno a destra); con la finestra sotto 880 px i passi vanno a fisarmonica.

## Contratto: `docs/collaudo/missioni.json`, generato dalla guida
`scripts/collaudo_missioni.py` (sola libreria standard) legge `docs/prove/collaudo-capo.md` e scrive il json, che si
committa. **Il testo si scrive solo nel markdown; il server legge solo json**, come `voci.json`.

Perché: guida leggibile, un solo posto da correggere, schema chiuso senza parser a runtime. Scartati: json o yaml a
mano (testo doppio), markdown letto dal server (un refuso rompe la finestra), generazione all'avvio (niente diff).

**Id stabili.** Oggi il titolo è `## Missione N — Titolo` e `N` è la posizione: riordinando cambierebbe, e i verdetti
finirebbero su un'altra missione. Ogni missione riceve la riga `**Id:** M01` (oggi M01…M08), che non segue la
posizione. In testa alla guida la riga `**Id ritirati:** …` elenca gli id tolti: il generatore rifiuta un id ritirato,
così «mai riusato» si controlla. L'ordine mostrato è quello del file. Il passo è identificato da (missione, voce): una
voce compare al massimo una volta per missione. M06 («Ripeti i passi per ognuno», collaudo-capo.md:471) cambia testo:
«segna ogni passo una volta, dopo i tre datori; difetto se uno fallisce, con il datore nella nota». In T1 il paragrafo
«Per chiudere» (collaudo-capo.md:604) si sposta a mano nella riga `**Descrizione:**` di M08: il generatore non ha eccezioni.

**Chi segna il passo.** `**Chi la fa:**` della missione dice chi dà il verdetto. Ogni passo lo segna il capo, anche
nelle missioni «capo e Carlo»; la riga facoltativa `- **Chi:** carlo` lo assegna a Carlo, solo se Carlo è nel `chi`
della missione e il passo non ha `rischio` (Carlo non invia e non cancella mai). Oggi nessun passo la usa.

| Campo | Tipo | Dalla guida |
|---|---|---|
| `id` | `^M\d{2,3}$`, obbligatorio | `**Id:**` |
| `titolo` | testo | `## Missione N — …` |
| `obiettivo`, `descrizione` | testo | `**Obiettivo:**`, `**Descrizione:**` |
| `chi` | lista di `capo`, `carlo`: chi dà il verdetto | `**Chi la fa:**` |
| `atteso` | testo | `**Risposta attesa finale:**` |
| `non_si_annulla` | testo | `**Cosa non si annulla:**` |
| `chiama_carlo` | testo | `**Quando chiamare Carlo:**` |
| `passi` | lista ordinata | blocchi `### Passo k — VOCE` |
| `passi[].voce` | id di voce | titolo del passo |
| `passi[].fare`, `.atteso` | testo | «Cosa fare», «Cosa deve succedere» |
| `passi[].monitor` | testo | «Monitor» |
| `passi[].non_si_annulla` | testo | «Non si annulla» |
| `passi[].rischio` | vero/falso | calcolato: testo presente che non comincia con «Niente» |
| `passi[].fermati` | testo | «Fermati e chiama Carlo» |
| `passi[].chi` | `capo` (di serie) o `carlo` | «Chi», facoltativo |

Il file è un array. Schema chiuso (`extra="forbid"`); oltre a `id` e `voce` tutto ha un valore vuoto di serie.
Nei testi si interpretano solo grassetto e codice, mai HTML. Lo script si ferma, con riga e motivo, su: id mancante,
doppio o ritirato, riga `**Voci:**` diversa dai passi, `**Chi:** carlo` non ammesso (sopra), testo dentro una missione
che non riconosce (così nulla si perde in silenzio).

**Test di contratto** (`backend/tests/scripts/test_collaudo_missioni.py`): il json committato è byte per byte quello
generato; ogni voce citata esiste in `voci.json` e non è `tolta`; schema chiuso; nessuna email o numero lungo;
«M07: nessun passo di turno per Carlo» (nessun passo con `rischio` ha `chi: carlo`, in nessuna missione). Nelle
PR di soli documenti lo esegue già il passo «Test che leggono i documenti» (`.github/workflows/check.yml:125`).

## Esiti di un passo
Il passo usa gli esiti delle voci di oggi (ultima prova per voce e colonna): niente secondo registro dei passi.
- **Voce in più missioni** (oggi `CAND-44` in M01 e M07, con testi diversi): `POST /collaudo/esiti` accetta
  `missione` facoltativa in `CollaudoRecordIn` (routes/collaudo.py:71-72), tolta prima di `AttemptIn` come `colonna`
  (riga 214): la riga di `esiti.jsonl` non cambia. Sotto lo stesso blocco, subito dopo l'esito, si aggiunge a
  `passi.jsonl` la riga `voce`, `prova`, `missione`. `missione` deve esistere e contenere la voce con `chi` uguale alla
  colonna del server, altrimenti 422. Un passo conta solo le prove della **sua** colonna (`passi[].chi`). Per le voci
  condivise conta solo le prove collegate alla sua missione (altrimenti il controllo di M07 risulterebbe già fatto);
  per le altre ogni prova, anche da «Tutte le voci». La scheda della voce aperta da un passo (anche «Riprova» e
  «Correggi») manda sempre la `missione` del passo; aperta da «Tutte le voci» non la manda.
  Non un campo nella riga: un server vecchio la salterebbe (schemas.py:24-25, store.py:217-221), riuserebbe il numero
  di prova (store.py:279) e sovrascriverebbe il Monitor (store.py:283); il file a parte lo ignora senza perdite.
- **Da riprovare:** ultima prova `difetto`, con una PR unita (sezione Git) e `dopo_pr` diverso da quella PR. Una
  riprova che fallisce di nuovo (`dopo_pr` = quella PR) resta un difetto aperto. «In attesa» non diventa mai «da
  riprovare» (requisito 14).
- **Fatto:** ok, difetto non da riprovare, saltata, tolta. In attesa, bloccata, da riprovare e vuoto non sono fatti.
  Il motivo di una «saltata» va in `nota` (`motivo` è l'enum prova/riprova/correzione, schemas.py:16, 68).
- **Voce non presente** nel giro: testi della guida, esiti spenti, «Voce non presente in questa versione»; non conta.
- **Passo di turno** di una colonna, tra i suoi passi: il primo da riprovare con la PR `qui`, altrimenti il primo
  senza prova. Un passo da riprovare con la PR solo `github` non è di turno (scelta 1).
- L'esito si scrive al clic, come oggi (store.py:280 dà la `fine`). `POST /collaudo/inizio` riceve `se_manca` (di
  serie `false`, come oggi): con `true` un inizio già segnato per (colonna, voce) (evidence.py:23-37, tolto
  all'esito) non si sovrascrive, salvo se è più vecchio di 30 minuti. Lo mandano, sempre con `true`, la missione **aperta** per il suo passo di turno e la
  scheda aperta da un passo; mai l'elenco. Così riaperture e ricariche non accorciano il Monitor. Screenshot con
  Ctrl+V nella finestra; un clic sul passo apre la scheda completa della voce (screenshot, righe del Monitor, storia).

## Un server alla volta sulla 8010
La guida accende un solo server: capo e Carlo usano la stessa porta 8010 e lo stesso registro (collaudo-capo.md:47 e
blocco di avvio). **I due turni partono dalla stessa cartella del programma**, quella del capo (collaudo-capo.md:62-65),
con lo stesso blocco: cambia solo `SEARCHJOB_COLLAUDO_COLONNA` (`capo` o `carlo`). Così `HEAD`, novità, «PR unita» e
file del repo sono gli stessi nei due turni; le worktree di sviluppo di Carlo non accendono mai il collaudo. Il server del capo scrive solo la colonna `capo` (routes/collaudo.py:132-134) e la chiave di Carlo
vale solo sul server di Carlo (key.py:55): mentre lavora il capo, né Carlo né lo script scrivono o leggono.
- Sessione del capo: segna i suoi passi e dà il suo verdetto. Le missioni che aspettano Carlo (suoi passi, suo
  verdetto, «Carlo aggiorna, poi riavvia») stanno in «Tocca a Carlo»: è atteso, non un blocco.
- Sessione di Carlo (il capo ha spento il suo): legge lo stesso registro, segna i suoi passi e il verdetto, collega
  le PR, aggiorna `main` nella cartella del programma e riavvia. Al suo avvio il server del capo mostra tutto, con
  le PR `qui`.
- «Dal vivo» vale dentro una sessione: azioni del tester, file del repo, fetch. Fra le due colonne le
  novità arrivano all'accensione dell'altro server.

## Stati della missione
Si calcolano solo nel backend (`mission_states(r)`) e arrivano già pronti da `GET /collaudo/missioni`: nessuna copia
in TypeScript né nello script. Ogni passo si guarda nella sua colonna; i verdetti sono uno per tester in `chi` (senza
`chi` tutte e due). Un **verdetto vale** solo se è successivo all'ultima prova (`fine`) che conta per un passo della
missione (colonna del passo; per le voci condivise solo le prove collegate in `passi.jsonl`): dopo una riprova o una
correzione si richiede di nuovo. Il server accetta «È andata così» solo con tutti i passi fatti e nessun difetto aperto (422); «No» sempre. Vince la **prima** riga vera.

| # | Stato | Regola |
|---|---|---|
| 1 | Da riprovare | almeno un passo da riprovare e nessun difetto aperto |
| 2 | Fallita | un verdetto valido «No» |
| 3 | Con difetti | almeno un difetto aperto |
| 4 | Riuscita | tutti i passi fatti e tutti i verdetti validi «È andata così» |
| 5 | Manca il verdetto | tutti i passi fatti, almeno un verdetto manca o è superato |
| 6 | Ferma | almeno un in attesa o bloccata, e nessun passo vuoto per nessun tester |
| 7 | In corso | almeno una prova o un verdetto |
| 8 | Da fare | il resto (anche missione senza passi) |

**Gruppi dell'elenco** (`gruppo`, calcolato per la colonna del server; vince la prima riga vera):

| Gruppo | Regola |
|---|---|
| Riuscite / Fallite | stato Riuscita / Fallita |
| Tocca a te | la mia colonna ha un passo di turno, oppure un verdetto da dare (stato «Manca il verdetto», mio verdetto mancante o superato); sul server di Carlo anche un passo da riprovare con PR solo `github` |
| Tocca a Carlo (o «al capo») | come sopra, per l'altra colonna; sul server del capo anche un passo da riprovare con PR solo `github` (badge della scelta 1) |
| Ferme | il resto (attese, bloccate, difetti aperti senza PR unita; con un difetto aperto si può dare solo «No») |

Ordine: Tocca a te, Tocca all'altro, Ferme, Fallite, Riuscite. Lo stato è nel badge, con forma e parola; Ferma, Con
difetti e Manca il verdetto usano la stessa famiglia di badge. Sostituisce `act(m)` del mockup (mockup:766-767, 802).

## Voci e missioni nel giro aperto
**Oggi:** `open_round` copia `voci.json` nel giro (store.py:141-166); `items()` e `record()` guardano solo la copia
(store.py:186-188, 250-252), quindi una voce nuova non compare fino al giro dopo.

**Dopo** (stessa regola per voci e missioni):
- vista del giro corrente = copia del giro + `giri/<n>/aggiunte.jsonl` + file del repo, riletti
  quando cambiano (`mtime_ns` e dimensione). Per un id che il repo ha vince il repo (la missione intera, passi
  compresi); copia e aggiunte valgono per gli id che il repo non ha. «Tolta» solo con `tolta: true` (schemas.py:40);
  una missione tolta dalla guida resta nel suo giro e sparisce dal giro dopo;
- `aggiunte.jsonl` (`tipo`: `voce` | `missione`, `dati`): quando il file del repo cambia, il server aggiunge sotto il
  blocco, con `fsync` come `record` (store.py:268-293), ogni id nuovo **o diverso** dall'ultima versione registrata
  (copia o ultima riga per id, che vale); il confronto è sul contenuto, quindi riaccendere il server non aggiunge
  righe. Mai riscritture
  (`os.replace` su Windows fallisce con il file aperto): un esito su una voce nuova resta leggibile nei giri passati.
  La scrittura la fa una sola funzione, sempre con il blocco preso una volta sola: `record` la chiama dentro il suo blocco, prima del controllo della voce, e gli altri la avvolgono nel blocco (il blocco non è rientrante, lock.py:3-4);
  le letture della vista non prendono mai il blocco (lock.py:5);
- giri passati: copia + aggiunte, sola lettura; «Questo giro non aveva missioni» se né la copia né le aggiunte ne hanno;
- file del repo non valido: resta l'ultima versione buona; mai avuta: «Missioni» vuota (schermata E), voci normali;
- `_cached_items` ha una sola chiave (store.py:169-182): diventa una cache per percorso (repo e copia a turno).

## Registro: file nuovi in `giri/<n>-…/`
`CollaudoAttempt` è chiuso e descrive una prova di una voce: il resto sta a parte, solo in aggiunta, con lo stesso
`.lock`, `fsync` e gestione delle righe rotte di `esiti.jsonl` (store.py:199-221). Un server vecchio li ignora.
- `missioni.json`: copia delle missioni all'apertura (come `voci.json`); `aggiunte.jsonl` e `passi.jsonl` (sopra).
- `verdetti.jsonl`: `missione`, `colonna`, `verdetto` (`si`, `no`), `nota` (facoltativa, 2000), `quando`. Vale l'ultima
  riga per (missione, colonna). Il server scrive **solo la sua colonna** (403, come routes/collaudo.py:132-134) e
  rifiuta un tester fuori da `chi` (422).
- `pr.jsonl`: `voce`, `prova`, `pr` (numero o `null`), `quando`. Vale l'ultima riga per (voce, prova); `pr: null`
  scollega un numero sbagliato. Oggi la PR sta solo in `difetto.pr` (schemas.py:56) e Carlo non scrive la colonna del
  capo; `pr.jsonl` collega una PR a un difetto di qualunque colonna e vale al posto di `difetto.pr`. `GET /stato` e
  `/missioni` danno `difetto.pr` già corretto: `pubblica` legge `/stato` (`_prs`, scripts/collaudo.py:215-222).
  `POST /collaudo/pr`: 422 se (voce, prova) non c'è nel giro corrente o l'esito non è `difetto`, 409 sul giro
  passato; i messaggi citano solo id.

## Git: «PR unita» e novità
`collaudo/git.py`, solo comandi di lettura e `fetch`, mai pull né checkout:
- `merged_prs()` → `{N: "qui" | "github"}`: numeri dai titoli (`git log --format=%s`, al massimo 2000 commit di `HEAD`
  e di `origin/main`), con `\(#(\d+)\)$` (squash) e
  `^Merge pull request #(\d+)`. `qui` = nel commit da cui è partito il server: SHA di `HEAD` letto nel lifespan
  dell'app e tenuto in memoria (nuovo: `_version()` lo legge a ogni apertura di giro, store.py:131-138 e 148);
  `github` = solo in `origin/main` o in un `HEAD` non ancora riavviato. Tutte e due rendono il difetto «da riprovare»;
  «Riprova» è acceso solo con `qui` (scelta 1); in «Tutte le voci», con PR solo `github`, accanto a «Riprova» c'è
  l'avviso «la correzione non è ancora nel codice che gira». Senza rete vale ciò che il repo locale conosce.
- `news()`: `git rev-list --count HEAD..origin/main` → «N commit nuovi su main · li scarica Carlo».
- `git -c credential.interactive=never fetch --quiet --no-tags --no-write-fetch-head origin main` in un thread, al
  massimo ogni 5 minuti e solo con almeno un `/collaudo/stream` collegato (contatore nella rotta), con
  `GIT_TERMINAL_PROMPT=0`, `GCM_INTERACTIVE=never` e limite di 20 s. Un fallimento è silenzioso. Le worktree di Carlo
  condividono `.git`: un suo `fetch` nello stesso istante può fallire con «cannot lock ref»; è atteso e si ripete.
  Se git rifiuta `--no-write-fetch-head` (prima della 2.29, errore d'uso), si riprova senza.
- Lo stato git (SHA attuale, `unite`, `novita`) si calcola nel lifespan subito dopo `HEAD`, senza fetch (log locale
  di `HEAD` e `origin/main`); poi solo nel thread, dopo ogni fetch riuscito o fallito, e a
  `GET /collaudo/git`; `revisions()` legge l'hash in memoria, senza processi.
- Senza git o senza repo: nessun avviso, nessun errore; le PR si mostrano come «PR #N» senza stato e nulla passa da
  solo a «da riprovare» (si può sempre riprovare a mano).

## Interfaccia e rotte
Modulo `collaudo`, funzioni nuove: `missions(r)`, `mission_states(r)`, `record_verdict(column, data)`, `verdicts(r)`,
`link_pr(data)`, `pr_links(r)`, `revisions(r)`, `merged_prs()`, `news()`. `items(r)` diventa la vista unita; `record`
riceve `missione`. Schemi `CollaudoMission`, `CollaudoStep`, `CollaudoMissionState`, `CollaudoVerdictIn`,
`CollaudoVerdict`, `CollaudoPrLink`. In `CollaudoMissionState` per ogni passo e colonna `esito`, `prova`, `colonna`,
`pr`, `dopo_pr`, `gravita`; da admin anche `difetto.titolo`, con la chiave `titolo` a `None` come `_without_text`
(routes/collaudo.py:175-179). Nessun altro testo libero della prova (la nota resta nella scheda della voce).

| Rotta | Accesso | Cosa dà |
|---|---|---|
| `GET /collaudo/missioni?giro=` | admin o chiave | missioni, stato e gruppo, stato di ogni passo per colonna, passo di turno, verdetti, PR collegate (con la chiave senza la nota del verdetto) |
| `POST /collaudo/verdetti` | admin o chiave | scrive il verdetto della colonna del server |
| `POST /collaudo/pr` | admin o chiave | collega o scollega una PR a un difetto |
| `GET /collaudo/git` | admin o chiave | `unite: {N: "qui" \| "github"} o null`, `novita: N o null` |

**Flusso.** «esito» e «azzera» restano identici (id `<giro>:<byte>`). Si aggiunge l'evento `cambiato`, senza testi:
`{cosa: voci | missioni | verdetti | pr | git, versione}`, senza id proprio. `revisions(r)`: per voci e missioni
`mtime_ns` e dimensione del file del repo più dimensione di `aggiunte.jsonl`; per verdetti e pr la dimensione del
jsonl; per git un hash breve di unite e novità. Si manda a ogni collegamento e a ogni cambio. Il client rilegge
`/missioni` a ogni `esito` o `cambiato` nuovo (una richiesta alla volta); `useLiveStream` guadagna un gestore
facoltativo. Esiti, verdetti e file del repo entro 2 s; PR unite e novità al fetch successivo.

**Script** (`scripts/collaudo.py`): `verdetto M01 si|no [--nota]`, `collega-pr CV-05 303 [--prova N]` (`-` scollega; di serie l'ultima prova `difetto` della voce, se manca errore),
`esito … [--missione M07]`, `stato --missioni` (solo id, stato, conteggi, PR, letti da `/missioni`). Funzionano solo
col server di Carlo acceso (la chiave, key.py:55). `copia` include già i file nuovi; `pubblica` cambia solo nei dati
(PR da `/stato`, sopra).

## Dati personali
L'unico testo personale nuovo è la **nota del verdetto**. Nessun dato personale nuovo va a un provider AI; alla
sessione AI vanno solo id, stati e numeri di PR.

| Dato | Percorso nel codice | Controllo | Test |
|---|---|---|---|
| Nota del verdetto, scrittura | `POST /verdetti` → `record_verdict` → `verdetti.jsonl` nel registro sul PC (store.py:84-85), come `record` (store.py:264-293) | resta sul PC; i messaggi di 403/422 citano solo id | 401/403, colonna sbagliata, tester fuori `chi`; stringa-spia assente dai messaggi d'errore |
| Nota del verdetto, lettura con chiave | `GET /missioni`, `stato --missioni`, poi una sessione AI | `nota` a `None` come `_for` e `_without_text` (routes/collaudo.py:149-151, 175-179, 190-191) | stringa-spia assente con la chiave, presente da admin |
| Nota e titolo delle prove in `/missioni` | `GET /missioni` → stato del passo; oggi `_without_text` vale solo in `/stato` (routes/collaudo.py:190-192) | nota mai; gravità sì; titolo solo da admin (con la chiave `None`) | stringa-spia in nota e titolo assente con la chiave, presente da admin |
| Note in `pubblica` | scripts/collaudo.py:225-249 scrive `"nota": ""` (riga 241) e non legge le missioni; PR da `_prs` (215-222) | invariato | stringa-spia assente da `checklist.json` e `meta.json`; PR scollegata assente da `checklist.json` |
| Nota nel flusso | `esito` porta già la prova con `nota` (routes/collaudo.py:332), solo admin (`_stream_admin`, righe 307-311); `cambiato` solo `cosa` e `versione` | eventi nuovi senza testi | stringa-spia assente dagli eventi `cambiato` |
| Righe rotte dei jsonl nuovi | log come `_warn`: solo giro, riga, byte (store.py:199-205) | mai il contenuto nel `server.log` | riga rotta con stringa-spia, assente dal log |
| `copia` | zip di tutto il giro tranne la chiave (scripts/collaudo.py:202-212, filtro riga 209) in `<registro>/copie/` | contiene `verdetti.jsonl` con le note: resta sul PC come oggi gli esiti | zip con i file nuovi, sotto il registro |
| `passi.jsonl`, `pr.jsonl`, `aggiunte.jsonl` | registro | solo id, numeri, date e testi del repo; schemi chiusi | schema senza campi di testo libero |
| Note e titoli delle prove in `/stato` | `_without_text` (routes/collaudo.py:175-179), applicato alle righe 190-192 | invariato | test esistenti |
| Testi delle missioni | repo pubblico | nessun dato personale | test di contratto |
| `git fetch` | PC → GitHub | argomenti fissi, nessun dato del registro | comando costruito senza dati del registro |

## Requisiti obbligatori (dai critici; correggono il mockup)
1. Vista larga (finestra ≥ 880 px): colonne al 40–42% e 58–60% (non 340 px fissi); sotto 880 px fisarmonica.
2. Colonna destra senza grandi vuoti: a 960×820 il contenuto parte in alto e i comandi lo seguono o stanno in fondo
   senza un buco oltre un quarto dell'altezza (screenshot del passo più corto e del più lungo).
3. Difetti e PR sono un solo componente, uguale in elenco, passi, scheda e «Tutte le voci».
4. La gravità si legge come parola, mai solo colore.
5. La risposta attesa finale è ripetuta accanto ai pulsanti del verdetto, visibile senza scorrere.
6. Nessun titolo doppio: in fisarmonica il passo aperto non ripete id, elemento e numero della riga; la barra compatta
   e il titolo grande non si vedono insieme.
7. Intestazione uguale per tutte le missioni e in tutti gli stati (stessi blocchi, stesso ordine).
8. Barre e conteggi senza ambiguità: mai un «6/6» nudo; sempre la composizione («5 ok · 1 difetto»). Un passo da
   riprovare non è contato come fatto.
9. Le schermate «riuscita» e «da riprovare» sono disegnate e hanno uno screenshot.
10. Il rischio di un passo viene da `passi[].rischio`, mai da `esterno` della voce (niente «Manda un'email vera» su
    un passo che vieta l'invio).
11. Nessun campo obbligatorio: titolo del difetto, «bloccata da» e motivo si possono lasciare vuoti.
12. Registro solo in aggiunta: l'«Annulla» del mockup non c'è; un esito sbagliato si corregge con una prova nuova.
13. Prima di unire le schermate: critico visivo ≥ 9 con screenshot e testi veri più lunghi (regia.md, regole 16-17).
14. Un passo «in attesa» di una PR non diventa «da riprovare» (il mockup lo fa con `en.wait`, mockup:756, 767, 831):
    nessun campo registra la PR attesa; una correzione dell'app si segna come difetto.
15. Un passo mostra una sola cella, quella di `passi[].chi` (il mockup mette Capo e Carlo su ogni passo di M05 e M07).
    «Tuo» o «di Carlo» sui difetti solo se la missione ha passi di tutte e due le colonne; il verdetto è per tester,
    nell'intestazione.

Finestra: si apre 560×820 su «Missioni»; aprendo una missione, se `screen.availWidth` ≥ 1100, `resizeTo` a ~960 e
ritorno a 560 sull'elenco. La disposizione segue la larghezza reale della finestra (soglia 880 px, requisito 1), anche
in una scheda. «Tutte le voci» conserva ricerca, filtri e tastiera di oggi.

## Approcci e riuso
**Scelto:** passi su voci esistenti, stati nel backend. Scartati: esiti propri dei passi (due avanzamenti in
contrasto), voce di verifica al posto del verdetto (inventa voci), API di GitHub (rete e token), stati in TypeScript.
**Riuso** (idee, nessuna dipendenza): stato come il più grave dei passi (cucumber/query, MIT), casi per id (Maestro,
Apache-2.0), run che ricorda il testo (Gitoza, Apache-2.0); dal progetto registro, blocco, flusso, `progress()`, shadcn.

## Prove
- Generatore: guida vera (8 missioni, 51 passi), riordino senza cambio di id, id doppio o ritirato, `**Chi:** carlo`
  su un passo con rischio o fuori dal `chi` della missione, errori con riga; «M07: nessun passo di turno per Carlo».
- Stati e gruppi: tabella di casi in `backend/tests/collaudo/`, con precedenza, voce condivisa, passo di Carlo
  contato solo nella sua colonna, verdetto superato da una riprova ma non da una prova di Carlo su una voce di un
  passo del capo, «sì» rifiutato con un difetto aperto, PR solo
  `github` → «Tocca a Carlo» dal capo e «Tocca a te» da Carlo, voce non presente, tutto vuoto, missione solo del capo ferma (gruppo «Ferme»).
- Registro: due processi su verdetti, PR, passi e aggiunte; colonna sbagliata; `missione` senza la voce o con il passo
  dell'altra colonna (422); righe rotte; `pr.jsonl` ultima riga e `pr: null` (anche in `/stato`); vista unita con voce
  nuova o tolta; passo aggiunto a M05 durante il giro che resta nel giro passato; server vecchio che ignora i file nuovi; riavvio senza righe nuove in `aggiunte.jsonl`; giro passato fermo;
  `/inizio` con `se_manca` non sposta l'inizio, salvo dopo 30 minuti; `/pr` su prova inesistente, non difetto, giro passato.
- Git: repo di prova con squash e merge, `qui`, `github` e «Aggiornato: riavvia»; `HEAD` letto una volta; `/missioni` appena acceso, prima di ogni fetch, ha già i passi da riprovare; nessun
  processo git nel flusso; senza `git`; git finto che rifiuta `--no-write-fetch-head`; fetch fallito o senza stream.
- E2E: apertura su «Missioni», passi fino al verdetto, correzione con una prova nuova, riprova di CAND-44 dalla
  scheda di M07, riapertura della missione che non sposta l'inizio, evento dal vivo da API come farebbe lo script
  (esito, PR, missione nuova; il server E2E è `capo`, dove la chiave non vale), finestra a 879 e 880 px, nessun
  `missioni.json`. Agganci solo di prova, di serie spenti: `SEARCHJOB_COLLAUDO_DOCS_DIR` (cartella delle voci e
  missioni, di serie `docs/collaudo`), `SEARCHJOB_COLLAUDO_GIT_FINTO` (json con `unite` e `novita` al posto di git, fetch
  spento) e `SEARCHJOB_COLLAUDO_FETCH` (falso nei test del backend: nessun `git fetch` vero).
- Prova reale a turno sulla 8010 (capo, Carlo, riavvio del capo) su Windows; screenshot dei requisiti 2, 6, 9.

## Tappe (proposta; stime in tempo di agente)
| Tappa | File | Dopo | Stima |
|---|---|---|---|
| T1 contratto: `**Id:**` e `**Id ritirati:**` nella guida, testo di M06, «Per chiudere» in M08, collaudo-capo.md:45 diventa «chiedi a Carlo se ha aggiornato SearchJob», riga per il turno di Carlo (stessa cartella e blocco, colonna `carlo`) e, vicino alla riga 47, il divieto di accendere il collaudo da una worktree, generatore, `missioni.json`, test (CI già coperta da check.yml:125) | `docs/prove/`, `docs/collaudo/missioni.json`, `scripts/collaudo_missioni.py`, `backend/tests/scripts/test_collaudo_missioni.py` | — | 1,5 h |
| T2 backend: schemi, vista unita e aggiunte, passi, verdetti, PR, stati e gruppi, git, rotte, flusso, agganci di prova (Opus: concorrenza e privacy) | `backend/searchjob/collaudo/`, `core/config.py`, `api/routes/collaudo.py`, `backend/tests/collaudo/`, client generato | — | 4,5 h |
| T3 finestra: elenco, missione, verdetto, requisiti 1–15, E2E | `frontend/src/components/Collaudo/`, `routes/collaudo.tsx`, `hooks/useLiveStream.ts`, `frontend/tests/collaudo.spec.ts`, `scripts/e2e.sh` (agganci di prova) | T1, T2 | 5,5 h |
| T4 script, prova reale a turno, documenti (in collaudo-capo.md le sezioni «Come aprire la finestra del collaudo» e «Come segnare un esito», riscritte per la vista Missioni) | `scripts/collaudo.py`, `test_collaudo_cli.py`, `docs/` | T2 | 1,5 h |

T1 e T2 in parallelo (il formato è la tabella del contratto); T4 in parallelo a T3.
