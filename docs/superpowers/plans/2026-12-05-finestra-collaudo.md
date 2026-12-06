# Finestra del collaudo — piano di implementazione

> **Per gli agenti:** una tappa = un subagent nuovo (`esecutore-tappa`) in un worktree da `main` aggiornato, una PR.
> I passi sono caselle da spuntare. Il piano fissa file, firme e test: i corpi li scrive chi esegue, con TDD.

**Goal:** una finestra solo per l'amministratore dove si leggono e si segnano le voci del collaudo, con due colonne
di esito (Carlo e Capo), prove allegate, storia e giri ripetibili.

**Architecture:** voci versionate in `docs/collaudo/`; modulo `searchjob/collaudo` che scrive un registro su file
(solo in aggiunta, con blocco) fuori dal repo; `api/routes/collaudo.py` con rotte amministratore, chiave locale per
lo script e flusso SSE; pagina `/collaudo` aperta con `window.open` come il Monitor; `scripts/collaudo.py` per la
sessione di Carlo.

**Tech Stack:** FastAPI (`fastapi.sse`), Pydantic, Pillow (già dipendenza), React, TanStack Router e Query, client
hey-api. Nessuna dipendenza nuova, nessuna migrazione del database.

Spec: [`../specs/2026-12-05-finestra-collaudo-design.md`](../specs/2026-12-05-finestra-collaudo-design.md) (approvata
dal capo il 05/12/2026 con la grafica del prototipo; decisioni di Carlo sui punti 2–5). Riuso:
`docs/riuso/2026-12-05-ricerca-finestra-collaudo.md` (solo idee). Mockup: https://claude.ai/artifact/DWbVAeZRfGk4JxaKTueoR8

**Stato:** piano approvato da Carlo il 05/12/2026; blocco finito il 06/12/2026 (F1-F4 unite, prova reale ✓); la finestra è pronta per la fase B del collaudo.

## Global Constraints
- Percorsi del backend relativi a `backend/searchjob/`; test in `backend/tests/`.
- TDD. In locale solo il file di test che si sta scrivendo e il lint dei file toccati; suite, `mypy.sh`, E2E e client
  li verifica la CI (8 controlli su 8). `revisore-pr` su tutte le tappe.
- Non toccare i file di #96 (`docs/design/**`, `docs/roadmap.md` solo nella PR di chiusura), `.github/workflows`,
  `scripts/unisci-tappa.sh`, `scripts/pr-stato.sh`, `.claude/agents`.
- Rotte nuove: `scripts/client.sh` e file generati committati nella stessa PR.
- Confini: da fuori si importa solo `from searchjob.collaudo import ...`; `collaudo` importa solo `core`, `monitor`
  (`since`, `MonitorEntry`) e librerie. `confini-base.txt` non sale.
- Nessuna `Session` né chiamata bloccante in `async def` (`tests/test_async_routes.py`).
- Nessun testo del registro (note, titoli) in `server.log`, nel Monitor, verso un provider AI o in `pubblica`.
- Nessun campo obbligatorio: un esito senza nota, ora, difetto o screenshot è valido.
- Testi in italiano; esiti sempre con icona e parola. Grafica: prototipo del capo (spec, «Grafica»), non la guida di
  stile di oggi.
- Errori nuovi in `docs/ottimizzazione/errori-finestra-collaudo.md`.

## Review Focus
1. Due server segnano la stessa voce nello stesso istante: nessuna riga persa, numeri di prova distinti (test in F2).
2. Registro non configurato, cartella inesistente o non scrivibile: la finestra dice «Registro del collaudo non
   disponibile» con il percorso, mai un 500 muto (F2 rotta, F3 stato vuoto).
3. Id della voce non nel giro corrente (server su versioni diverse): 422 con messaggio in italiano (F2).
4. Ctrl+V con testo o con un'immagine enorme: il testo si ignora, oltre 10 MB messaggio chiaro, la finestra non si
   rompe (F3 unitario, F2 413/415).
5. Server riavviato tra «Inizia prova» ed esito: inizio stimato e righe del Monitor «parziali» (F2).

