# Errori pulizia-instabili

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| IN-1 | Utente unico: un 401 che si ripete faceva girare l'app senza fine tra «/» e «/login» (la pagina di accesso rientrava da sola). #203 aveva curato il sintomo nel test, che passava solo se coglieva l'indirizzo di passaggio | Medio | Pulizia instabili | Un rientro automatico dopo un errore ha un tetto. Un E2E su un rimando aspetta lo stato in cui l'app si ferma, non un indirizzo di passaggio. Controllo: `robustness.spec.ts` (401) e `sessione-rifiutata.test.ts` |
| IN-2 | Rosso «il profilo nuovo non compare» (run 47760103258): la POST ha risposto dopo oltre 6 s e nel registro del server non c'era nulla che dicesse chi teneva fermo il database | Medio | Pulizia instabili | Le scritture tenute aperte oltre 3 s si registrano (`core/slow_writes.py`, test `test_slow_writes.py`); al prossimo rosso si legge `server.log` prima di ogni ipotesi |
