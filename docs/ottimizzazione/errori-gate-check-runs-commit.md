# Errori gate-check-runs-commit

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | `unisci-tappa.sh` leggeva solo il `statusCheckRollup` della PR: un lancio completo a mano (`workflow_dispatch`) verde sullo stesso commit di testa stava in un'altra suite e non contava, così la #261, provata con una prova più severa, non si poteva unire (08/12/2026). | Medio | Gate di unione | `controlli_pr.py esito` somma ai controlli del rollup i check-run del commit di testa (`gh api commits/<sha>/check-runs`): solo GitHub Actions, solo lo stesso sha, solo i controlli pesanti conclusi, corsa più recente per nome, stato peggiore vince; se `gh api` fallisce vale il solo rollup. Test: `backend/tests/scripts/test_controlli_pr.py::test_dispatch_with_three_rounds_on_same_head_satisfies_the_gate`, `test_dispatch_green_on_another_sha_does_not_count`, `test_newer_red_dispatch_beats_older_green_of_same_name`, `test_gh_api_failure_falls_back_to_the_rollup_alone`. |
