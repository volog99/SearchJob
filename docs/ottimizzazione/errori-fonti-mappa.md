# Errori fonti-mappa: catalogo

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 750 | L'elenco aziende del dataset per Manatal è incompleto: 1013 annunci italiani su 2070 scartati come «senza azienda riconosciuta», numero alto non indagato in F2 | Medio | fonti-mappa catalogo | Un conteggio alto di scarti si indaga su dati veri prima di chiudere la tappa. Controllo: `test_a_manatal_company_missing_from_the_list_is_taken_from_its_jobs` |
