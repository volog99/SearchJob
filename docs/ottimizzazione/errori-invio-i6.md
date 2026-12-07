| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| I6-1 | Combobox: si sceglieva dall'elenco vecchio, prima che il sito lo rifiltrasse, e il clic andava a vuoto (test verde una volta su due) | Medio | Invio I6 | Un elenco che il sito aggiorna in ritardo si legge solo quando smette di cambiare; un test di widget asincrono si ripete più volte prima di dirlo verde (`test_widgets.py`) |
