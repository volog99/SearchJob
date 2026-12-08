# Errori gate-check-runs-dedup

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | Il controllo dei check-run del commit sommava anche le corse già presenti nel rollup: la #261 risultava «14 su 24» perché `_dedupe` tiene i doppioni dello stesso nome e dello stesso run (08/12/2026). Il test della #282 usava un rollup senza nomi in comune e non lo vedeva. | Medio | Gate di unione | `commit_checks(..., known=rollup)` scarta ciò che il rollup ha già (stesso nome e stesso run). Test: `backend/tests/scripts/test_controlli_pr.py::test_check_run_already_in_the_rollup_is_not_counted_twice`. |
