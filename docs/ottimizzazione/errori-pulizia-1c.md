# Errori pulizia-1c: versione personale, 5 Banali del giro 2

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1c-1 | Blocco scaduto rubabile: due giri leggono lo stesso numero morto, il secondo rinomina e cancella il blocco appena preso dal primo | Medio | Pulizia 1c | Dopo ogni rinomina «di presa» si rilegge ciò che si è preso: se non è più quello letto prima, si rende (test con `VP_PAUSA_BLOCCO`) |
| 1c-2 | `recover()` rimandava indietro i file di una prima generazione già finita (Ctrl+C prima di cancellare il registro) | Medio | Pulizia 1c | Una fase finita si riconosce dal suo ultimo effetto (l'indice in `dest`), non solo dal registro |
| 1c-3 | Il ripiego su main valeva anche per un `--ref` scritto a mano: un errore di battitura installava main in silenzio | Medio | Pulizia 1c | Il ripiego vale solo per ciò che il sistema ha salvato (`--ref-salvato`); un valore sbagliato dato dall'utente è un errore |
| 1c-4 | `if errorlevel 5` nel .bat vale per ogni codice da 5 in su (127, 130): «interrotto a metà» falso | Basso | Pulizia 1c | In batch si controlla prima il codice più alto: `errorlevel N` è «N o più» |
| 1c-5 | Commenti che dichiaravano macOS per script che usano `mv -T` e `stat -c` | Basso | Pulizia 1c | Le piattaforme dichiarate sono quelle provate: Windows, più Linux per la CI |
