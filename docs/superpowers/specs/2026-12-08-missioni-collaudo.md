# Missioni del collaudo — spec (08/12/2026)

Stato: anteprima **approvata dal capo l'08/12/2026** (https://claude.ai/artifact/QqNQXBD6VnZmzL6dgwxZ4V, versione 4,
sorgente `2026-12-08-missioni-collaudo-mockup.html`). Grafica e disposizione sono quelle del mockup, salvo i
«Requisiti obbligatori». Estende `2026-12-05-finestra-collaudo-design.md` (qui «spec madre»). Riuso:
`docs/riuso/2026-12-08-ricerca-missioni-collaudo.md`.

**Scelte di Carlo da confermare dal capo (prima del piano):**
1. **PR unita su GitHub ma non ancora nel codice che gira:** il difetto diventa «da riprovare» con «prima Carlo aggiorna e riavvia» e «Riprova» spento finché la PR non è `qui` (sezione Git).
2. **«Annulla» dopo un esito:** l'esito si salva dopo 5 s (subito se si cambia passo o missione o si dà il verdetto), con l'ora del clic (sezione Esiti); «Annulla» non scrive nulla. L'alternativa scartata (salvare subito, correggere con una prova nuova) è più semplice ma toglie «Annulla» al capo.

## Scopo
Una **missione** è uno scenario d'uso vero che mette in fila più voci di `voci.json`: descrizione, risposta attesa
finale, avanzamento e chi la fa (capo, Carlo o tutti e due). Il capo segue la guida dentro la finestra del collaudo,
senza il documento di fianco. Non è un editor: le missioni si scrivono nel repo.

**Vale la pena:** sì, per uso personale. Il capo ha 8 missioni e 51 passi da fare saltando tra guida, ricerca della
voce e scheda: la finestra toglie quel giro e riduce gli errori sui passi che non si annullano. Per guadagno no: i
gestori di test (Kiwi TCMS, TestLink, Qase; Gitoza per i casi in git) hanno già scenari, run e assegnatari.

## Scelte
**Del capo (08/12):** significato di missione (sopra); tutto dal vivo (esiti, avanzamento, difetti e PR, voci e
missioni nuove appena entrano nel repo) senza riavviare né ricaricare; anteprima e poi spec.

**Di Carlo (08/12):** verdetto finale uno per tester («È andata così» / «No»); voci e missioni nuove entrano nel giro
aperto quando cambiano i file nella cartella di quel server, nessun pull automatico; avviso «ci sono novità su
GitHub» (senza rete niente avviso e nessun errore), il pull lo fa Carlo; «PR unita» letta dal git locale e il difetto
diventa «da riprovare»; la finestra si apre su «Missioni», con «Tutte le voci» accanto; elenco largo 560, missione
aperta ~960 (passi a sinistra, passo di turno a destra), sotto 1100 px di schermo stretta con passi a fisarmonica.

## Contratto: `docs/collaudo/missioni.json`, generato dalla guida
`scripts/collaudo_missioni.py` (sola libreria standard) legge `docs/prove/collaudo-capo.md` e scrive il json, che si
committa. **Il testo si scrive solo nel markdown; il server legge solo json**, come `voci.json`.

Perché: la guida resta leggibile e stampabile, c'è un solo posto da correggere, il server ha uno schema chiuso senza
parser di markdown a runtime. Alternative scartate: json o yaml scritto a mano (testo doppio con la guida, o guida
persa; yaml è la proposta del file di riuso); il server legge il markdown (un refuso rompe la finestra in uso);
generazione all'avvio senza commit (niente diff in revisione).

**Id stabili.** Oggi il titolo è `## Missione N — Titolo` e `N` è la posizione: riordinando cambierebbe, e i verdetti
finirebbero su un'altra missione. Ogni missione riceve la riga `**Id:** M01` (oggi M01…M08), che non segue la
posizione. In testa alla guida la riga `**Id ritirati:** …` elenca gli id tolti: il generatore rifiuta un id ritirato,
così «mai riusato» si controlla. L'ordine mostrato è quello del file. Il passo è identificato da (missione, voce): una
voce compare al massimo una volta per missione. M6 («Ripeti i passi per ognuno», collaudo-capo.md:471) cambia testo:
«segna ogni passo una volta, dopo i tre datori; difetto se uno fallisce, con il datore nella nota».

