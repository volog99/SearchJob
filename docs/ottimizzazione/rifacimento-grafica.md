# Rifacimento grafica — consumo e ottimizzazioni (fase di spec e mockup, 2026-11-10)

Un solo subagente (art director) ha fatto audit, ricerca, spec e mockup; nessun codice dell'app toccato.

## Consumo (stime, un'unica sessione compattata una volta)

| Blocco | Chiamate | Token (circa) | Note |
|---|---|---|---|
| Fase 0 · audit con screenshot «prima» | ~25 | 60k | 47 PNG via uno script Playwright in Node (mai gli strumenti MCP) |
| Fase 1 · ricerca di riuso | ~15 | 40k | WebFetch su npmjs rifiutato (403): usare jsdelivr |
| Fase 2 · spec | ~20 | 90k | la tabella dei contrasti è generata da `contrasti.mjs`, non scritta a mano |
| Fase 3 · mockup (15 tavole) | ~45 | 150k | 14 tavole generate da un unico `gen.mjs`; Pannello scritto a mano |
| Fase 4 · decisioni, guida di stile, piano | ~20 | 60k | spec aggiornata con `head`/`sed -n`/`cat` in un file nuovo e `cp` (il sandbox del worktree rifiuta `sed Nr`, variabili e comandi composti) |
| M1 · fondamenta e token (sessione a parte, compattata una volta) | ~95 | ~350k | T1.3 fatta con un solo script Python su 30 file (niente Edit uno per uno); 47 schermate «dopo» con `screenshot.mjs`, guardate solo per 9 pagine chiave; E2E rifatti 3 volte per le variabili dell'ambiente di prova (regola 203) |
| M2 · componenti base e tavola `/componenti` (sessione a parte, compattata una volta) | ~140 | ~420k | 4 commit di codice da un solo giro di lettura; test DOM con `@happy-dom/global-registrator` e orologio finto (niente Playwright per CountUp/Phases). Sprechi: suite E2E in background uccisa per RAM bassa (17 file crollati, rifatti a blocchi di 4-5 in primo piano); 4 rossi preesistenti dimostrati su `main` con `git checkout origin/main -- frontend/src` nello stesso ambiente; 4 tentativi su regex/formatter/tipi (regole 204-207) |
| M3 · sistema di stato e guscio (sessione a parte, compattata una volta) | ~130 | ~450k | 9 componenti/hook nuovi e 5 test DOM scritti prima del codice; un solo `verifica-m3.mjs` Playwright per i 7 segnali (27 controlli) invece di guardare screenshot; E2E in 4 blocchi da 5 file, 3 giri di correzione (focus di ritorno, «Salvato alle» nelle impostazioni, barra fissa che copriva i campi); sprechi: venv del backend assente nel worktree (uno start fallito), 4 giri sullo script di verifica per heredoc/CRLF e `source` rifiutato dal sandbox |
| M4 · barra laterale, accesso e Pannello (sessione a parte, compattata una volta) | ~125 | ~420k | 3 file di test DOM scritti prima del codice (barra, accesso, Pannello) e un `verifica-m4.mjs` con 60 controlli (3 modi della barra, cassetto con Esc e fuoco, tastiera, accesso errato, Pannello vuoto/dati/500, 20 pagine a 900 px); E2E in 3 blocchi da 4-5 file, un solo giro di correzione (fuoco di ritorno, etichette in modo icone). Sprechi: venv assente (regola 212), profilo assente dopo `--fresh` (regola 213), 6 comandi rifiutati dal sandbox (heredoc, `python -c`, `$(cat …)`, `git -C .`) rifatti con Edit o percorsi letterali |
| M5 · Annunci, Fonti e Candidature (sessione a parte, compattata una volta) | ~150 | ~480k | 2 file di test DOM scritti prima del codice (riga+pannello, ricerca in corso, 4 viste, vuoto/errore) e un `verifica-m5.mjs` con 66 controlli (pannello a 1366 e Sheet a 390, Esc e frecce, filtri, ricerca simulata con `page.route`, 4 viste con URL, 500 + «Riprova», vuoto, niente overflow); E2E in 3 blocchi da 5 file, 2 giri di correzione (locator doppi riga+pannello, menu con linguette, «Scarica Excel» a elenco vuoto). Sprechi: 422 nella console per id finti non UUID (regola 220), overflow a 390 trovato solo con uno script di discesa nel DOM (regola 219), `bun install` mancante nel worktree (regola 216), `/annunci` convertito in percorso da Git Bash (regola 221) |
| M6+M7 · Profilo, Crea CV, Preferenze, pagine restanti e verifica finale (sessione a parte, compattata una volta) | ~200 | ~650k | 4 file di test DOM scritti prima del codice (autosalvataggio Preferenze, /cv senza scorrimento a 390, vuoto/errore/«Riprova» delle pagine M7, grep anti-AI) e un `verifica-m6m7.mjs` con 39 controlli + tabella di tutte le route a 1366/900/390; E2E completa in 6 giri da 5–11 file, 3 correzioni (etichetta «inserito da te» accorciata per sbaglio, `dashboard:82` rosso da M5, `settings:134` intermittente). Sprechi: `bun run lint --unsafe` ha riscritto i fine riga di 330 file e tolto gli `!important` (regola 222, ~60k token per capirlo e rimediare); 500 simulato sull'URL sbagliato di /contatti (regola 226); overflow a 390 scoperto solo dalla verifica finale (regola 225) |
| Totale | ~965 | ~3.170k | |

