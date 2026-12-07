# Errori instabile-linkedin: test instabile della revisione LinkedIn

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| IL-1 | `test_invented_facts_are_removed_and_explained` pretendeva che il registro `AgentError` del ruolo contenesse solo `bozza_non_fedele`, ma il registro vive nel database di sessione: `test_cloud_paths.py::test_every_role_gets_the_payload_filtered[revisore_linkedin]` (stesso processo con `pytest -n`) vi lascia `output_fallito`. Falliva a caso, secondo quali file toccavano lo stesso worker | Banale | Test instabile LinkedIn | Un test che asserisce sul contenuto esatto di una tabella condivisa di sessione la svuota prima (per il suo ruolo), senza allentare l'asserzione. Controllo: fixture `_clean_registry` in `tests/profiles/test_linkedin_review.py`, provata con `test_cloud_paths...[revisore_linkedin]` eseguito prima nello stesso processo |
