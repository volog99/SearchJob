# Errori del blocco stabilita-3

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | Rotte GET che scrivevano attraverso i servizi chiamati (`get_settings` creava la riga, `list_configs` la configurazione «Consigliata», `get_note` il foglio, `active_experiment` il record): il controllo AST della regola 110 guarda solo il codice della rotta e non le vedeva | Grave | S3-1 | I servizi usati da una GET leggono soltanto; la creazione sta in una funzione separata chiamata da chi modifica. Controllo: `backend/tests/api/test_get_routes_do_not_write.py` conta le scritture SQL durante tutte le GET |
