# Errori pull-dopo-unione

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | `scripts/unisci-tappa.sh` univa la PR, poi `git checkout main` e `git pull --ff-only` giravano nella cartella e sul branch di chi lanciava lo script (un worktree): il checkout falliva perché main era aperto nel checkout principale e il pull andava sul branch della tappa, «non fast-forward». Capitato 3 volte su 3 il 07/12/2026, ogni volta pull a mano. | Medio | Pull dopo unione | Dopo l'unione si aggiorna il main del worktree principale (`git -C <principale> fetch` + `merge --ff-only`), mai in cwd e mai con reset; con commit locali propri non si tocca e si dice, uscita 0 perché l'unione è già avvenuta. Controlla `backend/tests/scripts/test_unisci_tappa.py::test_main_two_commits_behind_is_updated_and_exit_ok` e i due `test_main_*` vicini (da worktree, in ritardo di 2 commit, con commit propri). |