| Campo | Tipo | Dalla guida |
|---|---|---|
| `id` | `^M\d{2,3}$`, obbligatorio | `**Id:**` |
| `titolo` | testo | `## Missione N — …` |
| `obiettivo`, `descrizione` | testo | `**Obiettivo:**`, `**Descrizione:**` |
| `chi` | lista di `capo`, `carlo` | `**Chi la fa:**` |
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

Il file è un array. Schema chiuso (`extra="forbid"`); oltre a `id` e `voce` tutto ha un valore vuoto di serie.
Nei testi si interpretano solo grassetto e codice, mai HTML. Lo script si ferma, con riga e motivo, su: id mancante,
doppio o ritirato, riga `**Voci:**` diversa dai passi, testo dentro una missione che non riconosce (così nulla si perde
in silenzio: il paragrafo «Per chiudere», collaudo-capo.md:604, passa nella descrizione di M08).

**Test di contratto** (`backend/tests/scripts/test_collaudo_missioni.py`): il json committato è byte per byte quello
generato; ogni voce citata esiste in `voci.json` e non è `tolta`; schema chiuso; nessuna email o numero lungo. Nelle
PR di soli documenti lo esegue già il passo «Test che leggono i documenti» (`.github/workflows/check.yml:125`).

## Esiti di un passo
Il passo usa gli esiti delle voci di oggi (ultima prova per voce e colonna): niente secondo registro dei passi.
- **Voce in più missioni** (oggi `CAND-44` in M01 e M07, con testi diversi): `POST /collaudo/esiti` accetta
  `missione` facoltativa in `CollaudoRecordIn` (routes/collaudo.py:71-72), tolta prima di `AttemptIn` come `colonna`
  (riga 214): la riga di `esiti.jsonl` non cambia. Sotto lo stesso blocco, subito dopo l'esito, si aggiunge a
  `passi.jsonl` la riga `voce`, `prova`, `missione`. `missione` deve esistere e contenere la voce, altrimenti 422. Per
  le voci condivise il passo conta solo le prove collegate alla sua missione (altrimenti il controllo di M07
  risulterebbe già fatto); per le altre conta ogni prova, anche da «Tutte le voci».
  Perché non un campo nella riga: un server vecchio salterebbe quelle righe (schemas.py:24-25, store.py:217-221),
  ricalcolerebbe un numero di prova già usato (store.py:279) e sovrascriverebbe il Monitor dell'altro (store.py:283).
  Con il file a parte un server vecchio lo ignora e non perde nulla.
- **Da riprovare:** ultima prova `difetto`, con una PR unita (sezione Git) e `dopo_pr` diverso da quella PR. Una
  riprova che fallisce di nuovo (`dopo_pr` = quella PR) resta un difetto aperto. «In attesa» non diventa mai «da
  riprovare» (requisito 14).
