# Errori della tappa F4 (finestra del collaudo)

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | Script con `print(` per l'output: ruff (T201) lo rifiuta, e il controllo della PR (`grep "print\("` sul diff) lo avrebbe segnalato | Banale | Finestra collaudo F4 | Gli script nuovi scrivono con una funzione `say()` su `sys.stdout`/`sys.stderr`, mai con `print(`. Controllo: ruff T201 e il grep sul diff prima della PR |
