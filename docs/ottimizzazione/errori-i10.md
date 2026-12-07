# Errori I10: interfaccia dell'invio automatico

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| I10-1 | La migrazione nuova usava il nome di tabella `appsettings`, ricavato a memoria dalla classe, invece di `app_settings`: i test dell'API restavano verdi perché il database di prova nasce dai modelli | Medio | Invio automatico I10 | Il nome della tabella di una migrazione si cerca nelle migrazioni precedenti (`grep batch_alter_table`) e si prova con `tests/core/test_migrations.py` |
| I10-2 | La colonna «Inviata» dell'elenco Candidature era larga 72px: la data si sovrapponeva all'icona del canale a 1366px. Nessun test lo vedeva, si è visto solo alla prima schermata | Basso | Invio automatico I10 | Una tappa di interfaccia si guarda in un browser, con schermate, prima di dichiararla fatta |
