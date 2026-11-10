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
| Totale | ~220 | ~750k | |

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
