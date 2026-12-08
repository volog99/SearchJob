# Missioni del collaudo — piano di esecuzione (08/12/2026)

> **Per gli agenti:** leggi questo piano e la spec
> [`../specs/2026-12-08-missioni-collaudo.md`](../specs/2026-12-08-missioni-collaudo.md) (qui «spec»), solo nelle
> sezioni citate dalla tua tappa. Se il piano e la spec non sono d'accordo vale la spec: lo segnali nel rapporto e
> non inventi. Regole di lavoro: `AGENTS.md` e `docs/ottimizzazione/regia.md`.

**Obiettivo:** la finestra del collaudo si apre su «Missioni», cioè 8 scenari d'uso (51 passi) generati dalla guida
del capo. Mostra dal vivo l'avanzamento, i verdetti per tester, i difetti con le PR collegate («PR unita» letta da
git) e le novità di `main`. Va finita **prima** del collaudo del capo (fase B).

**Architettura:**
- La guida `docs/prove/collaudo-capo.md` è l'unica fonte. `scripts/collaudo_missioni.py` ne genera
  `docs/collaudo/missioni.json`, che si committa.
- Il modulo `collaudo` aggiunge:
  - la vista unita del giro: copia, `aggiunte.jsonl` e file del repo;
  - i file solo in aggiunta `passi.jsonl`, `verdetti.jsonl` e `pr.jsonl`;
  - gli stati e i gruppi, calcolati solo nel backend;
  - `git.py`, che fa solo letture e `fetch`.
- Le rotte nuove sono `GET /collaudo/missioni`, `POST /collaudo/verdetti`, `POST /collaudo/pr` e `GET /collaudo/git`,
  più l'evento `cambiato` nel flusso.
- La finestra mostra elenco, missione e verdetto e non calcola nessuno stato in TypeScript.

**Spec:** approvata dal capo l'08/12/2026. Mockup: `../specs/2026-12-08-missioni-collaudo-mockup.html`, salvo i
«Requisiti obbligatori». Spec madre: `../specs/2026-12-05-finestra-collaudo-design.md`. Riuso:
`docs/riuso/2026-12-08-ricerca-missioni-collaudo.md`.

**Stato:** bozza da far approvare a Carlo. Nessuna tappa è partita.

## Vincoli (con la fonte)
- **Testi.** Il testo si scrive solo nel markdown e il server legge solo json. Gli id sono stabili (`**Id:**`) e un
  id ritirato non si riusa mai (spec «Contratto»).
- **Registro.** Si scrive solo in aggiunta, con lo stesso `.lock` e lo stesso `fsync` di `record`, e mai con
  riscritture (`os.replace`). Un server vecchio ignora i file nuovi (spec «Registro», «Voci e missioni nel giro
  aperto»).
- **Stati.** Stati e gruppi si calcolano solo nel backend: niente copie in TypeScript né nello script (spec «Stati
  della missione»).
- **Server.** È acceso un server alla volta, sulla porta 8010, dalla stessa cartella del programma. Ogni server
  scrive solo la propria colonna (spec «Un server alla volta»).
- **Git.** Solo comandi di lettura e `fetch`: mai `pull` né `checkout`. Senza rete o senza git non compare nessun
  errore (spec «Git»).
- **Esiti.** Un esito sbagliato si corregge con una prova nuova (`motivo` `correzione`). Non c'è nessun «Annulla»
  (spec, paragrafo «Esito sbagliato»; requisito 12).
- **Campi.** Nessun campo è obbligatorio (requisito 11; AGENTS.md «Regole non negoziabili»).
- **Nomi.** I modelli Pydantic portano il prefisso `Collaudo…` (regola 53 di `errori.md`). Una docstring su una
  rotta cambia il client generato (regola 684).
- **Dipendenze.** Nessuna dipendenza nuova (AGENTS.md, fase 2).

## Privacy (spec «Dati personali»)
L'unico testo personale nuovo è la **nota del verdetto**. Nessun dato nuovo va a un provider AI. Righe della tabella
della spec per tappa:
- **T2:**
  - la scrittura in `verdetti.jsonl`;
  - le risposte 403 e 422 che citano solo id;
  - `nota` a `None` con la chiave in `GET /missioni`;
  - la nota della prova sempre assente da `/missioni` e il titolo del difetto solo all'amministratore;
  - l'evento `cambiato` senza testi;
  - le righe rotte registrate nel log solo con giro, riga e byte;
  - `passi.jsonl`, `pr.jsonl` e `aggiunte.jsonl` senza testo libero;
  - `git fetch` con argomenti fissi.
- **T4:**
  - `stato --missioni`, solo con id, stati, conteggi e PR;
  - `pubblica`, invariata: la PR scollegata non compare;
  - `copia`, che include `verdetti.jsonl` dentro `<registro>/copie/`.
- **T1:** i testi delle missioni non contengono dati personali (test di contratto).

Ogni riga ha il suo test con una **stringa-spia**, come dice la spec.

