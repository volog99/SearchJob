| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| I5-1 | Un test salvava la ricetta di base (`tenant=""`) per l'utente dei test e non la cancellava: il test dopo trovava il campo «già conosciuto» e non chiamava il mappatore | Banale | Invio I5 | Le righe che non dipendono dal profilo (qui le ricette, legate all'utente) si cancellano nella fixture. Controllo: la fixture `env` di `tests/applications/test_form_relearn.py` |
