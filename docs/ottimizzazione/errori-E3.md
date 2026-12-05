# Errori della tappa E3

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 692 | Script di sostituzione con stringhe Python non grezze: le sequenze di una regex sono diventate caratteri di controllo (backspace) dentro il hook e due test | Banale | E3 errori | Testo con barre rovesciate solo con Edit o Write; nei sorgenti niente caratteri di controllo. Controllo: `backend/tests/test_error_rules_repo.py::test_no_control_characters_in_the_sources` |
| 693 | Revisione PR #98: sostituito il testo grezzo con `friendly(exc)` si sono persi il testo tecnico che «Indaga» cerca nel registro («/<tipo>») e il motivo dei rifiuti SMTP, e l'errore generico rimandava a una pagina Errori senza voce | Medio | E3 revisione | Prima di nascondere un testo d'eccezione si cerca chi lo legge (indagine, avvisi) e gli si lascia la riga tecnica nel log. Controllo: `backend/tests/actions/test_actions.py::test_investigation_sees_the_technical_line_of_a_failed_task`, `backend/tests/core/test_errors.py::test_smtp_refusals_say_what_to_check` |