## Tappe
| # | Cosa | Ore (+ critico) | Dopo | Modello | PR |
|---|---|---|---|---|---|
| T1 | Contratto: guida con id, generatore, `missioni.json`, test | 1,5 + 0,5 | — | sonnet | 1 |
| T2 | Backend: schemi, vista unita, passi, verdetti, PR, stati e gruppi, git, rotte, flusso, client generato | 4,5 + 0,5 | — | **opus** (spec T2: concorrenza e privacy) | 1 |
| T3 | Finestra: elenco, missione, verdetto, requisiti 1–15, E2E | 5,5 + 1 (2 giri del critico visivo) | T1, T2 | sonnet | 1 |
| T4 | Script, documenti, prova reale a turno sulla 8010 | 1,5 + 0,5 | T2 | sonnet | 1 |

Totale: 15,5 h di agente. Il percorso critico è T2 → T3, circa 11,5 h.

Per T1 basta sonnet: il formato è già fissato dalla tabella del contratto, e il collegamento con il backend lo
controlla il test incrociato di T2.

**Parallelismo** (regia.md, regole 6 e «Tappe in parallelo solo su file disgiunti»):

**Onda 1: T1 e T2.** I file sono disgiunti.

| T1 | T2 |
|---|---|
| `docs/prove/collaudo-capo.md` | `backend/searchjob/collaudo/*` |
| `docs/collaudo/missioni.json` | `backend/searchjob/api/routes/collaudo.py` |
| `scripts/collaudo_missioni.py` | `backend/searchjob/main.py` |
| `backend/tests/scripts/test_collaudo_missioni.py` | `backend/tests/collaudo/*` |
| | `backend/tests/api/test_get_routes_do_not_write.py` |
| | `frontend/src/client/*` |
| | `backend/searchjob/core/config.py` (agganci di prova) |
| | `backend/tests/conftest.py` |
| | `MAPPA.md` |

- Ordine di unione: T1 e poi T2. T2 aggiunge un test che valida il `missioni.json` di `main` con `CollaudoMission`.
  Se T2 è pronta prima, aspetta T1.

**Onda 2: T3 e T4.**

| T3 | T4 |
|---|---|
| `frontend/src/components/Collaudo/*` | `scripts/collaudo.py` |
| `frontend/src/routes/collaudo.tsx` | `backend/tests/scripts/test_collaudo_cli.py` |
| `frontend/src/hooks/useLiveStream.ts` | `docs/prove/collaudo-capo.md`, solo le due sezioni sulla finestra (vedi T4) |
| `frontend/src/lib/queryKeys.ts` | |
| `frontend/tests/collaudo*.spec.ts` | |
| `scripts/e2e.sh` (agganci di prova) | |

- T4 parte appena T2 è unita.
- T3 aspetta anche T1, perché gli E2E usano le missioni vere.

**`MAPPA.md` è condiviso**, quindi in ogni onda lo tocca una sola tappa (il controllo è solo un avviso,
check.yml:118-120):
- onda 1: solo T2, che si unisce dopo T1 e aggiunge anche la riga di `scripts/collaudo_missioni.py`;
- onda 2: solo T3. T4 non crea file nuovi.

Le parti generate non si toccano a mano: si rilancia `py -3 -I scripts/genera_mappa.py`.

**Ogni tappa:**
- un esecutore `esecutore-tappa` nuovo, in un worktree;
- gli errori nuovi in `docs/ottimizzazione/errori-<tappa>.md`;
- le righe di roadmap e del registro nella descrizione della PR (niente PR di soli documenti a metà blocco).

### T1 Contratto — spec «Contratto», «Un server alla volta», «Prove» (primo punto), «Tappe» riga T1
**Scopo:** dare id stabili alla guida e generare un `missioni.json` chiuso, che il server legge senza fare parsing
in fase di esecuzione.

**Modificati:** `docs/prove/collaudo-capo.md`, in particolare:
- la riga `**Id ritirati:**` (vuota) in testa;
- `**Id:** M01…M08` sotto ogni `## Missione N —`, cioè sotto le righe :119, 219, 291, 349, 393, 465, 502 e 574;
- il testo di M06 alla riga :471, con la frase esatta della spec «Contratto»;
- il paragrafo «Per chiudere» (:604) spostato a mano dentro `**Descrizione:**` di M08;
- la riga :45, che diventa «chiedi a Carlo se ha aggiornato SearchJob»;
- vicino alla :47, la riga per il turno di Carlo (stessa cartella, stesso blocco di avvio delle righe :52-65,
  `SEARCHJOB_COLLAUDO_COLONNA = "carlo"`) e il divieto di accendere il collaudo da una worktree.

