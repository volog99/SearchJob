# Pulizia finale e versione personale — spec (06/12/2026)

Stato: **approvata**. Approvata dal capo il 06/12/2026. Fonte delle decisioni: `docs/idee/quaderno.md`, sezione «Pulizia finale e
versione personale». Va fatta dopo R10 e prima del collaudo; alcune tappe possono partire subito (vedi «Tappe»).

## 1. Obiettivo
Parole del capo (06/12/2026): una pulizia e riorganizzazione che ottimizza e alleggerisce tutto, «meno righe, più
velocità, perfetto»; `Desktop\SearchJob` con solo i file necessari al funzionamento; uso solo locale, senza
distribuzione.

Criteri misurabili, registrati **prima** (tappa 0) e **dopo** in `docs/ottimizzazione/pulizia-misure.md`:
| Criterio | Come si misura |
|---|---|
| Righe totali (codice, test, docs, script) | `git ls-files` + `wc -l`, per cartella; nella copia personale le righe del solo runtime |
| Tempo di avvio | `data\logs\avvio.log` (passi.ps1) e `avvia.ps1 -Misura`; mediana di 5 avvii |
| Apertura delle pagine principali (Pannello, Annunci, Profilo, Candidature, Impostazioni) | `scripts/misure.sh` (JS iniziale, richieste) più tempo di caricamento per pagina: estensione di `scripts/design/misure.mjs` |
| Ricerca e valutazione | misura con provider finto: tempo di una ricerca e di una valutazione di lotto (script nuovo `scripts/misure_api.py`, dati finti) |
| Risposte API p95 | stesso script: 50 chiamate per endpoint principale, p95 |
| Test | nessun rosso: CI 8/8 sul repo di sviluppo e suite verde sulla copia |
| Comportamento | invariato: stessi test, E2E invariati, nessun test cancellato per far tornare i conti (si cancella solo codice morto con i suoi test) |

Obiettivi numerici solo dove i numeri della tappa 0 li chiedono (decisione del capo: «dove i numeri lo chiedono»).

## 2. Due cartelle
- **`Desktop\SearchJob-sviluppo`**: il repo git attuale (test, docs, script, CI, `third_party/`, piani). Lo
  spostamento si fa **a sessioni ferme** (nessun Claude, Codex, worktree o app aperti): chiudere i worktree, spostare
  la cartella, `git worktree repair`, migrare la memoria di Claude da `~/.claude/projects/C--Users-volob-Desktop-SearchJob`
  al nome nuovo del percorso, aggiornare i percorsi scritti in `AGENTS.md`, `.claude/` e negli script, riaprire e
  provare `git status`, `gh pr list` e un hook. Passo guidato da una checklist in `docs/ottimizzazione/` e da uno
  script di controllo (`scripts/trasloco-controllo.sh`) che elenca i percorsi assoluti rimasti.
- **`Desktop\SearchJob`**: copia **generata** da `scripts/versione-personale.sh` a partire da `main`; non si
  modifica a mano, non è un repo git.

### Lo script `scripts/versione-personale.sh`
- **Copia solo il runtime.** Elenco ricavato, non scritto a memoria: dall'avvio (`Avvia SearchJob.bat`,
  `Ferma SearchJob.bat`, `scripts/windows/*.ps1`, `scripts/setup_env.py`, `scripts/avvio_passi.py` e quanto altro
  `avvia.ps1` richiama), da `backend/searchjob/`, `backend/pyproject.toml`, `uv.lock`, `alembic`, `roles/`,
  `catalog/`, `data-static/`, dal sorgente del frontend e dai file del suo build (`package.json`, lock, config
  Vite/TS, `public/`). L'elenco sta in `scripts/versione-personale.manifest` e un controllo (import, `open()`,
  percorsi in `avvia.ps1`) fallisce se il codice usa un file fuori elenco. Restano fuori: test, docs, CI, `third_party/`,
  mockup, piani, script di sviluppo.
- **Toglie**: commenti, docstring, note di licenza (`# Adattato da ...`), qualsiasi nome di autori o progetti terzi.
  Restano i nomi delle librerie e delle dipendenze (import, `package.json`, `pyproject.toml`, lock).
