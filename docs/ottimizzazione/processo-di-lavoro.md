# Processo di lavoro: qualità, velocità, token (11/11/2026)

Regole operative per ogni tappa, nate dalla ricerca qui sotto e dagli errori 1–240 di `errori.md`.
Complementare a `sessione-token.md` (che resta valido): qui solo ciò che è nuovo o va reso obbligatorio.

## 0. Le sei fasi (regola dell'utente, 11/11/2026)
Ogni richiesta nuova passa da queste fasi, in quest'ordine. Idea, spec e piano finiscono con un ok
esplicito dell'utente; dall'esecuzione si procede da soli fino alla fine, fermandosi solo per un blocco vero.

1. **Sviluppo dell'idea**
   - skill `superpowers:brainstorming`; esplorazione mirata del codice (`grep`, `outline.sh`);
   - domande di chiarimento con opzioni e una consigliata, una alla volta;
   - uscita: scelte dell'utente scritte, nessun codice.
2. **Ricerca del materiale di riuso** (`docs/riuso/<data>-<nome>.md`)
   - cosa: file, codice, funzioni, prompt, template, dati, test, progetti interi da cui partire;
   - dove, in ordine: il progetto stesso (`grep`), `third_party/` e la mappa in `docs/riuso/`, poi online,
     senza limiti di fonte (repository, gist, esempi, documentazione, progetti interi);
   - per ogni pezzo si annota la licenza (o «nessuna») come informazione, non come filtro;
   - **nessuna dipendenza nuova:** il materiale si copia e si adatta nel modulo giusto, con
     `# Adattato da <progetto>/<percorso>` e la licenza annotata; niente nuovi pacchetti a runtime, niente
     import da `third_party/`, niente servizi esterni;
   - per ogni pezzo: cosa fa risparmiare (ore, righe, token), quanto va adattato, rischi;
   - uscita: elenco dei pezzi scelti, che lo spec e il piano citano.
3. **Spec** (`docs/superpowers/specs/<data>-<nome>-design.md`)
   - obiettivo, scelte dell'utente, comportamento, dati, casi limite (campo vuoto sempre), privacy;
   - mockup solo se cambia il percorso o la disposizione di una pagina (`docs/design/guida-stile.md`);
   - uscita: ok dell'utente.
4. **Piano di sviluppo** (`docs/superpowers/plans/<data>-<nome>.md` + registro `-avanzamento.md`)
   - skill `superpowers:writing-plans`; per ogni tappa i pezzi di riuso da portare; tappe piccole, una PR ciascuna, con le voci verificabili;
   - per ogni tappa: file toccati, test da scrivere, rischi, controlli finali;
   - comando di ripresa (`/avvia-lavoro` o simile) che legge il registro;
   - uscita: ok dell'utente.
5. **Esecuzione del piano** — per ogni tappa:
   1. `main` aggiornato, branch della sessione; briefing a cascata (sezione 3);
   2. per ogni voce: test rosso → correzione minima → test verde → lint (`&&`), con i tetti della sezione 1;
   3. a fine gruppo `scripts/quick.sh` e commit con `scripts/commit.sh`;
   4. a fine tappa: E2E una volta, controllo pre-PR del diff, revisione leggera, consumi e errori nuovi
      in `docs/ottimizzazione/errori-<tappa>.md` (o nella descrizione della PR), mai in `errori.md`;
   5. PR in italiano, unione squash a `main` con i test verdi, ripartenza da `main`, registro aggiornato;
   6. procedura ripetuta → script o skill, subito.
