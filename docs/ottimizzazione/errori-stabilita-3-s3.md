# Errori della tappa S3-3 (stabilità 3)

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 695 | Il controllo sull'AST non seguiva gli alias per assegnazione né il `timeout` in posizione, e in `NETWORK` c'era `MailBoxTls`, che non esiste (la classe vera, `MailBoxStartTls`, passava senza controllo) | Medio | S3-3 | I nomi di libreria in un controllo si verificano sul pacchetto installato; ogni forma coperta ha il suo sorgente finto. Controllo: `backend/tests/test_error_rules_code.py::test_20_check_sees_a_positional_timeout`, `backend/tests/test_error_rules_code.py::test_20_check_follows_assignment_aliases` |
| 696 | Limite che resta: la mappa dei nomi del controllo vale per tutto il file (senza ambiti) e non segue attributi (`self.get = httpx.get`), tuple, `:=`, `partial` e `getattr`. Coprirli richiede un'analisi di ambiti e flusso, costosa rispetto a forme rare; un nome riusato in un'altra funzione può dare un falso allarme (visibile in CI) o coprire un alias (svista) | Banale | S3-3 | Client di rete, file e sottoprocessi si chiamano con il nome della libreria, senza rinominarli; gli alias insoliti li guarda la revisione del diff |
