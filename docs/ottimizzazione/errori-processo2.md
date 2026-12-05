| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | Riscrittura di `scripts/unisci-tappa.sh` con un comando composto (heredoc in `/tmp`, `sed` e `cat >` concatenati): rifiutato dall'isolamento del worktree, un giro perso | Banale | Processo più veloce | Nei worktree degli agenti i file si cambiano con lo strumento Edit, mai con pipeline di shell che scrivono file; i comandi di git restano semplici e separati |
| 2 | `print()` in uno script nuovo di `scripts/`: `ruff` (T201) lo segnala e il controllo dei residui della PR lo cerca | Banale | Processo più veloce | Negli script l'uscita si scrive con `sys.stdout.write` (come gli altri script); controllato da `ruff` (T201) |
