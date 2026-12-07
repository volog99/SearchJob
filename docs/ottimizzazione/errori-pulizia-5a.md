# Errori pulizia-5a: SAVEPOINT per annuncio nei contatti della ricerca

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 5a-1 | Test «un solo commit» scritto contando `after_commit` della sessione: scatta anche al RELEASE di ogni SAVEPOINT, e il conteggio era 4 invece di 1 | Banale | Pulizia 5a | I commit veri si contano con l'evento `commit` dell'engine (`event.listen(db.get_bind(), "commit", ...)`), non con `after_commit` della sessione. Controllo: `backend/tests/jobs/test_contacts.py::test_batch_commits_once` |