- **Come toglie in modo sicuro.** Python: modulo `ast` (elimina le docstring dal corpo) più `tokenize` (elimina i
  commenti) e si rigenera con `ast.unparse` solo se serve; si mantengono `# type:`, `# noqa` e simili solo se
  necessari a mypy o agli strumenti (da verificare). TypeScript/TSX: compilatore o `esbuild` con rimozione
  commenti, senza minificare, così il codice resta leggibile. YAML/JSON/.md di ruolo (`roles/`): le note di
  provenienza si tolgono con regole esplicite per file, mai con un'espressione regolare globale. I testi dei
  prompt (`system.md`) sono contenuto, non commenti: non si toccano. Se un file non si può elaborare con
  sicurezza, si copia intatto e lo script lo segnala.
- **Autore e crediti**: solo «Volodymyr Ryzhuk», «volog99», «SearchJob». `AUTHORS`, `LICENSE` e intestazioni non
  entrano nella copia (decisione del capo: uso solo locale; il repo pubblico tiene le note di licenza).
- **Non tocca mai `data/` e `.env`**: sono esclusi in copia, in cancellazione e in sovrascrittura; test dedicato.
- **Torna indietro**: prima di sostituire, la versione corrente va in `Desktop\SearchJob.precedente` (una sola,
  senza `data/` e `.env`); `scripts/versione-personale.sh --ripristina` la rimette com'era con un comando.
- **Aggiornamento**: dopo ogni unione a `main` con CI verde (8/8) il capo lo avvia, o parte da solo con la regia.
  Se l'app è aperta (porta in `data\porta.txt` risponde) **aspetta** e non scrive; poi dipendenze e migrazioni come
  oggi (`avvia.ps1`).
- **Doppio clic «Aggiorna SearchJob.bat»** nella cartella principale: chiama lo script (Git Bash o WSL; se mancano
  lo dice in italiano) e mostra l'esito.
- **Verifica**: (1) test del backend e build + test del frontend **sulla copia** (le copie dei test servono solo alla
  verifica e stanno in una cartella temporanea); (2) ricerca di nomi estranei (elenco ricavato da `third_party/`,
  `docs/riuso/`, righe «Adattato da», nomi di autori e di progetti non in dipendenza): deve trovarne **zero**;
  (3) l'app parte e risponde al health-check. Un solo controllo rosso e la copia non sostituisce quella in uso.

## 3. `MAPPA.md` nella cartella principale
Per ogni file: cos'è, com'è fatto, come lavora, cosa serve per la manutenzione (dipendenze, dati toccati, test
che lo coprono nel repo di sviluppo). Una parte è generata da `scripts/genera_mappa.py` (elenco, righe, import,
percorsi pubblici, ruoli, pagine) e una parte è scritta a mano per le descrizioni. Assorbe `docs/architettura.md`
(che nel repo di sviluppo resta un rimando). Controllo in CI (`scripts/controlla_mappa.py`): fallisce se un file
tracciato del runtime non ha una voce, o se una voce descrive un file che non c'è più. La descrizione a mano di
ogni file nuovo è parte della task, come la roadmap. La copia personale riceve `MAPPA.md` già priva di riferimenti
a test e docs.

## 4. Ottimizzazione nel repo di sviluppo
- **Codice morto**: `uvx vulture`, `bunx knip`, `uvx radon cc/mi`, lanciati da fuori, **senza** aggiungerli alle
  dipendenze. Un elenco di candidati per modulo, controllato a mano (falsi positivi: rotte FastAPI, modelli, plugin,
  caricamento dinamico per nome), poi cancellazione con i test che lo coprivano. Complessità alta (radon C o peggio):
  si valuta se semplificare, senza cambiare il comportamento.
- **Colli di bottiglia**: dai numeri della tappa 0 (profilazione `cProfile`/`py-spy` se serve su ricerca e
  valutazione; per il frontend peso del JS, richieste per pagina, query lente). Si interviene solo dove si misura
  un guadagno, e il guadagno si riporta in `pulizia-misure.md`.