- **Fatto:** ok, difetto non da riprovare, saltata, tolta. In attesa, bloccata, da riprovare e vuoto non sono fatti.
  Il motivo di una «saltata» va in `nota` (`motivo` è l'enum prova/riprova/correzione, schemas.py:16, 68).
- **Voce non presente** nella vista del giro: il passo si mostra con id e testi della guida, esiti disattivati, avviso
  «Voce non presente in questa versione»; non conta nell'avanzamento né negli stati.
- **Passo di turno:** il primo da riprovare, altrimenti il primo senza prova del tester di quel server.
- **Salvataggio (scelta 2):** il client tiene l'esito 5 s; lo manda prima di qualunque verdetto, cambio di passo o di
  missione. Manda anche `fine_clic` (ora del clic) in `CollaudoRecordIn`: il server la usa come `fine` se è nei 10 s
  precedenti, altrimenti l'ora d'arrivo (store.py:280), così Monitor e confronto col verdetto non slittano.
- L'inizio della prova (`POST /collaudo/inizio`) parte da sé quando il passo diventa di turno; screenshot con Ctrl+V
  nella finestra; un clic sul passo apre la scheda completa della voce (screenshot, righe del Monitor, storia).

## Stati della missione
Si calcolano solo nel backend (`mission_states(r)`) e arrivano già pronti da `GET /collaudo/missioni`: nessuna copia
in TypeScript né nello script. Un **verdetto vale** solo se è successivo all'ultima prova (`fine`) di quel tester sui
passi della missione: dopo una riprova o una correzione si richiede di nuovo. Si guardano le colonne in `chi` (senza
`chi` tutte e due); vince la **prima** riga vera.

| # | Stato | Regola |
|---|---|---|
| 1 | Da riprovare | almeno un passo da riprovare e nessun difetto aperto |
| 2 | Fallita | un verdetto valido «No» |
| 3 | Con difetti | almeno un difetto aperto |
| 4 | Riuscita | tutti i passi fatti e tutti i verdetti validi «È andata così» |
| 5 | Manca il verdetto | tutti i passi fatti, almeno un verdetto manca |
| 6 | Ferma | almeno un in attesa o bloccata, e nessun passo vuoto per nessun tester |
| 7 | In corso | almeno una prova o un verdetto |
| 8 | Da fare | il resto (anche missione senza passi) |

**Gruppi dell'elenco** (`gruppo`, calcolato per la colonna del server; vince la prima riga vera):

| Gruppo | Regola |
|---|---|
| Riuscite / Fallite | stato Riuscita / Fallita |
| Tocca a te | la mia colonna conta e ha un passo di turno o un verdetto da dare (passi fatti, verdetto mancante o superato) |
| Tocca a Carlo (o «al capo») | come sopra, per l'altra colonna |
| Ferme | il resto (attese, bloccate, difetti senza PR unita) |

Ordine: Tocca a te, Tocca all'altro, Ferme, Fallite, Riuscite. Lo stato è nel badge, con forma e parola; Ferma, Con
difetti e Manca il verdetto usano la stessa famiglia di badge. Sostituisce `act(m)` del mockup (mockup:766-767, 802).

## Voci e missioni nel giro aperto
**Oggi:** `open_round` copia `voci.json` nel giro (store.py:141-166); `items()` e `record()` guardano solo la copia
(store.py:186-188, 250-252), quindi una voce nuova non compare fino al giro dopo.

**Dopo** (stessa regola per voci e missioni):
- vista del giro corrente = copia del giro + `giri/<n>/aggiunte.jsonl` + file del repo di quel server, riletti
  quando cambiano (`mtime_ns` e dimensione). Per un id che il repo ha vince il repo (la missione intera, passi
  compresi); copia e aggiunte servono solo per gli id che il repo non ha, mostrati normali con i loro testi.
  «Tolta» solo con `tolta: true` (schemas.py:40); una missione tolta dalla guida resta nel giro in cui era e sparisce
  dal giro dopo;
- `aggiunte.jsonl` (`tipo`: `voce` | `missione`, `dati`): quando il file del repo cambia, il server aggiunge, sotto il
  blocco e con `fsync` come `record` (store.py:268-293), gli id che né la copia né le aggiunte hanno (ricontrollati
  dentro il blocco). Mai riscritture: `os.replace` su Windows fallisce se l'altro server ha il file aperto. Così un
  esito su una voce nuova resta leggibile dall'altro server e nei giri passati;
- giri passati: copia + aggiunte, sola lettura. Un giro senza `missioni.json` dice «Questo giro non aveva missioni»;
- file del repo assente o non valido: resta l'ultima versione buona; mai avuta: scheda «Missioni» vuota (schermata
  E) e «Tutte le voci» funziona;
- `_cached_items` oggi tiene una sola chiave e svuota la cache (store.py:169-182): diventa una cache con una voce per
  percorso, perché repo e copia si leggono a turno.

