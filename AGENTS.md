# SearchJob — regole per gli agenti AI

Valgono per qualunque assistente (Claude, Codex, Gemini…). Tool personale di ricerca lavoro con AI, in locale.
Design (fonte di verità, da leggere prima di ogni task, solo nelle sezioni utili):
`docs/superpowers/specs/2026-11-08-searchjob-design.md`. Stato e prossimi passi: `docs/roadmap.md`.
Com'è fatto: `docs/architettura.md`.
`docs/capo/` è solo per il capo: gli agenti non lo leggono.
Idee, decisioni e domande aperte delle conversazioni di progettazione: `docs/idee/quaderno.md` (si legge prima di proporre).

## Come lavorare con l'utente
- **Priorità dal 02/12/2026 (decisione dell'utente):** prima la stabilità, cioè tutti i problemi e gli errori
  risolti (piano di stabilizzazione). Stabilità e T6–T17 fatte (03/12); restano le prove del capo, coperte dal collaudo. Fuori da
  questo percorso nessuna funzione nuova senza richiesta esplicita.
- **Estendibile per costruzione:** ogni lavoro lascia contratti espliciti tra i moduli (interfaccia piccola,
  schemi tipizzati, test di contratto per fonti, provider AI e connettori). Così funzioni e collegamenti nuovi si
  aggiungono senza toccare gli interni degli altri moduli.
- Onestà prima di tutto, soprattutto quando fa risparmiare tempo, soldi o fatica. Se un'idea esiste già
  (prodotto, libreria, funzione del progetto) si dice subito.
- Per ogni idea: aiutare a svilupparla e dire se vale la pena per lo scopo dichiarato (guadagno o uso personale).
- Mai la strada più breve se non è la migliore. I token si spendono dove cambiano la qualità (ricerca, verifica,
  test) e si tagliano dove non la cambiano (riletture, output lunghi, riassunti).
- Il lavoro deve poter riprendere dopo un'interruzione o con un altro provider: stato, decisioni e prossimi passi
  stanno nel repo (piano con registro, roadmap), non solo in chat o nella memoria dell'assistente.

## Flusso per ogni richiesta nuova (regola dell'utente, 11/11/2026)
Sei fasi in ordine; idea e spec finiscono con un ok esplicito del capo (l'utente), il piano lo approva Carlo, la
sessione di progettazione (decisione del capo del 05/12/2026).
Dettagli: `docs/ottimizzazione/processo-di-lavoro.md`.
1. **Idea:** domande di chiarimento con opzioni e una consigliata; si esplora il codice.
2. **Riuso:** progetto, `third_party/`, online senza limiti di fonte (`docs/riuso/`). Nessuna dipendenza nuova:
   si copia e si adatta, licenza annotata (regola in «Riuso open source»). Eccezioni approvate: `model2vec` per l'affinità in locale (11/11/2026),
   Leaflet (BSD-2, copiato) per la mappa degli annunci (12/11/2026) e Leaflet.markercluster (MIT, copiato, 05/12/2026), `pytest-xdist` (MIT) solo come dipendenza di
   sviluppo per `check.sh` (03/12/2026). Un'eccezione nuova si chiede.
3. **Spec** in `docs/superpowers/specs/`, con le scelte dell'utente e i pezzi di riuso; solo dopo domande e ok.
4. **Piano:** tappe con una PR ciascuna e registro di avanzamento; lo approva Carlo.
5. **Esecuzione:** la sessione principale fa da regia: ogni tappa va a un subagent nuovo in un worktree, con un
   incarico chiuso. Agenti in parallelo solo su file disgiunti. Una PR unita a `main` per tappa, dopo un
   ricontrollo della CI e, se tocca il codice dell'app, una revisione indipendente del diff (03/12/2026).
   Le sessioni di regia si avviano con `scripts/avvia-regia.sh` e seguono `docs/ottimizzazione/regia.md`.
6. **Fine:** `check.sh` completo, prova reale, documenti (anche roadmap e architettura), retrospettiva, niente in sospeso.

## Ogni task
1. Da `main` aggiornato, un branch per la task. Leggi la sezione dello spec, il piano della fase
   (`docs/superpowers/plans/`) e `docs/ottimizzazione/errori.md`. Ogni errore nuovo, con la regola che lo evita, va
   in `docs/ottimizzazione/errori-<tappa>.md` (stesse colonne, numero libero) o nella descrizione della PR, mai in
   `errori.md`: le PR in parallelo non si contendono la stessa riga.
2. TDD: prima il test, poi il codice minimo che lo fa passare.
3. Il PC resta libero (decisione dell'utente, 03/12/2026): in locale solo il file di test che si sta scrivendo e
   il lint dei file toccati. `check.sh` e `prepr.sh` li esegue GitHub Actions su ogni PR (dal 07/12/2026: PR
   pronta = Linux con E2E a 3 giri, poi Windows con 1 giro; bozza e push su main solo Linux a 1 giro; mutazioni solo
   su Linux e non in bozza; ogni notte tutta la matrice su main; repo pubblico, minuti gratis). Niente suite né E2E in locale.
4. Commit piccoli e descrittivi; push e verifica in CI (`scripts/attendi-ci.sh <n>`). `mypy.sh`: gli errori di
   tipo non crescono; `scripts/e2e-schemi.sh`: niente schemi fragili negli E2E. Prima del push gira l'hook
   `.githooks/pre-push` (controlli da secondi): si installa con `scripts/installa-hook.sh` e non si salta mai con
   `--no-verify`.
5. Con 8 controlli verdi su 8 la PR si unisce a `main` e il branch si cancella. A fine task `main` locale = GitHub, nessun
   branch o worktree rimasto; `main` resta sempre funzionante e pulito.
6. Aggiorna `docs/roadmap.md` (e `docs/architettura.md` se cambia la struttura); in un blocco in parallelo la riga
   della roadmap e del registro va nella descrizione della PR. La PR di chiusura del blocco riunisce tutto:
   `py -3 -I scripts/riunisci_errori.py` accoda e numera le voci in `errori.md` e cancella i file per tappa. Una procedura ripetibile diventa
   script (`scripts/`) o skill (`.claude/skills/`).

## Stop e prove (contro loop, blocchi e allucinazioni)
- Stesso rosso 3 volte con correzioni diverse → stop e debug sistematico (prima la causa, poi la correzione).
- Due giri senza un test verde in più o un commit → si scrive cosa blocca e si cambia approccio.
- `timeout` sui comandi lunghi; mai `sleep` per aspettare (background e notifica).
- API di librerie e simboli del progetto si verificano (`grep`, tipi installati), mai a memoria.
- «Verde» solo con il numero uscito dal comando.

## Risparmio token
- Struttura prima del corpo: Grep/Glob o `scripts/outline.sh <file>`, poi solo le righe utili (`sed -n A,Bp`).
  Niente riletture di file appena scritti.
- Chiamate indipendenti in una sola risposta; subagent solo per ricerche ampie o lavoro parallelo vero.
- Output dei comandi ridotto (`| tail`, `grep` sugli errori); mai log completi nel contesto.
- L'output costa ~5× l'input: sostituzioni con l'ancora minima, niente riscritture di file interi, PR e risposte
  brevi, niente riassunti di ciò che l'utente vede già. Le spiegazioni lunghe vanno in `docs/`.
- Procedura ripetuta = script, che costa zero ragionamento: commit.sh, sdd.sh, mig.sh, mutate.sh, quick.sh/check.sh,
  prepr.sh, misure.sh (velocità: JS iniziale e richieste).
- Non cambiare modello o livello di ragionamento a metà task (rompe la cache).
- A fine blocco (milestone) `docs/ottimizzazione/<fase>.md`: consumo per task (token dei subagent, chiamate,
  tentativi ripetuti), sprechi e ottimizzazioni, applicate subito a regole, script o skill. Retrospettiva con numeri:
  `python3 -I scripts/token_audit.py <sessione>.jsonl` (Windows: `py -3 -I`) (`docs/ottimizzazione/sessione-token.md`).

## Lingua e codice
- Ciò che l'utente vede è in italiano: interfaccia, messaggi, descrizioni dei comandi, titoli di PR e commit.
  Identificatori nel codice in inglese.
- Backend in `backend/searchjob/<modulo>/` (elenco in `docs/architettura.md`): ogni modulo espone un'interfaccia
  piccola, mai gli interni di un altro modulo. Frontend in `frontend/src/{pages,components,api}`.
- Ruoli AI in `roles/<ruolo>/` (role.yaml, system.md, skills/): nessun prompt nel codice Python.
- File brevi con una sola responsabilità; se cresce troppo si divide.

## Mockup e spec
- Il mockup UI è l'artefatto collegato in cima allo spec principale (`Anteprima UI`); grafica (colori, caratteri,
  componenti) da `docs/design/guida-stile.md`.
- Nel mockup solo ciò che cambia percorso o disposizione (pagine nuove, flussi, schermate usate spesso);
  etichette, campi o interruttori in più su pagine già disegnate restano nello spec.

## Riuso open source
- Prima di un prompt, uno scanner, un template o un componente: mappa in
  `docs/riuso/2026-11-08-progetti-open-source.md`, spesso esiste già in `third_party/`.
- `third_party/` non si importa mai a runtime: il pezzo si porta nel modulo giusto, si adatta e si testa, con in cima
  al file `# Adattato da <progetto>/<percorso>`.
- Licenze (decisione del capo del 07/12/2026, sostituisce quella del 04/12): il codice di qualunque licenza, GPL e
  AGPL comprese, si copia senza un ok per ogni pezzo (SearchJob è AGPL-3.0 dal 05/12/2026). Restano obbligatori la
  riga `# Adattato da <progetto>/<percorso>` in cima al file, `third_party/<progetto>/SOURCE.md` con commit e
  licenza e l'annotazione in `docs/riuso/`.

## Regole non negoziabili
- Nessun testo verso un provider AI cloud senza `privacy.pseudonymize()`.
- I documenti d'identità vanno a un provider cloud solo con conferma esplicita dell'utente, ogni volta (decisione
  dell'utente, 04/12/2026), e non si allegano mai senza conferma dell'utente.
- L'AI non inventa fatti sull'utente: CV e risposte superano la verifica di fedeltà.
- Mai committare `data/`, segreti, chiavi o documenti reali; nei test solo dati finti.
- Nessun campo del profilo o delle preferenze è obbligatorio: un valore vuoto non rompe nulla, e ogni cambiamento
  si testa anche così.
- I test non consumano token: provider finti in `backend/tests/fakes/`.

## Regole dagli errori
Regole Grave o Critico del registro (`docs/ottimizzazione/errori.md`) che nessun controllo automatico fa rispettare;
le altre citano nel registro il test, il lint o lo script che le controlla.
- Nei processi lunghi contatori ed errori restano in variabili locali e si assegnano all'oggetto del database alla
  fine: dopo un commit l'oggetto scade e ciò che vi si accumula si perde (regola 10; il controllo nei test,
  `conftest.py::no_lost_json_changes`, vede solo i percorsi che i test eseguono).
- Ogni modifica a `scripts/controlli_pr.py` o a `scripts/unisci-tappa.sh` (il controllo delle unioni) ha una
  revisione indipendente prima dell'unione (P-3: la #282 unita senza revisione bloccò le unioni).
- Gli hook di `.claude/hooks/` valgono solo in Claude Code: con un altro assistente le stesse regole si seguono a mano
  (elenco in cima a `bash_guard.py` e `stop_guard.py`).