- **Eliminazione controllata**: prima un elenco (`docs/ottimizzazione/pulizia-elenco.md`) con file, motivo e
  rimando (piani chiusi nella roadmap, ricerche superate, parti di `third_party/` non citate da nessun file
  adattato né dalla mappa del riuso, `docs/prove/` vecchi, `pr-*.md` rimasti nella radice). Il capo approva
  l'elenco, poi si cancella. La storia resta in git; ciò che serve ancora (ad es. la mappa del riuso) si conserva.
- Una PR per modulo, con revisore indipendente del diff; i test del modulo non cambiano.

## 5. Tappe (una PR ciascuna)
| N | Tappa | Quando |
|---|---|---|
| 0 | Misure «prima» (script `misure_api.py`, estensione di `misure.mjs`, righe) | **subito** (non modifica l'app) |
| 1 | `versione-personale.sh`, manifest, `--ripristina`, «Aggiorna SearchJob.bat», verifica nomi estranei | **subito** (file nuovi) |
| 2 | Generatore di `MAPPA.md` e controllo CI (prima versione sui file esistenti) | **subito** |
| 3 | Pulizia dei moduli backend non toccati dal ridisegno (un PR per modulo; esclusi `sources`, `settings` e ciò che R7b–R10 toccano) | **subito**, modulo per modulo, dopo un controllo dei file toccati dalle PR aperte |
| 4 | Codice morto del frontend (knip) e dei moduli backend rimasti | **dopo R10** |
| 5 | Colli di bottiglia misurati | dopo R10 |
| 6 | Eliminazione controllata di docs/piani/`third_party/` | dopo R10 (i piani chiudono con R10) |
| 7 | Spostamento delle cartelle, migrazione della memoria di Claude, prima generazione della copia | dopo 4–6, a sessioni ferme |
| 8 | Misure «dopo», confronto, retrospettiva; poi collaudo sulla versione personale | dopo 7 |
Stima del capo: 6–8 h; il collaudo slitta di circa mezza giornata.

## 6. Rischi e cosa non si tocca
- **Non si tocca**: le regole non negoziabili di `AGENTS.md` (pseudonimizzazione verso il cloud, documenti
  d'identità con conferma, fedeltà del CV, nessun campo obbligatorio, niente segreti né dati reali), la logica e il
  comportamento, `data/` e `.env`.
- **Aggiornamento dall'app**: «Aggiorna» oggi fa `git pull` (`aggiorna.ps1`, modulo `updates`); la copia non è un
  repo. Nella versione personale va disattivato o ridiretto sullo script nuovo: scelta da confermare (sotto).
- **Prompt e ruoli**: togliere «commenti» da `roles/` può rovinare i prompt; si tolgono solo le note di provenienza.
- **Moduli caricati per nome** (plugin, connettori, fonti): vulture li segnala come morti; si verifica col test di contratto.
- **Mappa e manifest che divergono dal codice**: i controlli in CI servono a questo.
- **Spostamento**: percorsi assoluti in hook, `.claude/`, script, memoria; si fa a sessioni ferme con la checklist.
- **Test sulla copia**: richiedono i test, che la copia non ha; si eseguono dal repo di sviluppo sulla copia generata.

## 7. Decisioni (06/12/2026)
1. Pulsante «Aggiorna» dell'app, nella copia personale: **lancia lo script che rigenera la copia**
   (`versione-personale.sh`). Il doppio clic «Aggiorna SearchJob.bat» resta come seconda via.
2. Commenti `# type:`/`# noqa` e simili: **si tolgono dalla copia solo se mypy e i test restano verdi**; altrimenti restano.
3. Dopo lo spostamento, `docs/architettura.md` diventa **un rimando a `MAPPA.md`**.
4. Tappe 0–3 subito in parallelo al ridisegno, con controllo dei file toccati dalle PR aperte; tappe 4–8 dopo R10.
5. Eliminazione: **l'elenco lo approva Carlo, non il capo**; `third_party/` non usato esce dal repo.