## Registro: file nuovi in `giri/<n>-…/`
`CollaudoAttempt` è chiuso e descrive una prova di una voce: il resto sta a parte, solo in aggiunta, con lo stesso
`.lock`, `fsync` e gestione delle righe rotte di `esiti.jsonl` (store.py:199-221). Un server vecchio li ignora.
- `missioni.json`: copia delle missioni all'apertura (come `voci.json`); `aggiunte.jsonl` e `passi.jsonl` (sopra).
- `verdetti.jsonl`: `missione`, `colonna`, `verdetto` (`si`, `no`), `nota` (facoltativa, 2000), `quando`. Vale l'ultima
  riga per (missione, colonna). Il server scrive **solo la sua colonna** (403, come routes/collaudo.py:132-134) e
  rifiuta un tester fuori da `chi` (422).
- `pr.jsonl`: `voce`, `prova`, `pr` (numero o `null`), `quando`. Vale l'ultima riga per (voce, prova); `pr: null`
  scollega un numero sbagliato. Serve perché oggi la PR sta solo in `difetto.pr` (schemas.py:56) e il server di Carlo
  non può toccare la colonna del capo: il difetto del capo resterebbe «PR da aprire» per sempre. Collega una PR a un
  difetto di qualunque colonna senza cambiarne l'esito; se c'è, vale al posto di `difetto.pr`.

## Git: «PR unita» e novità
`collaudo/git.py`, solo comandi di lettura e `fetch`, mai pull né checkout:
- `merged_prs()` → `{N: "qui" | "github"}`: numeri dai titoli dei commit, con `\(#(\d+)\)$` (squash) e
  `^Merge pull request #(\d+)`. `qui` = nel commit da cui è partito il server (letto una volta all'avvio, come
  `_version()`, store.py:131-138); `github` = solo in `origin/main` o in un `HEAD` non ancora riavviato. Tutte e due
  rendono il difetto «da riprovare»; «Riprova» è acceso solo con `qui` (scelta 1). Senza rete vale ciò che il repo
  locale conosce.
- `news()`: `git rev-list --count HEAD..origin/main` → «N commit nuovi su main · li scarica Carlo».
- `git -c credential.interactive=never fetch --quiet --no-tags origin main` in un thread, al massimo ogni 5 minuti e
  solo con almeno un `/collaudo/stream` collegato (contatore nella rotta), con `GIT_TERMINAL_PROMPT=0`,
  `GCM_INTERACTIVE=never` e limite di 20 s. Un fallimento è silenzioso.
- Senza git o senza repo: nessun avviso, nessun errore; le PR si mostrano come «PR #N» senza stato e nulla passa da
  solo a «da riprovare» (si può sempre riprovare a mano).

## Interfaccia e rotte
Modulo `collaudo`, funzioni nuove: `missions(r)`, `mission_states(r)`, `record_verdict(column, data)`, `verdicts(r)`,
`link_pr(data)`, `pr_links(r)`, `revisions(r)`, `merged_prs()`, `news()`. `items(r)` diventa la vista unita; `record`
riceve `missione` e `fine_clic`. Schemi `CollaudoMission`, `CollaudoStep`, `CollaudoMissionState`,
`CollaudoVerdictIn`, `CollaudoVerdict`, `CollaudoPrLink`.

| Rotta | Accesso | Cosa dà |
|---|---|---|
| `GET /collaudo/missioni?giro=` | admin o chiave | missioni, stato e gruppo, stato di ogni passo per colonna, passo di turno, verdetti, PR collegate (con la chiave senza note) |
| `POST /collaudo/verdetti` | admin o chiave | scrive il verdetto della colonna del server |
| `POST /collaudo/pr` | admin o chiave | collega o scollega una PR a un difetto |
| `GET /collaudo/git` | admin o chiave | `unite: {N: "qui" \| "github"} o null`, `novita: N o null` |

**Flusso.** «esito» e «azzera» restano identici (id `<giro>:<byte>`). Si aggiunge l'evento `cambiato`, senza testi:
`{cosa: voci | missioni | verdetti | pr | git, versione}`, senza id proprio. `revisions(r)` dà le versioni: per `voci`
e `missioni` `mtime_ns` e dimensione del file del repo più la dimensione di `aggiunte.jsonl`; per `verdetti` e `pr`
la dimensione in byte del jsonl; per `git` un hash breve di unite e novità. Si manda a ogni collegamento e quando una
versione cambia. Il client rilegge `/missioni` a ogni `esito` o `cambiato` con versione nuova (una richiesta alla
volta). `useLiveStream` guadagna un gestore facoltativo per altri eventi (il Monitor non cambia). Esiti, verdetti e
file del repo entro 2 s; PR unite e novità al fetch successivo.

