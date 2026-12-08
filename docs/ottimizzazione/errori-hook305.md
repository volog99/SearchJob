| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | La CI della #293 è stata rossa per un suffisso casuale corto in un test (regola 305): il controllo girava solo con pytest, in CI, e non prima del push | Banale | Residui, tappa 7 | `.githooks/pre-push` lancia la funzione della regola 305 sui file di test cambiati. Controllo: `backend/tests/scripts/test_prepush_hook.py::test_changed_test_file_with_short_random_suffix_blocks` |
