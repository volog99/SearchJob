# Errori della tappa F4 (finestra del collaudo)

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | Script con la stampa diretta di Python per l'output: ruff (T201) la rifiuta e il controllo della PR sul diff la segnala | Banale | Finestra collaudo F4 | Gli script nuovi scrivono con una funzione `say()` su `sys.stdout`/`sys.stderr`, mai con la stampa diretta. Controllo: ruff T201 (`backend/pyproject.toml`) e il controllo sul diff prima della PR |