---

### Tappa F1: voci nel repo

**Files:**
- Create: `docs/collaudo/voci.json`, `docs/collaudo/gruppi.json`, `scripts/collaudo_voci.py`
- Modify: `scripts/collaudo_inventario.py` (legge `docs/collaudo/voci.json`, colonna «passi» al posto di «prova»)
- Test: `backend/tests/scripts/test_collaudo_voci.py`, `backend/tests/scripts/test_collaudo_inventario.py`

**Interfaces:**
- Produces: formato di `voci.json` (array JSON, un oggetto per riga, ordinato per `g` e `id`): `id`, `g`, `pagina`,
  `elemento`, `tipo`, `passi: list[str]`, `atteso`, `esterno` ∈ {no, AI, AI-cloud, rete, INVIO, CANC}, `api`, `noti`,
  `tolta: bool`. `gruppi.json`: `id` (G01…G16), `nome`, `ordine`, `dati`, `irreversibile: bool` (dalla tabella
  «Gruppi» del piano del collaudo).
- `scripts/collaudo_voci.py --da <checklist.json> --a docs/collaudo/voci.json`: conversione ripetibile (`prova` →
  `passi[0]`, `stato` «tolta» → `tolta: true`, `stato` e `nota` scartati; `noti` dalle voci della riga «Difetti noti
  aperti» del piano del collaudo); se il file d'arrivo esiste, conserva `passi` e `noti` già scritti per gli id
  presenti.

- [ ] Test `test_voci_schema`: ogni voce ha esattamente quei campi e tipi; id unici, formato `^[A-Z]+-\d{2,3}$`; `g` in
  `gruppi.json`; nessuna email né numero di 6+ cifre nei testi.
- [ ] Test `test_conversione_conserva_id`: dalla checklist di oggi 775 voci (o il numero corrente) con gli stessi id;
  `passi` già scritti sopravvivono a una seconda conversione; file d'uscita con un a capo per voce.
- [ ] Test dell'inventario aggiornato (colonna «passi», passi uniti con « · »).
- [ ] Codice minimo; generazione di `voci.json` dalla checklist su `main` (se `collaudo-c0d` non è ancora unita, si
  rilancia lo script dopo e si committa nella stessa PR).
- [ ] Commit, PR, CI verde.

### Tappa F2: modulo `collaudo`, registro e rotte (complessa: sicurezza e concorrenza — `model: "opus"`)

**Files:**
- Create: `collaudo/__init__.py`, `collaudo/schemas.py`, `collaudo/store.py`, `collaudo/lock.py`,
  `collaudo/shots.py`, `collaudo/evidence.py` (inizi e righe del Monitor), `collaudo/key.py`,
  `api/routes/collaudo.py`