**Nuovi** (le cartelle esistono):
- `scripts/collaudo_missioni.py`, solo libreria standard, nello stile di `scripts/collaudo_voci.py`:
  - `ROOT = Path(__file__).resolve().parents[1]`;
  - `say()`, mai `print` (regola 778);
  - niente `--verifica` (`collaudo_voci.py` non ce l'ha): la verifica la fa
    `test_committed_json_is_the_generated_one`;
- `docs/collaudo/missioni.json`, generato;
- `backend/tests/scripts/test_collaudo_missioni.py`.

**Test rosso di partenza:** `test_collaudo_missioni.py::test_committed_json_is_the_generated_one`. Asserisce che i
byte del json committato sono uguali all'uscita del generatore sulla guida vera.

**Passi:**
1. Scrivi il test rosso.
2. Scrivi il generatore. Campi e regole sono quelli della tabella «Contratto»:
   - `rischio` vale vero quando c'è un testo in «Non si annulla» che non comincia con «Niente»;
   - nei testi si interpretano solo il grassetto e il codice.
3. Il generatore si ferma, con riga e motivo, in questi casi:
   - id mancante, doppio o ritirato;
   - `**Voci:**` diversa dai passi;
   - `**Chi:** carlo` su un passo con rischio, oppure fuori dal `chi` della missione;
   - testo non riconosciuto dentro una missione.
4. Modifica la guida come descritto in «Modificati» e genera il json.
5. Scrivi gli altri test. Tutti partono da una guida finta in `tmp_path`, tranne il primo e il secondo:
   - la guida vera dà 8 missioni e 51 passi;
   - ogni voce citata esiste in `voci.json` e non è `tolta`;
   - le chiavi corrispondono esattamente alla tabella del contratto (schema chiuso);
   - nei testi non compaiono email né numeri lunghi;
   - riordinare le missioni non cambia gli id;
   - un id doppio o ritirato si ferma con il numero di riga;
   - i casi di `**Chi:** carlo` non ammessi si fermano;
   - «M07: nessun passo di turno per Carlo», cioè nessun passo con `rischio` ha `chi: carlo`;
   - ogni voce compare al massimo una volta per missione.
6. Fai il lint dei file toccati. Questi test li esegue già la CI (`.github/workflows/check.yml:124-125`, «Test che
   leggono i documenti»).

**Fatto quando:**
- i test di T1 sono verdi in CI;
- `missioni.json` contiene M01…M08 con 51 passi;
- la guida ha `**Id:**` per ogni missione e `**Id ritirati:**` in testa;
- i testi delle righe :45 e :47, di M06 e di M08 sono quelli della spec;
- `MAPPA.md` non è toccato (la riga del generatore la aggiunge T2).

### T2 Backend — spec «Esiti di un passo», «Un server alla volta», «Stati della missione», «Voci e missioni nel giro aperto», «Registro», «Git», «Interfaccia e rotte», «Dati personali», «Prove» (punti 2–4)
**Scopo:** tutto ciò che la finestra e lo script leggono e scrivono, con concorrenza e privacy verificate.

**Modificati:**

`backend/searchjob/collaudo/schemas.py`:
- aggiungi `CollaudoMission`, `CollaudoStep`, `CollaudoMissionState`, `CollaudoVerdictIn`, `CollaudoVerdict` e
  `CollaudoPrLink`, chiusi come `_Closed` (:24-25);
- `MissionId` vale `^M\d{2,3}$`.

`backend/searchjob/collaudo/store.py`:
- `DOCS_DIR` (:45) si legge da `SEARCHJOB_COLLAUDO_DOCS_DIR`, se è impostata;
- `open_round` (:141-166) copia anche `missioni.json`. Se il file manca o non è valido, il giro si apre lo stesso,
  senza copia (schermata E). Le voci restano obbligatorie come oggi (:143-147);
- `_cached_items` (:169-182) diventa una cache per percorso;
- `items` (:186-188) diventa la vista unita; lo stesso vale per `_check_item` (:250-252);
- `record` (:264-293) riceve `missione` e aggiunge la riga a `passi.jsonl` sotto lo stesso blocco;
- `begin` (:255-261) riceve `se_manca` e lo passa;
- `_version` (:131-138) non serve più per lo SHA di avvio, che viene dal lifespan;
- le righe rotte: `_warn` (:199) si riusa; `_parse` (:208-222, oggi solo `CollaudoAttempt`) diventa generico sul
  modello passato, senza cambiare il comportamento su `esiti.jsonl`.

**Blocco e vista unita** (spec «Voci e missioni nel giro aperto»; lock.py:3-5):
- `items(r)` e `missions(r)` sono letture pure (repo in memoria, copia e aggiunte) e non prendono mai il blocco.
- La riga in `aggiunte.jsonl` la scrive una sola funzione, `_sync_locked(r)`, che si chiama solo con il blocco già
  preso. `sync_additions(r)` è `with lock.hold(base): _sync_locked(r)` e si chiama fuori da ogni altro blocco: dalle
  GET `/voci` e `/missioni` e dal flusso quando cambia `revisions`.
- `record`, già dentro il blocco, chiama `_sync_locked(r)` prima di `_check_item`, senza riprendere il blocco: il
  blocco non è rientrante, e chiamarlo di nuovo darebbe `RegistryBusy` dopo 5 s. Così la voce nuova è sempre in
  `aggiunte.jsonl` prima dell'esito, anche se il file del repo cambia in quel momento.

Altri file modificati:
- `backend/searchjob/core/config.py` (:41-44). Tre agganci di prova, tutti spenti di serie (spec «Prove», E2E):

  | Impostazione | Di serie | Effetto |
  |---|---|---|
  | `COLLAUDO_DOCS_DIR` | `docs/collaudo` | cartella da cui si leggono voci e missioni |
  | `COLLAUDO_GIT_FINTO` | nessuno | percorso di un json `{"unite": {...}, "novita": N}` che sostituisce `merged_prs()` e `news()`, con il fetch spento. Il json si rilegge quando cambiano `mtime_ns` o la dimensione: a ogni `/git` e `/missioni` e a ogni giro del flusso, così cambia anche l'hash git di `cambiato`. Un file mancante o non valido vale `{"unite": {}, "novita": null}` |
  | `COLLAUDO_FETCH` | vero | messa a falso in `backend/tests/conftest.py`, così nessun test fa un `git fetch` vero |

- `backend/searchjob/collaudo/evidence.py` (`mark_start` :32-37): accetta `se_manca` e la regola dei 30 minuti.
- `backend/searchjob/collaudo/__init__.py`: aggiungi le funzioni nuove a docstring (:3) e `__all__` (:43-49), con i
  nomi brevi.
- `backend/searchjob/api/routes/collaudo.py`:
  - `CollaudoRecordIn` (:71-72) riceve `missione`, tolta prima di `AttemptIn` come `colonna` (:214);
  - `CollaudoBeginIn` (:62) riceve `se_manca`;
  - si aggiungono le quattro rotte, che riusano `_admin_or_key` (:114), `_own_column` (:132-134), `_for` (:149) e
    `_without_text` (:175-179);
  - in `GET /stato` (:182-192) e in `/missioni`, `difetto.pr` arriva già corretto da `pr.jsonl`. Se `difetto` è
    `None`, la risposta dà `CollaudoDefect(pr=N)`;
  - in `GET /stream` (:311-336) si aggiungono l'evento `cambiato` e il contatore delle connessioni per il fetch.
- `backend/searchjob/main.py`, `lifespan` (:56, vicino a `write_key` :76-78): lo SHA di `HEAD` si legge una volta,
  poi si calcola lo stato git senza fetch.
- `frontend/src/client/*`: si rigenera con `scripts/client.sh` e si legge solo con `grep -o` o `cut -c1-200`
  (regole 228 e 830).
- `backend/tests/api/test_get_routes_do_not_write.py`. Il test trova già da solo tutte le GET (:191). In
  `_seed_collaudo` (:149) scrivi anche un `missioni.json` finto nella cartella temporanea delle voci, così `/missioni`
  passa dal percorso vero (regola 776).
- `backend/tests/conftest.py`: `COLLAUDO_FETCH` falso.
- `MAPPA.md`:
  - le righe dei file nuovi nella sezione `#### backend/searchjob/collaudo/` (:683-690) e le rotte;
  - la riga di `scripts/collaudo_missioni.py` (T1).

**Nuovi** (cartella `backend/searchjob/collaudo/`). Nomi consigliati, il criterio è un file breve per
responsabilità:
- `missions.py`: vista unita e `aggiunte.jsonl`;
- `journal.py`: `passi.jsonl`, `verdetti.jsonl`, `pr.jsonl`, con `.lock` e `fsync`;
- `states.py`: `mission_states(r)`;
- `git.py`: `merged_prs()`, `news()`, fetch nel thread.

Test nuovi in `backend/tests/collaudo/`: `test_missions.py`, `test_states.py`, `test_journal.py`, `test_git.py` e
`test_api_missions.py`.

**Test rosso di partenza:** `backend/tests/collaudo/test_states.py::test_state_table`. È parametrizzato sulle 8 righe
della tabella «Stati della missione» e sulla precedenza («vince la prima riga vera»). Asserisce `stato` e `gruppo`
dalla colonna `capo` e dalla colonna `carlo`.

**Passi:**
1. Schemi. Poi un test che valida il `docs/collaudo/missioni.json` di `main` con `CollaudoMission` (dopo T1).
2. Vista unita e aggiunte:
   - id del repo che vince sulla copia;
   - voce nuova o tolta;
   - passo aggiunto a M05 che resta nel giro passato;
   - riavvio senza righe nuove;
   - file non valido: resta l'ultima versione buona; se non c'è mai stata, la lista resta vuota;
   - `missioni.json` mancante all'apertura del giro: il giro si apre lo stesso;
   - `test_record_after_repo_change_no_busy`: si cambia `missioni.json`, poi un `record` entro 1 s non dà
     `RegistryBusy`;
   - il file del repo cambia tra la sync e il blocco (monkeypatch): la voce nuova è in `aggiunte.jsonl` prima della
     riga di `esiti.jsonl`;
   - le letture pure (`items`, `missions`) non prendono il blocco.
3. File in aggiunta e `record(missione)`:
   - 422 per una missione senza la voce o con il passo dell'altra colonna;
   - righe rotte con la stringa-spia assente dal log;
   - due processi (`multiprocessing`) che scrivono insieme in verdetti, PR, passi e aggiunte, senza righe perse né
     mescolate;
   - il `store` di oggi (`_all` e `state`) legge senza errori un giro che ha i file nuovi (server vecchio);
   - sul giro passato `/verdetti` e `/esiti` danno 409 (giro passato fermo).
4. Verdetti e PR. Codici di risposta:

   | Caso | Codice |
   |---|---|
   | colonna diversa da quella del server | 403 |
   | tester fuori da `chi` | 422 |
   | «sì» con passi non fatti o un difetto aperto | 422 |
   | `/pr` su una prova che non c'è o che non è un difetto | 422 |
   | `/pr` su un giro passato | 409 |

   In `pr.jsonl` vale l'ultima riga, anche in `/stato`; `pr: null` scollega.
5. Stati e gruppi. Tutti i casi del punto «Stati e gruppi» di «Prove»:
   - voce condivisa CAND-44;
   - passo di Carlo contato solo nella sua colonna;
   - verdetto superato da una riprova;
   - verdetto **non** superato da una prova di Carlo su una voce di un passo del capo;
   - PR solo `github`;
   - voce non presente;
   - tutto vuoto;
   - missione solo del capo ferma.
6. `git.py`: un repo di prova in `tmp_path` con squash e merge.
   - `qui`, `github` e «Aggiornato: riavvia»;
   - `HEAD` letto una sola volta;
   - nessun processo git nel flusso;
   - senza git;
   - un git finto che rifiuta `--no-write-fetch-head`;
   - fetch fallito, oppure senza stream collegati;
   - `COLLAUDO_GIT_FINTO` sostituisce git e spegne il fetch. Se il json viene riscritto, la PR passa a `qui` in `/git`
     e il flusso manda `cambiato` entro 2 s; se il file manca, vale `{"unite": {}, "novita": null}`;
   - con `COLLAUDO_FETCH` falso, uno stream aperto nella suite non fa partire nessun `git fetch`.
   - Il fetch va con `GIT_TERMINAL_PROMPT=0`, `GCM_INTERACTIVE=never`, un timeout di 20 s e al massimo ogni 5 minuti.
   - Un fallimento è silenzioso: lo stderr e l'URL di origin, che può contenere credenziali, non vanno mai nel log.
     Si prova con uno stderr spia.
7. Rotte e flusso:
   - `/missioni` appena acceso, prima di ogni fetch, ha già i passi da riprovare;
   - con la chiave, nota del verdetto e nota della prova sono `None`, e il titolo è `None`;
   - da amministratore il titolo c'è;
   - l'evento `cambiato` è senza testi;
   - `/inizio` con `se_manca` non sposta l'inizio, salvo dopo 30 minuti.
8. Rigenera il client. Esegui `tests/api/test_get_routes_do_not_write.py` e `tests/test_error_rules_contracts.py`
   (regola 776). Le GET che leggono file si provano con una cartella temporanea, e le date finte sono precedenti
   alla chiusura (regola 777).

**Fatto quando:**
- tutti i test sopra sono verdi in CI, compreso il controllo su `mypy.sh`;
- `scripts/client.sh --verifica` è pulito;
- la tabella «Dati personali» ha un test con stringa-spia per ogni riga di T2;
- un critico di privacy e concorrenza (opus) non ha difetti HIGH aperti.

### T3 Finestra — spec «Scelte» (Carlo), «Esiti di un passo», «Stati della missione» (gruppi, ordine, badge), «Interfaccia e rotte» (flusso), «Requisiti obbligatori» 1–15, paragrafo «Finestra», «Prove» (E2E)
**Scopo:** l'interfaccia del mockup, corretta dai requisiti, con tutto dal vivo.

**Modificati:**
- `frontend/src/components/Collaudo/CollaudoWindow.tsx`:
  - `Main` :50 apre su «Missioni», con «Tutte le voci» accanto;
  - le query di oggi (:62/:73/:98) **restano** per «Tutte le voci»; si **aggiungono** quelle su `/missioni` e `/git`,
    con chiavi nuove sotto `K.collaudo`;
  - «Tutte le voci» mantiene ricerca, filtri e tastiera di oggi.
- `frontend/src/components/Collaudo/ItemSheet.tsx`:
  - quando è aperta da un passo manda sempre la `missione`, anche per «Riprova» e «Correggi»;
  - «Riprova» è spenta se la PR non è `qui`;
  - accanto c'è l'avviso «la correzione non è ancora nel codice che gira».
- `frontend/src/components/Collaudo/AttemptForm.tsx` e `useCollaudoStream.ts` (gestione di `cambiato`).
- `frontend/src/hooks/useLiveStream.ts`: un gestore facoltativo in `LiveStreamOptions` (:20-30).
- `frontend/src/lib/queryKeys.ts` (:52, `K.collaudo`).
- `frontend/src/routes/collaudo.tsx`: solo se serve.
- `frontend/tests/collaudo.spec.ts`: i test esistenti restano verdi.
- `scripts/e2e.sh` (vicino a :27, dove si esportano le variabili): accende gli agganci di prova di T2.
  `COLLAUDO_DOCS_DIR` punta a una copia temporanea di `docs/collaudo/`, `COLLAUDO_GIT_FINTO` a un json scritto dal
  test. Il motivo: in CI il checkout E2E è a profondità 1 (check.yml:244 e :390), quindi nessuna PR può risultare
  `qui`; inoltre il `missioni.json` del repo non va mai scritto.

**Nuovi** in `frontend/src/components/Collaudo/`. Nomi consigliati:
- `MissionList.tsx` (gruppi e ordine);
- `MissionView.tsx` (larga 40–42% / 58–60%, a fisarmonica sotto 880 px);
- `MissionHeader.tsx` (requisiti 5 e 7);
- `StepPanel.tsx`;
- `VerdictBox.tsx`;
- `DefectPr.tsx` (requisito 3: un solo componente);
- `StatusBadge.tsx`.

E2E nuovi: un `test.describe("Missioni")` seriale **dentro** `frontend/tests/collaudo.spec.ts`, non un file a parte.
`mode: "serial"` vale solo dentro un file, e con `--workers=4` (check.yml:270/416) e `fullyParallel`
(playwright.config.ts:44) due file girerebbero insieme sullo stesso registro. Ognuno aprirebbe un «Nuovo giro» che
cambia quello dell'altro, e il json finto e la copia sarebbero condivisi (regola 983). All'inizio ogni test riscrive da
capo il json finto e la copia di `missioni.json`.

**Test rosso di partenza:** `collaudo.spec.ts`, describe «Missioni», test «si apre su Missioni». Il popup aperto dalla barra
laterale (`AppSidebar.tsx:143-148`, 560×820) mostra la vista «Missioni» con M01 nel gruppo «Tocca a te» e la scheda
«Tutte le voci» accanto.

**Passi:**
1. Bun nel worktree:
   - `bun install --cwd frontend`, mai una junction (regole 579, 623 e 737);
   - controlla Ollama (`tasklist | findstr -i ollama`) e decidi se gli E2E girano in locale o in CI (regia.md).
2. Misura prima di disegnare (regola 17):
   - testi più lunghi della guida vera, cioè passo, «Cosa deve succedere», titolo e atteso finale di
     `missioni.json`;
   - a 560, 879, 880 e 960×820 px.
3. Elenco e badge:
   - forma e parola per ogni stato;
   - gravità scritta come parola (requisito 4);
   - conteggi con la composizione, mai «6/6» nudo; un passo da riprovare non conta come fatto (requisito 8).
4. Missione aperta:
   - `resizeTo` a ~960 se `screen.availWidth` ≥ 1100, e ritorno a 560 sull'elenco;
   - disposizione decisa dalla larghezza reale, con soglia 880;
   - nessun titolo doppio (requisito 6);
   - una sola cella per passo, quella di `passi[].chi`; «Tuo» o «di Carlo» solo nelle missioni miste (requisito 15);
   - rischio solo da `passi[].rischio` (requisito 10);
   - colonna destra senza vuoti (requisito 2).
5. Verdetto:
   - l'atteso finale è accanto ai pulsanti (requisito 5);
   - «È andata così» è spenta quando il server la rifiuterebbe; «No» è sempre possibile;
   - nessun «Annulla» (requisito 12);
   - campi facoltativi (requisito 11).
6. `/inizio` con `se_manca: true` dalla missione aperta, per il passo di turno, e dalla scheda aperta da un passo;
   mai dall'elenco.
7. Dal vivo. A ogni `esito` o `cambiato` nuovo si rilegge `/missioni`, una richiesta alla volta, entro 2 s.
8. E2E. Si usano gli schemi stabili (`scripts/e2e-schemi.sh`) e le chiavi sui campi di testo (regole 779 e 780).
   Casi:
   - apertura su «Missioni»;
   - passi fino al verdetto;
   - correzione con una prova nuova;
   - riprova di CAND-44 dalla scheda di M07;
   - una riapertura che non sposta l'inizio;
   - eventi dal vivo per esito, PR e missione nuova, mandati via API come farebbe lo script, non con lo script
     (lo script è di T4; spec «Prove», E2E). Il server E2E è `capo`, dove la chiave non vale (key.py:55), quindi si
     usa il token. La PR diventa `qui` riscrivendo il json di `COLLAUDO_GIT_FINTO`; la missione nuova si scrive nella
     copia temporanea di `COLLAUDO_DOCS_DIR`;
   - una riprova spenta finché la PR non è `qui`;
   - 879 e 880 px;
   - nessun `missioni.json`, simulato con `page.route` su `/collaudo/missioni` vuoto, per la schermata E.
9. Screenshot veri delle schermate «riuscita» e «da riprovare» (requisito 9), dei requisiti 2 e 6, del passo più
   corto e del più lungo, a 560 e a 960.

**Critico:** un critico visivo indipendente, lanciato insieme al revisore e alla CI sullo stesso head (regia.md
regole 5 e «Tappe di interfaccia»). Lavora con gli screenshot veri e i testi più lunghi e deve dare un voto ≥ 9 su
qualità visiva e chiarezza (regola 16, requisito 13). Sono previsti 2 giri.

**Fatto quando:**
- gli E2E sono verdi in CI (Linux a 3 giri, Windows a 1);
- i test di oggi di `collaudo.spec.ts` sono invariati e verdi;
- il voto del critico è ≥ 9;
- ogni requisito da 1 a 15 è verificato da un test o da uno screenshot citato nella PR;
- il JS iniziale non cresce senza motivo (`misure.sh`).

### T4 Script, documenti, prova reale — spec «Interfaccia e rotte» (punto «Script»), «Dati personali» (righe `pubblica` e `copia`), «Un server alla volta», «Prove» (ultimo punto), «Tappe» riga T4
**Scopo:** dare a Carlo i comandi del suo turno, riscrivere la parte della guida sulla finestra e provare tutto per
davvero.

**Modificati:**
- `scripts/collaudo.py`:
  - `cmd_esito` (:138) riceve `--missione`;
  - `cmd_stato` (:166) riceve `--missioni`, che legge `/missioni` (solo id, stato, conteggi e PR);
  - nuovi `verdetto M01 si|no [--nota]` e `collega-pr CV-05 303 [--prova N]` in `build_parser` (:252). Con `-` si
    scollega. Senza `--prova` lo script legge `GET /stato`: con la chiave vede solo l'ultima prova per colonna, perché
    `/voci/{voce}/storia` è solo per l'amministratore (routes :196). Tra `capo` e `carlo` di quella voce sceglie
    quella con `esito == "difetto"` e `prova` più alta. Se non ce n'è, esce con «Nessun difetto da collegare: usa
    --prova N» e senza POST;
  - `copia` (:202, filtro :209) e `pubblica` (:225, `"nota": ""` a :241, `_prs` :215-222) restano invariate nel
    codice; si verificano con dei test.
- `backend/tests/scripts/test_collaudo_cli.py`. Si estendono `test_names_match_backend` (:117) e
  `test_pubblica_schema_and_no_spy` (:201), in modo che la PR scollegata sia assente da `checklist.json`, e
  `test_copia_zip_without_key` (:218), in modo che lo zip contenga i file nuovi.
- `docs/prove/collaudo-capo.md`: si riscrivono per la vista Missioni solo le sezioni `## Come aprire la finestra del
  collaudo` e `## Come segnare un esito` (oggi :84-104, prima di T1; dopo T1 si cercano per titolo). Le etichette
  vengono dal mockup e dai requisiti. Alla prova reale, o alla chiusura del blocco, si confrontano con la finestra
  unita e si correggono. Il generatore non legge queste sezioni: `missioni.json` non cambia, ma il suo test si
  rilancia lo stesso.

La riga della roadmap va nella descrizione della PR, come da regia.md: `docs/roadmap.md` non si tocca.

**Test rosso di partenza:** `test_collaudo_cli.py::test_verdetto_and_collega_pr`. Si estende la fixture `server`
(:60-61) con `POST /collaudo/verdetti`, `POST /collaudo/pr` e `GET /collaudo/missioni`; `fakes.py` ha solo le voci.
Il test asserisce che:
- `verdetto M01 si --nota X` manda `POST /collaudo/verdetti` con la chiave;
- `collega-pr CV-05 -` manda `pr: null`;
- senza `--prova` si collega la prova `difetto` più alta tra `capo` e `carlo`;
- senza una prova `difetto` lo script esce con errore e senza POST.

**Passi:**
1. Scrivi il test rosso.
2. Scrivi i comandi, sempre con `say()`.
3. Aggiungi il test della stringa-spia su `stato --missioni`: la nota del verdetto deve essere assente.
4. Riscrivi le due sezioni della guida e rilancia il test del generatore.
5. Prova reale su Windows dopo l'unione di T3, con un server alla volta sulla 8010 e dalla stessa cartella del
   programma:
   - turno del capo con colonna `capo`;
   - turno di Carlo con colonna `carlo`, dove si usano `verdetto`, `collega-pr` e l'aggiornamento di `main`;
   - riavvio del capo, dopo cui le PR risultano `qui`.
   - Servono gli screenshot dei requisiti 2, 6 e 9.
   - Se T3 non è ancora unita, la PR di T4 si unisce senza la prova reale e la prova passa alla chiusura del blocco.

**Fatto quando:**
- i test dello script sono verdi in CI;
- la guida spiega la vista Missioni;
- l'esito della prova reale è scritto nella PR o nella chiusura;
- i difetti trovati sono nel registro del collaudo.

## Copertura dei requisiti
| Requisito o prova (spec) | Tappa | Dove si verifica |
|---|---|---|
| 1 colonne 40–42/58–60, fisarmonica < 880 | T3 | E2E 879/880 + screenshot |
| 2 colonna destra senza vuoti | T3 (T4 in prova reale) | screenshot del passo corto e lungo a 960×820 |
| 3 un solo componente difetti e PR | T3 | `DefectPr.tsx` usato in 4 punti (revisore) |
| 4 gravità come parola | T3 | E2E: testo della gravità |
| 5 atteso accanto al verdetto | T3 | E2E + screenshot senza scorrere |
| 6 nessun titolo doppio | T3 (T4) | E2E a fisarmonica + screenshot |
| 7 intestazione uguale | T3 | E2E sugli stati + critico |
| 8 conteggi composti | T3, T2 | E2E sul testo; T2 non conta come fatto il passo da riprovare |
| 9 schermate «riuscita» e «da riprovare» | T3 (T4) | screenshot |
| 10 rischio da `passi[].rischio` | T1, T3 | il generatore calcola `rischio`; E2E su un passo con rischio |
| 11 nessun campo obbligatorio | T2, T3 | test API con campi vuoti; E2E |
| 12 solo in aggiunta, niente «Annulla» | T2, T3 | test di registro; E2E sulla correzione |
| 13 critico visivo ≥ 9 | T3 | rapporto del critico nella PR |
| 14 «in attesa» non diventa «da riprovare» | T2 | `test_state_table` |
| 15 una sola cella per passo | T2, T3 | stato per `passi[].chi`; E2E su M05/M07 |
| Prove: generatore | T1 | `test_collaudo_missioni.py` |
| Prove: stati e gruppi | T2 | `test_states.py` |
| Prove: registro | T2 | `test_journal.py`, `test_missions.py`, `test_api_missions.py` |
| Prove: git | T2 | `test_git.py` |
| Prove: E2E | T2 (agganci), T3 | describe «Missioni» di `collaudo.spec.ts` con gli agganci di prova da `scripts/e2e.sh` |
| Blocco non rientrante | T2 | `test_record_after_repo_change_no_busy` |
| Prove: prova reale a turno | T4 | rapporto della PR o della chiusura |
| Dati personali (tabella) | T2, T4, T1 | test con stringa-spia per riga |
| Paragrafo «Finestra» (560/960, `resizeTo`) | T3 | E2E + screenshot |

## Se il collaudo del capo parte a metà
Le missioni vanno finite **prima** della fase B. Cosa succede se si parte a metà:

| Punto raggiunto | Effetto sul collaudo del capo |
|---|---|
| **Prima di T1** | La guida non ha `**Id:**` e manca `missioni.json`. Il collaudo si fa per voci, come oggi. |
| **Dopo T1, prima di T2** | Il server ignora `missioni.json` e il giro aperto ora non ne ha la copia. Il giro resta valido: dopo T2 la vista unita mostra le missioni del repo e le registra in `aggiunte.jsonl`. Solo un giro passato senza aggiunte mostra «Questo giro non aveva missioni». Gli esiti per voce restano validi. |
| **Dopo T2, prima di T3** | Rotte e registro esistono, ma la finestra non ha la vista «Missioni»: verdetti e PR si danno solo via API. |
| **Dopo T3, prima di T4** | La finestra è completa, ma le due sezioni della guida sulla finestra descrivono il flusso vecchio. Lo script di Carlo non ha ancora `verdetto`, `collega-pr` e `stato --missioni`: Carlo non può collegare le PR ai difetti del capo né dare il suo verdetto. |

**Regola:** il capo usa le missioni nella fase B solo dopo l'unione di T4 e la prova reale. Un giro aperto prima di
T2 non va chiuso: la vista unita gli aggiunge le missioni.

## Casi da non dimenticare
- CAND-44 compare in M01 e in M07 con testi diversi: conta solo le prove collegate in `passi.jsonl`.
- Ogni voce compare al massimo una volta per missione.
- `os.replace` su un file aperto fallisce su Windows: si scrive solo in aggiunta.
- Un `fetch` concorrente dalle worktree di Carlo può fallire con «cannot lock ref»: è atteso e si ripete.
- Le date dei dati finti sono precedenti alla chiusura della finestra (regola 777).
- Gli E2E instabili seguono le regole 983, 948 e 1113.
- L'inventario resta allineato con `voci.json` (regola 1114).
- Nessun file `docs/collaudo/*.json` va scritto a mano, né dagli E2E: si scrive solo la copia di `COLLAUDO_DOCS_DIR`.
- `lock.hold` non è rientrante: nessuna scrittura dentro un altro blocco.

## Chiusura del blocco
1. Esegui `py -3 -I scripts/riunisci_errori.py`.
2. Aggiorna `docs/roadmap.md` (riga «Missioni del collaudo») e `MAPPA.md` con `genera_mappa.py`.
3. Aggiorna il quaderno, se ci sono decisioni nuove.
4. Fai la prova reale, se è rimasta da fare.
5. Scrivi la retrospettiva in `docs/ottimizzazione/missioni-collaudo.md`. Deve contenere le tappe fallite o rifatte e
   i difetti gravi, divisi per modello, e il confronto tra sonnet e opus.
6. Controlla che `main` locale sia uguale a GitHub e che non resti nessun branch o worktree.

## Registro di avanzamento
| Tappa | PR | Stato | Inizio | Fine | Note |
|---|---|---|---|---|---|
| T1 | | | | | |
| T2 | | | | | |
| T3 | | | | | |
| T4 | | | | | |