**Script** (`scripts/collaudo.py`): `verdetto M01 si|no [--nota]`, `collega-pr CV-05 303 [--prova N]` (`-` scollega),
`esito … [--missione M07]`, `stato --missioni` (solo id, stato, conteggi, PR, letti da `/missioni`). `copia` include
già i file nuovi; `pubblica` non cambia.

## Dati personali
L'unico testo personale nuovo è la **nota del verdetto**; nessun dato nuovo va a un provider AI.

| Dato | Percorso nel codice | Controllo | Test |
|---|---|---|---|
| Nota del verdetto, scrittura | `POST /verdetti` → `record_verdict` → `verdetti.jsonl` nel registro sul PC (store.py:84-85), come `record` (store.py:264-293) | resta sul PC; i messaggi di 403/422 citano solo id | 401/403, colonna sbagliata, tester fuori `chi`; stringa-spia assente dai messaggi d'errore |
| Nota del verdetto, lettura con chiave | `GET /missioni`, `stato --missioni`, poi una sessione AI | `nota` a `None` come `_for` e `_without_text` (routes/collaudo.py:149-151, 175-179, 190-191) | stringa-spia assente con la chiave, presente da admin |
| Nota del verdetto in `pubblica` | scripts/collaudo.py:225-249 scrive `"nota": ""` (riga 241) e non legge le missioni | invariato | stringa-spia assente da `checklist.json` e `meta.json` |
| Nota nel flusso | `esito` porta già la prova con `nota` (routes/collaudo.py:332), solo admin (`_stream_admin`, righe 307-311); `cambiato` solo `cosa` e `versione` | eventi nuovi senza testi | stringa-spia assente dagli eventi `cambiato` |
| Righe rotte dei jsonl nuovi | log come `_warn`: solo giro, riga, byte (store.py:199-205) | mai il contenuto nel `server.log` | riga rotta con stringa-spia, assente dal log |
| `copia` | zip di tutto il giro tranne la chiave (scripts/collaudo.py:202-212, filtro riga 209) in `<registro>/copie/` | contiene `verdetti.jsonl` con le note: resta sul PC come oggi gli esiti | zip con i file nuovi, sotto il registro |
| `passi.jsonl`, `pr.jsonl`, `aggiunte.jsonl` | registro | solo id, numeri, date e testi del repo; schemi chiusi | schema senza campi di testo libero |
| Note e titoli delle prove | routes/collaudo.py:175-191 | invariato | test esistenti |
| Testi delle missioni | repo pubblico | nessun dato personale | test di contratto |
| `git fetch` | PC → GitHub | argomenti fissi, nessun dato del registro | comando costruito senza dati del registro |

## Requisiti obbligatori (dai critici; correggono il mockup)
1. Vista larga: colonna sinistra al 40–42% della finestra (non 340 px fissi).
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
10. L'etichetta di rischio di un passo viene da `passi[].rischio`/`non_si_annulla`, mai da `esterno` della voce (nessun
    «Manda un'email vera» su un passo che vieta l'invio).
11. Nessun campo obbligatorio: a differenza del mockup, titolo del difetto, «bloccata da» e motivo si possono lasciare
    vuoti.
12. Il registro resta solo in aggiunta: l'«Annulla» del mockup non cancella righe, perché l'esito non è ancora
    scritto (scelta 2).
13. Prima di unire le schermate: critico visivo ≥ 9 con screenshot veri e testi veri più lunghi
    (`docs/ottimizzazione/regia.md`, regole 16 e 17).
14. Un passo «in attesa» di una PR non diventa «da riprovare» (il mockup lo fa con `en.wait`, mockup:756, 767, 831):
    nessun campo registra la PR attesa; una correzione dell'app si segna come difetto.

