# Errori della tappa E2

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 691 | Ricorrenza della 624: script di sostituzione con barre rovesciate in un heredoc, le sequenze di escape dentro il codice scritto sono state dimezzate e il hook appena creato non compilava la sua regex (visto dal test) | Banale | E2 errori | Testo con barre rovesciate solo con Edit o Write. Controllo: `.claude/hooks/bash_guard.py` |
