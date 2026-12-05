# Errori della tappa E3

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 692 | Script di sostituzione con stringhe Python non grezze: le sequenze di una regex sono diventate caratteri di controllo (backspace) dentro il hook e due test | Banale | E3 errori | Testo con barre rovesciate solo con Edit o Write; nei sorgenti niente caratteri di controllo. Controllo: `backend/tests/test_error_rules_repo.py::test_no_control_characters_in_the_sources` |
