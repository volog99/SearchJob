# Errori delle rifiniture fonti-mappa

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 734 | `defaultViewTransition: true` animava anche i cambi dei soli parametri dell'URL (scelta di un annuncio): durante la View Transition il browser non consegna i clic, e il clic subito dopo si perdeva (`mappa.spec.ts` instabile, PR #124). Causa ricavata da log, schermata e codice, non riprodotta | Medio | fonti-mappa rifiniture | Un passaggio animato parte solo se cambia la pagina (`lib/pageTransition.ts`). Controllo: `tests/unit/passaggio-pagina.test.ts` e il conteggio dei passaggi in `mappa.spec.ts` |
| 735 | `main` rossa dopo #127 (`lezioni/frontend.md` a 16 righe): nelle PR di soli documenti la CI salta il job «Backend», dove stanno `test_lezioni.py` e gli altri test che leggono i documenti. Non è stato un rosso ignorato: il test non è mai partito | Grave | fonti-mappa rifiniture (blocco: chiusura #127) | Il job «Documenti» esegue `tests/scripts` e `test_error_rules_repo.py` su ogni PR. Controllo: `test_ci_workflow.py::test_documents_job_runs_the_tests_that_read_documents` |
