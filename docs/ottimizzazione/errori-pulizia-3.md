# Errori pulizia-3: robustness 401

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 3-1 | `waitForURL(/\/login/)` dopo un 401 falliva a caso con `net::ERR_ABORTED; maybe frame was detached?`: `logout()` fa `window.location.href`, una navigazione vera che interrompe l'attesa del «load» (#205, #187) | Medio | Pulizia 3 | Dopo un logout o un 401 si usa `expect(page).toHaveURL`, non `waitForURL`. Controllo: nessuno automatico (un grep su `/login` darebbe falsi positivi sui rimandi del router). [scritta: nessun controllo automatico senza falsi positivi] |
