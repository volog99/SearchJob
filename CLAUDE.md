# SearchJob — regole per lo sviluppo

Tool personale di ricerca lavoro con AI, in locale. Il design è in
`docs/superpowers/specs/2026-11-08-searchjob-design.md`: è la fonte di verità e va letto prima di ogni
task di sviluppo, ma solo nelle sezioni che servono.

## Flusso per ogni richiesta nuova (regola dell'utente, 11/11/2026)
Sei fasi, in quest'ordine; idea, spec e piano finiscono con un ok esplicito dell'utente. Dettagli e passi
tecnici in `docs/ottimizzazione/processo-di-lavoro.md`.
1. **Sviluppo dell'idea:** domande di chiarimento con opzioni e una consigliata; si esplora il codice.
2. **Ricerca del materiale di riuso:** progetto, `third_party/`, online senza limiti di fonte
   (`docs/riuso/`). Nessuna dipendenza nuova: si copia e si adatta, licenza annotata.
   Eccezioni approvate dall'utente: `model2vec` per l'affinità in locale (11/11/2026),
   Leaflet (BSD-2, copiato nel progetto) per la mappa degli annunci (12/11/2026). Un'eccezione nuova si chiede.
3. **Spec:** in `docs/superpowers/specs/`, con le scelte dell'utente e i pezzi di riuso.
4. **Piano:** tappe con una PR ciascuna e registro di avanzamento; si aspetta l'approvazione.
5. **Esecuzione:** il coordinatore esegue le tappe direttamente, una PR unita a `main` per tappa.
6. **Progetto finito:** `check.sh` completo, prova reale, documenti, retrospettiva, niente in sospeso.

## Stop e prove (contro loop, blocchi e allucinazioni)
- Stesso rosso 3 volte con correzioni diverse → stop e `superpowers:systematic-debugging`.
- Due giri senza un test verde in più o un commit → si scrive cosa blocca e si cambia approccio.
- `timeout` sui comandi lunghi; mai `sleep` per aspettare (background e notifica).
- API di librerie e simboli del progetto si verificano (`grep`, tipi installati), mai a memoria.
- «Verde» solo con il numero uscito dal comando; prima della PR `scripts/prepr.sh`.

## Flusso di lavoro di ogni task
1. Parti da `main` aggiornato e crea un branch per la task.
2. Leggi la sezione dello spec e il piano della fase (`docs/superpowers/plans/`) che riguardano la task.
   Rileggi anche `docs/ottimizzazione/errori.md` e aggiungi lì ogni nuovo errore con la regola che lo evita.
3. Scrivi prima il test (TDD), poi il codice minimo che lo fa passare.
4. Prima del commit esegui i controlli rapidi: test del modulo toccato e lint.
5. Fai commit piccoli e descrittivi (in italiano o inglese, ma sempre coerenti).
6. Apri la PR. A task finita, con i test verdi, uniscila a `main` e cancella il branch.
   `main` deve restare sempre funzionante e pulito.
7. Se la task ha richiesto una procedura ripetibile, aggiorna o crea una skill in `.claude/skills/`.

## Lingua
- Tutto ciò che l'utente vede è in italiano: messaggi, descrizioni dei comandi, titoli di PR e commit.

## Risparmio token
- Cerca con Grep o Glob prima di leggere, e leggi solo le righe che servono (offset/limit).
- Non rileggere file appena scritti o modificati.
- Raggruppa in una sola risposta le chiamate indipendenti tra loro.
- Usa i subagent solo per ricerche ampie o lavoro parallelo vero, non per una lettura sola.
- Risposte brevi: niente riassunti di ciò che l'utente vede già.
- Le spiegazioni lunghe vanno nei documenti (`docs/`), non ripetute in chat.
- Struttura prima del corpo: `scripts/outline.sh <file>`, poi solo le righe che servono (`sed -n A,Bp`).
- Procedura ripetuta = script (`scripts/`): commit.sh, sdd.sh, mig.sh, mutate.sh, quick.sh/check.sh,
  prepr.sh (prima della PR, con mypy.sh: gli errori di tipo non crescono), misure.sh (velocità: JS iniziale e richieste).
  Uno script costa zero token di ragionamento; scriverlo una volta è meglio che ripeterlo a mano.
- L'output costa ~5× l'input: niente riscritture di file interi, sostituzioni con l'ancora minima, PR e
  risposte brevi. Non cambiare modello o livello di ragionamento a metà task (rompe la cache).
- Retrospettiva con numeri: `python3 -I scripts/token_audit.py <sessione>.jsonl` (vedi `docs/ottimizzazione/sessione-token.md`).

## Consumo token e ottimizzazione per blocco
- Durante una task usa `scripts/quick.sh`; `scripts/check.sh` (con E2E) una sola volta a fine task.
- Riduci sempre l'output dei comandi (`| tail`, `grep` sugli errori); mai log completi nel contesto.
- Alla fine di ogni blocco (milestone) aggiorna `docs/ottimizzazione/<fase>.md`:
  - consumo di ogni task: token dei subagenti, numero di chiamate, tentativi ripetuti;
  - sprechi trovati e ottimizzazioni applicate.

  Applica subito le ottimizzazioni a regole, script o skill.

## Convenzioni di codice
- Backend in `backend/searchjob/<modulo>/` (moduli: core, privacy, ai, profiles, documents, cv,
  jobs, applications, mail, assistant, settings, catalog, quicksearch). Ogni modulo espone un'interfaccia piccola;
  non si importano gli interni di un altro modulo.
- Frontend in `frontend/src/{pages,components,api}`. Il testo dell'interfaccia è in italiano.
- Identificatori nel codice in inglese, testi per l'utente in italiano.
- I ruoli AI vivono in `roles/<ruolo>/` (role.yaml, system.md, skills/). Non mettere prompt dentro
  il codice Python.
- File brevi e con una sola responsabilità: un file che cresce troppo va diviso.

## Mockup e spec di nuove funzioni
- Il mockup UI è l'artefatto collegato in cima allo spec principale (`Anteprima UI`).
- La grafica (colori, caratteri, componenti) segue `docs/design/guida-stile.md`.
- Nel mockup si disegna solo ciò che cambia il percorso o la disposizione di una pagina (pagine nuove,
  flussi, schermate usate spesso). Etichette, campi o interruttori in più su pagine già disegnate
  restano solo nello spec.
- Ogni spec di funzione nuova va in `docs/superpowers/specs/`; si scrive solo dopo le domande di chiarimento
  e l'ok esplicito dell'utente.

## Riuso da progetti open source
- Prima di scrivere un prompt, uno scanner, un template o un componente, controlla la mappa in
  `docs/riuso/2026-11-08-progetti-open-source.md`: probabilmente esiste già in `third_party/`.
- `third_party/` non si importa mai a runtime: si porta il pezzo nel modulo giusto, si traduce o
  si adatta, si testa.
- In cima al file di destinazione aggiungi il commento `# Adattato da <progetto>/<percorso>`.

## Regole non negoziabili
- Nessun testo verso un provider AI cloud senza passare da `privacy.pseudonymize()`.
- I documenti d'identità non vanno mai al cloud e non si allegano mai senza conferma dell'utente.
- L'AI non inventa fatti sull'utente: CV e risposte devono superare la verifica di fedeltà.
- Mai committare `data/`, segreti, chiavi o documenti reali. Nei test si usano solo dati finti.
- Nessun campo del profilo o delle preferenze è obbligatorio: un valore vuoto non deve rompere
  nulla, e ogni cambiamento va testato anche con questo caso.
- I test non consumano token: si usano i provider finti in `backend/tests/fakes/`.