6. **Progetto finito**
   - `scripts/check.sh` completo su `main`; prova reale dell'app sui flussi nuovi;
   - documenti aggiornati (spec con lo stato, guida utente se cambia l'uso);
   - retrospettiva con numeri (`scripts/token_audit.py`), regole nuove in `CLAUDE.md`/skill;
   - registro chiuso, branch puliti, nessuna PR aperta; riepilogo all'utente in poche righe;
   - la PR di chiusura del blocco riunisce gli errori (`scripts/riunisci_errori.py`: accoda, numera, cancella i
     file per tappa; le voci rimaste nelle descrizioni delle PR si copiano prima in un file per tappa), le righe di
     registro e roadmap scritte nelle descrizioni delle PR, e i token per tappa (`scripts/token_audit.py`, una riga
     per subagent).

## 1. Stop e tetti (contro loop e blocchi)
- **Regola dei 3 tentativi:** lo stesso test o comando rosso per 3 volte di fila con correzioni diverse →
  stop, skill `superpowers:systematic-debugging` (riprodurre, isolare, ipotesi scritta), non un quarto
  tentativo a caso.
- **Nessun progresso = stop:** due giri consecutivi senza un test in più verde o un commit → si scrive in
  una riga cosa blocca e si cambia approccio (o si chiede all'utente se la scelta è sua).
- **Tempo massimo per comando:** `timeout` esplicito sui comandi lunghi (`quick.sh` 300 s, `e2e.sh`
  900 s, installazioni 600 s). Un comando che supera il tetto si indaga, non si rilancia uguale.
- **Mai `sleep` per aspettare:** i comandi lunghi vanno in background e si aspetta la notifica; per una
  condizione esterna si usa un ciclo con `until` e un tetto.
- **Un errore che torna** (stesso messaggio due volte nella stessa tappa) va scritto subito, non a fine tappa,
  nel file `errori-<tappa>.md` della tappa.
- **Niente conflitti fra PR parallele** (dal 03/12/2026): 59 giri di CI su 85 del blocco «otto funzioni» partivano
  da un'unione di `main` causata da `errori.md`, registro e roadmap. Ogni tappa scrive solo file suoi; i documenti
  comuni li aggiorna la PR di chiusura. La pagina «Errori» dell'app legge solo `errori.md`.

## 2. Prove, non memoria (contro le allucinazioni)
- **API esterne:** prima di usare una funzione di una libreria si controlla la versione installata
  (`grep` in `node_modules/<pkg>/*.d.ts` o `python -c "import x; help(x.y)"`), non si va a memoria.
- **Simboli del progetto:** prima di chiamare una funzione interna, `grep -n "def nome\|function nome"`;
  mai nomi di file, route o campi dedotti.
- **«Fatto» solo con l'output:** ogni affermazione di verde riporta il numero dal comando
  (`N passed`), mai «dovrebbe passare».
- **Rapporto contro diff:** il coordinatore confronta le voci dichiarate con `git diff --stat
  origin/main..HEAD`; una voce senza file toccati né test è «non fatta».
- **Test che non si piegano:** vietato modificare un'asserzione per far passare un test senza scriverne il
  motivo nel commit; un test esistente che diventa rosso fissa una scelta di progetto (regola 231).

## 3. Token
- **Briefing a cascata:** a inizio tappa si leggono solo, in quest'ordine, la sezione del piano, le voci
  del rapporto, le ultime 15 righe di `errori.md`; il resto solo se serve, sempre con `grep` prima.
- **Output a dieta:** ogni comando con output potenzialmente lungo finisce con `| tail -n 20` o
  `| grep -E "FAIL|Error|passed|failed"`; nei test `-q`/`--reporter=dot`.
- **Test mirati durante il lavoro:** solo il file di test toccato (`pytest path::test`, `vitest run
  file`); `quick.sh` a fine gruppo, E2E a fine tappa.
- **Niente rielaborazioni:** non si rilegge un file appena scritto; non si riassume in chat ciò che è nel
  diff o nei documenti; risposta finale di tappa ≤ 5 righe.
- **Contesto stabile:** stesso modello e stesso livello di ragionamento per tutta la tappa (cache);
  hook e CLAUDE.md senza testo verboso (si caricano a ogni turno), i dettagli nelle skill.

## 4. Velocità
- **Chiamate indipendenti insieme** in un solo messaggio (letture, `grep`, controlli git).
- **Regia e subagent nuovi** (dal 03/12/2026, sostituisce «coordinatore = esecutore»): la sessione principale
  non legge log né file interi. Ogni tappa va a un subagent nuovo in worktree, mai a un agente riusato: un agente
  longevo accumula contesto e perde dettagli quando viene compattato. Lo stato vero sta nel repo. Incarico con
  obiettivo, file vietati, nome del file `errori-<tappa>.md`, stop dopo 3 rossi uguali e consegna con numeri.
  Agenti in parallelo solo su file disgiunti.
- **Verifiche in CI, PC libero:** in locale solo il test TDD e il lint; il resto su GitHub Actions. Il coordinatore
  ricontrolla una volta `gh pr checks`; revisione indipendente (solo il diff, Sonnet se piccolo) solo per codice
  dell'app. Niente controlli che non cambiano la decisione. Tempi misurati in `velocita-sviluppo.md`.
- **Revisione in parallelo alla CI** (03/12/2026): la revisione indipendente parte appena la PR è aperta, non dopo il verde.
- **Unione senza riallineare:** una PR CLEAN (nessun conflitto) con 8 controlli su 8 si unisce subito, senza aggiornarla a `main`.
- **Riallineamento una PR alla volta:** dopo un'unione si riallinea solo la prossima da unire, non tutte (ogni riallineamento costa un giro di CI).
- **Incarico con le domande della revisione** (04/12/2026, estrazione locale): 5 giri correttivi su 4 tappe sono
  costati ~260k token. L'incarico di una tappa d'app rimanda all'autorevisione della skill `searchjob-dev` (Fine
  milestone) e alle voci di `errori-<tappa>.md` delle tappe precedenti dello stesso blocco: l'esecutore le
  controlla prima della PR, la revisione indipendente cerca il resto.
- **Prove che usano il cloud** (04/12/2026): le chiavi stanno nella cassaforte cifrata, quindi uno script di prova
  non può usarle. Nel piano una prova con un provider cloud si scrive come prova dall'app con la cassaforte aperta
  dall'utente, oppure si sostituisce con un modello locale; non si rimanda di tappa in tappa.
- **Bozze delle PR con il nome della tappa** (`pr-<tappa>.md`): la cartella temporanea è condivisa tra i subagent
  e un `pr.md` comune ha sovrascritto la descrizione di #41.
- **Procedura alla seconda ripetizione = script** (`scripts/`), alla terza = skill.
- **Registro aggiornato dopo ogni PR**, così una ripresa o una compattazione non rifà lavoro.

## Risparmio della regia (04/12/2026)
Dopo l'estrazione locale la regia ripeteva a ogni incarico le stesse regole e gli stessi comandi `gh`. Ora:
- **Contesto corto:** una sessione nuova a ogni blocco o piano, che riparte da `docs/roadmap.md` e dal registro
  di avanzamento (lo stato vero sta nel repo, non nella chat).
- **Incarichi brevi:** l'incarico di una tappa dice solo tappa, sezioni di spec/piano e file da non toccare;
  le regole fisse stanno negli agenti di `.claude/agents/`: `esecutore-tappa` (opus, dal branch alla PR con CI
  verde, non unisce), `revisore-pr` (sonnet, sola lettura, max 12 righe, parte appena la PR è aperta),
  `ricercatore-riuso` (sonnet, tabella con licenze in `docs/riuso/`). I file da non toccare si confrontano prima
  con la colonna «File» della tappa nel piano: un file della tappa non è mai vietato (errore 650, provider AI liberi).
- **Modelli (dal 05/12/2026):** esecuzione delle tappe con sonnet (`.claude/agents/esecutore-tappa.md`); la regia
  passa `model: "opus"` per le tappe segnate «complessa» nel piano (sicurezza, privacy, migrazioni, concorrenza).
  Revisione indipendente delle PR con opus; ricerche con sonnet.
- **Due script al posto dei comandi ripetuti:** `scripts/pr-stato.sh <n>` (una riga: head, mergeable, controlli
  verdi, saltati, rossi e in corso) e `scripts/unisci-tappa.sh <n>` (merge squash solo con 8 su 8, o con i job pesanti
  saltati per una PR di soli documenti; un solo rilancio se un solo controllo è rosso, con il test annotato in
  `instabili.md`; `pull --ff-only`, pulizia di worktree `agent-*` e branch locali già uniti; non tocca worktree
  sporchi o non uniti).
- **CI per tipo di modifica:** le PR di soli documenti (`docs/**`, `.claude/**`, `.md` fuori da `roles/`, `backend/`,
  `frontend/`…) eseguono solo «Tipo di modifica» e «Documenti»; push su `main` e avvio a mano eseguono tutto.
- **Misura:** token per tappa nella retrospettiva (`scripts/token_audit.py`); l'obiettivo è meno token di regia per
  tappa rispetto all'estrazione locale.

## 5. Qualità
- Ordine fisso per voce: test rosso → correzione minima → test verde → lint, con `&&`.
- Voci di sicurezza: test di guardia verificato con `scripts/mutate.sh`.
- Prima della PR: `git diff origin/main..HEAD | grep -nE "console\.log|print\(|TODO|debugger|\.only\("`
  deve essere vuoto; poi revisione leggera del diff.
- Campo vuoto sempre testato (regola non negoziabile del progetto).

## Fonti
- [composio.dev — 9 modi per ridurre i token in Claude Code](https://composio.dev/blog/ways-to-cut-token-consumption-in-claude-code)
- [kdnuggets — 7 modi per ridurre i token](https://kdnuggets.com/7-practical-ways-to-reduce-claude-code-token-usage)
- [vantaige.io — 9 schemi di spreco](https://vantaige.io/blog/claude-code-token-waste-9-patterns-fixes-2026)
- [JetBrains — anelli degli agenti AI](https://www.jetbrains.com/pages/ai-agents/architecture/ai-agent-loops/)
- [dev.to — fermare un agente che gira in tondo](https://dev.to/alanwest/how-to-stop-your-llm-agent-from-looping-itself-into-oblivion-27eh)
- [CodeRabbit — guardrail per flussi agentici](https://www.coderabbit.ai/guides/guardrails-for-agentic-coding-workflows)
- [contra.com — integrità dei test nella riparazione autonoma](https://contra.com/community/TgtPAq5W-guardrails-for-autonomous-code-repair-and)
- [tianpan.co — la versione della libreria che l'agente ricorda male](https://tianpan.co/blog/2026-06-01-the-library-version-your-coding-agent-remembers-wrong)
- [undo.io — rilevare le allucinazioni](https://undo.io/resources/detect-mitigate-ai-hallucination/)
