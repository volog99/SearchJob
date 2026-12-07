| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| I5b-1 | I test nuovi della prima ricetta trovavano la ricetta del sito già alla versione 31, lasciata dai test di prima per l'utente dei test: «nessuna ricetta» non era vero (ripete I5-1) | Banale | Invio I5b | Un test che parte da «nessuna ricetta» cancella tutte le `FormRecipe` all'inizio, non solo la riga della sua fixture (`test_form_run_replay.py::_without_recipe`, `test_form_first_recipe.py::owner`) |