- Modify: `core/config.py` (`COLLAUDO_DIR` da `SEARCHJOB_COLLAUDO_DIR`, `COLLAUDO_COLONNA` da
  `SEARCHJOB_COLLAUDO_COLONNA`, letti anche da `.env`), `api/main.py` (router e scrittura della chiave all'avvio),
  `scripts/setup_env.py:32` (`"collaudo"` in `SKIP_IN_BACKUP`), `scripts/windows/aggiorna.ps1:38` (`"collaudo"`
  escluso da `Restore-Data`), `frontend/openapi.json` e client generato
- Test: `backend/tests/collaudo/test_store.py`, `test_lock.py`, `test_shots.py`, `test_evidence.py`, `test_api.py`,
  `test_privacy.py`; `backend/tests/scripts/test_setup_env.py`, `test_aggiorna_ps1.py` (righe nuove)

**Interfaces:**
- Consumes: formato di `voci.json` (F1); `monitor.since(None) -> tuple[bool, list[MonitorEntry]]`, `MonitorEntry.at`.
- Produces (`from searchjob.collaudo import ...`):
  - Tipi: `Column = Literal["carlo","capo"]`; `Outcome = Literal["ok","difetto","attesa","bloccata","saltata","tolta"]`;
    `Severity = Literal["banale","medio","grave","critico"]`; `Cause = Literal["app","prova","ambiente"]`;
    `Item`, `Group`, `Defect(gravita, causa, titolo ≤200, pr)`, `AttemptIn(voce, esito, nota ≤2000, difetto,
    bloccata_da, dopo_pr, screenshot: list[str], motivo: Literal["prova","riprova","correzione"])`,
    `Attempt(AttemptIn + colonna, prova: int, inizio, fine, inizio_stimato: bool, monitor_parziale: bool)`,
    `Round(numero, cartella, versione, aperto, hash_voci, nota)`, `ItemState(voce, carlo: Attempt|None,
    capo: Attempt|None)` — tutti `extra="forbid"`.
  - `registry() -> Path` (solleva `RegistryUnavailable` se non creabile o non scrivibile)
  - `rounds() -> list[Round]`, `current_round() -> Round | None`, `open_round(note: str | None) -> Round`
  - `items(r: Round) -> list[Item]`, `groups() -> list[Group]`
  - `begin(column, voce) -> datetime` (in memoria), `record(column, data: AttemptIn) -> Attempt`
  - `state(r) -> list[ItemState]`, `history(r, voce) -> list[Attempt]`, `tail(r, offset) -> tuple[int, list[Attempt]]`
  - `save_shot(r, voce, data: bytes) -> str`, `shot_file(r, voce, name) -> Path`
  - `monitor_rows(r, voce, prova) -> tuple[bool, list[MonitorEntry]]` (parziale, righe)
  - `write_key() -> None`, `key_ok(header: str | None, host: str | None) -> bool`
- Rotte (`/collaudo`, amministratore; con la chiave solo quelle segnate *): `GET /voci`* (voci e gruppi del giro
  corrente), `GET /giri`, `POST /giri`*, `GET /stato`* (con la chiave: senza `nota` né `difetto.titolo`),
  `GET /voci/{id}/storia`, `POST /inizio`*, `POST /esiti`*, `POST /screenshot`*, `GET /screenshot/{giro}/{voce}/{nome}`,
  `GET /monitor/{giro}/{voce}/{prova}`, `GET /stream` (SSE, id `<giro>:<byte>`, «azzera» come il Monitor),
  `GET /config` (colonna del server, registro disponibile sì/no).

- [ ] Test del blocco: due processi (`multiprocessing`) registrano 50 esiti ciascuno sulla stessa voce → 100 righe
  integre, prove 1…100 senza doppioni; `open_round` concorrente → numeri distinti; blocco tenuto oltre 5 s → errore
  «registro occupato» (503 dalla rotta).
- [ ] Test del registro: stato = ultima riga per (voce, colonna); riga rotta in coda saltata e avviso nel log senza
  contenuto (stringa-spia); `tail` restituisce solo righe con a capo; giro nuovo copia `voci.json` e versione; id
  fuori dal giro → `UnknownItem` (422); esito senza nota né inizio → `inizio_stimato` = fine − 2 min.
- [ ] Test delle prove: righe del Monitor tra `inizio − 30 s` e `fine`, massimo 300; buffer più corto o avvio diverso
  → `parziale`; screenshot PNG ricodificato in WebP ≤1600 px senza EXIF; file non immagine 415; oltre 10 MB 413;
  nome con `..` o fuori dal registro rifiutato.
- [ ] Test delle rotte: 401/403 senza amministratore; colonna diversa da `COLLAUDO_COLONNA` → 403; chiave valida su
  rotta non ammessa → 401; chiave da host diverso da 127.0.0.1 → 401; chiave scritta solo con colonna «carlo»
  (`os.replace`); registro non disponibile → 503 con messaggio italiano; flusso con `Last-Event-ID` vecchio o di un
  altro giro → «azzera».
- [ ] Test di privacy: stringhe-spia in nota e titolo non compaiono in `server.log`, nel buffer del Monitor né in
  `GET /stato` con la chiave.
- [ ] Esclusioni: `SKIP_IN_BACKUP` contiene `collaudo`; `Restore-Data` esclude `collaudo` (test dei due script).
- [ ] Codice minimo; `scripts/client.sh`; commit, PR, CI verde.

### Tappa F3: la finestra (dopo F2)

**Files:**
- Create: `frontend/src/routes/collaudo.tsx`, `frontend/src/components/Collaudo/` (`CollaudoWindow.tsx`,
  `RoundHeader.tsx`, `Filters.tsx`, `GroupList.tsx`, `ItemRow.tsx`, `ItemSheet.tsx`, `ColumnPanel.tsx`,
  `AttemptForm.tsx`, `ShotPicker.tsx`, `ShotViewer.tsx`, `History.tsx`, `model.ts`, `useCollaudoStream.ts`,
  `tema.css`), `frontend/src/hooks/useLiveStream.ts`
- Modify: `frontend/src/components/Monitor/useMonitorStream.ts` (usa `useLiveStream`, comportamento invariato),
  `frontend/src/components/Sidebar/AppSidebar.tsx` (voce «Collaudo» sotto «Monitor», `popup: {name:
  "searchjob-collaudo", features: "popup,width=560,height=820"}`), `frontend/src/components/Common/AppToaster.tsx`
  (come per `/monitor`), `frontend/src/routeTree.gen.ts`
- Test: `frontend/tests/unit/collaudo.test.tsx`, `frontend/tests/collaudo.spec.ts`; `monitor.test.tsx` e
  `monitor.spec.ts` restano verdi senza modifiche

**Interfaces:**
- Consumes: rotte e tipi generati di F2 (`CollaudoService`), `Monitor/EventList` per le righe del Monitor.
- Produces: `useLiveStream<T>(path, {onEntry, onReset}) -> {connected: boolean}` (ricollegamento con
  `Last-Event-ID`, come il Monitor); `model.ts`: `isDone(o: Outcome) -> boolean` (ok, difetto, saltata, tolta),
  `progress(items, states, column) -> {done, total, defects, waiting}`, `applyFilters(items, states, f) -> Item[]`.

- [ ] Unitari: `isDone` e `progress` (attesa e bloccata non contano); filtri combinati (esito, colonna, esce dal PC,
  cambiate dal giro precedente, ricerca su id, pagina, elemento, passi, note); incolla: un file immagine aggiunge
  l'anteprima, il testo si ignora; colonna dell'altro server in sola lettura; stato vuoto senza giri («Apri il primo
  giro») e registro non disponibile (messaggio con percorso).
- [ ] E2E (`collaudo.spec.ts`, schemi stabili per `scripts/e2e-schemi.sh`): apertura dalla voce di menu in una
  finestra a sé; filtri e ricerca; scheda con passi e atteso; «Inizia prova», difetto con gravità e causa e uno
  screenshot incollato, riprova con la storia; esito scritto via API compare senza ricaricare; giro nuovo.
- [ ] Grafica: colori, caratteri e componenti del prototipo del capo (spec, «Grafica», valori lì); i colori della
  finestra stanno solo in `tema.css`, con i nomi del prototipo, sotto `.collaudo`: nessun colore scritto nei
  componenti (test unitario che cerca `#` esadecimali e `rgb(` in `components/Collaudo/*.tsx`).
- [ ] Codice minimo; commit, PR, CI verde.

### Tappa F4: script della sessione, pagina pubblica e prova reale (dopo F2, in parallelo a F3)

**Files:**
- Create: `scripts/collaudo.py` (sola libreria standard)
- Modify: `docs/superpowers/plans/2026-12-05-collaudo-carlo-pagina.html` (colonna del capo e PR),
  `docs/superpowers/plans/2026-12-05-collaudo-carlo.md` (ambiente della copia: `SEARCHJOB_COLLAUDO_DIR` e
  `SEARCHJOB_COLLAUDO_COLONNA=carlo`; esiti con lo script e la finestra al posto di `stato` nella checklist; la
  checklist vecchia lascia il posto a `docs/collaudo/voci.json`). I file `.env` non li tocca nessun agente: la regia
  manda a Carlo al massimo 2 righe per il `.env` del capo
- Test: `backend/tests/scripts/test_collaudo_cli.py`

**Interfaces:**
- Consumes: rotte con la chiave di F2; `<registro>/.chiave-carlo`.
- Produces: comandi `inizia <id>`, `esito <id> ok|difetto|attesa|bloccata|saltata [--nota] [--gravita] [--causa]
  [--titolo] [--pr] [--dopo-pr] [--bloccata-da] [--screenshot …]`, `stato [--gruppo] [--difetti]`, `giro-nuovo`,
  `copia` (zip del giro in `<registro>/copie/`), `pubblica <cartella>`; porta da `--porta` (di serie 8010).

- [ ] Test con un server HTTP finto (`http.server` in un thread): intestazione con la chiave, mai stampata; `stato`
  in poche righe senza note; errore di rete o 503 con messaggio italiano e codice d'uscita ≠ 0; `pubblica` produce
  `checklist.json` (schema della spec: `stato` = esito di Carlo, `capo`, `pr`, `nota` vuota) e `meta.json`, con
  stringhe-spia nelle note assenti; `copia` crea lo zip senza `.chiave-carlo`.
- [ ] Codice minimo; commit, PR, CI verde.
- [ ] Prova reale su Windows (regia, dopo l'unione di F3 e F4): server del capo (8000) e copia (8010) sullo stesso
  registro in `SearchJob-collaudo\registro`; esito da script compare nella finestra del capo; screenshot incollato;
  righe del Monitor; verbale in `docs/prove/finestra-collaudo/2026-12-05-prova-reale.md`; pagina di claude.ai
  ripubblicata.

## Chiusura del blocco
PR di chiusura: `py -3 -I scripts/riunisci_errori.py`, roadmap, architettura (modulo `collaudo`), quaderno,
registro qui sotto, retrospettiva in `docs/ottimizzazione/finestra-collaudo.md`. Nota a Carlo (max 8 righe).

## Registro di avanzamento
| Data | Passo | Esito |
|---|---|---|
| 05/12/2026 | Spec, mockup, riuso; controllo indipendente (7 alti corretti) | approvata dal capo con la grafica del prototipo |
| 05/12/2026 | Piano | approvato da Carlo; caratteri: ripiego Segoe UI / Cascadia Mono, i veri con #96 (non copiarli); `.env` mai toccato da agenti: a F4 la regia scrive a Carlo al massimo 2 righe per il `.env` del capo; prova reale con una copia e un `.env` in una cartella temporanea |
| 05/12/2026 | F1 ∥ F2 | affidate |
| 05-06/12/2026 | Decisioni | grafica dal Prototipo del capo; registro condiviso e una colonna per server (A scrive «capo», B scrive «carlo»); `.env` mai toccato dagli agenti; permesso del capo per PC, browser ed E2E in locale fino alle 8:00 del 07/12; critico indipendente prima di unire F3 e F4 |
| 06/12/2026 | F1 voci (#136) | unita; revisione: 2 Medi e 1 Banale corretti; le righe del piano del collaudo passate a F4 |
| 06/12/2026 | F2 modulo, registro e rotte (#140, opus) | unita; revisione: 2 Medi e 3 Banali corretti |
| 06/12/2026 | F4 script e pagina pubblica (#144) | unita; revisione: 2 Medi e 4 Banali corretti; un E2E instabile non nostro (`assistant.spec.ts:138`), rilanciato e annotato |
| 06/12/2026 | F3 finestra (#145) | unita; revisione: 3 Medi e 2 Banali; critico indipendente 6/10, giudicato dal codice perché Ollama era acceso; correzioni applicate, i punti non applicati in `docs/design/migliorie/collaudo.md`; `tema.css` usa i token di R1 |
| 06/12/2026 | Prova reale | tutto ✓, nessun difetto: [verbale](../../prove/finestra-collaudo/2026-12-06-prova-reale.md) |
| 06/12/2026 | Chiusura del blocco | errori riuniti (776-781; un RIPETUTO: 776 simile alla 628), roadmap, architettura, quaderno, [retrospettiva](../../ottimizzazione/finestra-collaudo.md) |
