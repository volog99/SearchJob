| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| F3b-1 | Un test unitario di `keydown` su textarea sembrava passare, ma React lanciava un errore interno in happy-dom prima del gestore: il test non provava nulla | Medio | Finestra collaudo F3b | I tasti su campi di testo si provano nell'E2E (`frontend/tests/collaudo.spec.ts`); un test «non cambia nulla» si accompagna sempre a uno che cambia qualcosa |
| F3b-2 | Una scorciatoia del modulo non partiva: dopo «Inizia prova» il fuoco restava fuori dal modulo | Banale | Finestra collaudo F3b | Una scorciatoia di un modulo richiede che il fuoco entri nel modulo all'apertura: lo prova `frontend/tests/collaudo.spec.ts` (preme «1» subito dopo «Inizia prova») |