Finestra: si apre 560×820 su «Missioni»; aprendo una missione, se `screen.availWidth` ≥ 1100, `resizeTo` a ~960 e
ritorno a 560 sull'elenco. La disposizione segue la larghezza reale della finestra (anche se il browser rifiuta il
ridimensionamento o è una scheda). «Tutte le voci» conserva ricerca, filtri e tastiera di oggi.

## Approcci considerati
1. **Missione = elenco di passi su voci esistenti, stato calcolato nel backend (scelto):** un solo luogo per gli
   esiti e uno per gli stati.
2. Esiti propri per i passi: doppioni con le voci e due avanzamenti che si contraddicono. Scartato.
3. Ultima voce di verifica in `voci.json` al posto del verdetto (proposta del file di riuso): nessun file nuovo, ma
   inventa voci che non sono funzioni dell'app. Scartato.
4. Webhook o API di GitHub per le PR: servono rete, token e un servizio; il git locale basta. Scartato.
5. Stati in TypeScript e nello script con un file di casi comune: due copie della stessa logica. Tolto.

**Riuso** (solo idee, nessuna dipendenza): stato come il più grave dei passi (cucumber/query, MIT); riferimento ai
casi per id (Maestro, Apache-2.0); run che ricorda il testo provato (Gitoza, Apache-2.0); scheda con avanzamento
(shadcn già presente). Dal progetto: registro, blocco, flusso, `progress()`, componenti di `components/Collaudo/`.

## Prove
- Generatore: guida vera (8 missioni, 51 passi), riordino senza cambio di id, id doppio o ritirato, errori con riga.
- Stati e gruppi: tabella di casi in `backend/tests/collaudo/`, con precedenza, voce condivisa, verdetto superato da
  una riprova, voce non presente, tutto vuoto, missione solo del capo ferma (gruppo «Ferme»).
- Registro: due processi su verdetti, PR, passi e aggiunte; colonna sbagliata; `missione` che non contiene la voce
  (422); righe rotte; ultima riga di `pr.jsonl` e `pr: null`; vista unita con voce nuova (normale sul server più
  indietro), tolta, due server a versioni diverse; server vecchio che ignora i file nuovi; giro passato fermo;
  `fine_clic` nei 10 s usato, più vecchio ignorato.
- Git: repo di prova con squash e merge, `qui` e `github`; senza `.git` o `git`; fetch fallito; fetch solo con stream.
- E2E: apertura su «Missioni», passi fino al verdetto, «Annulla» entro 5 s senza righe, evento dal vivo da script
  (esito, PR, missione nuova), finestra stretta, nessun `missioni.json`.
- Prova reale a due server su Windows; screenshot dei requisiti 2, 6, 9.

## Tappe (proposta; stime in tempo di agente)
| Tappa | File | Dopo | Stima |
|---|---|---|---|
| M1 contratto: `**Id:**` e `**Id ritirati:**` nella guida, testo di M6, generatore, `missioni.json`, test (CI già coperta da check.yml:125) | `docs/prove/`, `docs/collaudo/missioni.json`, `scripts/collaudo_missioni.py`, `backend/tests/scripts/test_collaudo_missioni.py` | — | 1,5 h |
| M2 backend: schemi, vista unita e aggiunte, passi, verdetti, PR, stati e gruppi, git, rotte, flusso (Opus: concorrenza e privacy) | `backend/searchjob/collaudo/`, `api/routes/collaudo.py`, `backend/tests/collaudo/`, client generato | — | 4,5 h |
| M3 finestra: elenco, missione, verdetto, «Annulla», requisiti 1–14, E2E | `frontend/src/components/Collaudo/`, `routes/collaudo.tsx`, `useLiveStream.ts`, `frontend/tests/collaudo.spec.ts` | M1, M2 | 5,5 h |
| M4 script, prova reale a due server, documenti | `scripts/collaudo.py`, `test_collaudo_cli.py`, `docs/` | M2 | 1,5 h |

M1 e M2 in parallelo (il formato è la tabella del contratto); M4 in parallelo a M3.
