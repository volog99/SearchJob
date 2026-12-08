# Errori prepush

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | 15 esecuzioni CI rosse su 41 nelle PR (08/12/2026) per controlli da pochi secondi (registro degli errori, ruff, `MAPPA.md`) che costavano circa 28 minuti di CI e un giro di correzione ciascuno | Medio | Processo | Hook `pre-push` versionato: controlli da secondi in locale prima di ogni push, installato con `scripts/installa-hook.sh`, mai saltato con `--no-verify`. Controllo: `.githooks/pre-push` e `backend/tests/scripts/test_prepush_hook.py` |