## Sprechi trovati e regole applicate

- Le tavole scritte una per una costano 5× rispetto a un generatore: cornice (menu, intestazione, piè di pagina)
  scritta una volta sola e corpi come stringhe. Regola: con più di 3 tavole simili si scrive prima il generatore.
- Gli screenshot si guardano solo dopo il controllo automatico (`shots-all.mjs`: scorrimento orizzontale, testi
  tagliati, altezza); si aprono solo le immagini con un dubbio di disposizione, non tutte.
- Il reset `.sj button{border:0;padding:0}` batteva `.btn` per specificità: i pulsanti `<button class="btn">` uscivano
  senza bordo né altezza. Regola: le classi dei componenti si scrivono con il prefisso del tema (`.sj .btn`).
- L'Artifact del tipo «Design» vuole `root` sotto la cartella di lavoro e `file_path` risolto dalla cartella di
  lavoro (non da `root`): i file del mockup vanno in `<worktree>/.claude/tmp-mock/`, mai committati, cancellati a fine task.
- Nel sandbox del worktree gli heredoc e le variabili davanti a `node` vengono rifiutati: contenuto con il tool
  Write, poi `cat a >> b` con percorsi assoluti; i cicli si mettono in uno script `.mjs`.
- (M6+M7) Mai `biome check --write --unsafe` su tutto il repo in un checkout Windows: riscrive i fine riga e applica
  correzioni «unsafe» (gli `!important` spariscono). Lint sui soli file toccati e `git diff -w --stat` per il diff vero.
- (M6+M7) La suite E2E si lancia da uno script che scrive il log su file e stampa solo le righe «N) …» e il riepilogo:
  un blocco da 10 file costa 4 righe di contesto invece di 300.
- (M6+M7) Prima di simulare un 500 con `page.route`, leggere l'URL vero in `src/client/sdk.gen.ts`: un glob sbagliato
  lascia passare la risposta vera e il controllo «fallisce» per il motivo sbagliato.
- (M6+M7) Gli stati vuoto/errore/«Riprova» delle pagine piccole si provano in un solo test DOM parametrico
  (`pagine-m7.test.tsx`), non con un E2E per pagina: stesso valore, un decimo del tempo.
- (M6+M7) Quando una milestone toglie un testo visibile, grep nei test E2E nello stesso commit (regola 227).
