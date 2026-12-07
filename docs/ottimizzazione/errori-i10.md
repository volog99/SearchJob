# Errori I10: interfaccia dell'invio automatico

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| I10-1 | La migrazione nuova usava il nome di tabella `appsettings`, ricavato a memoria dalla classe, invece di `app_settings`: i test dell'API restavano verdi perché il database di prova nasce dai modelli | Medio | Invio automatico I10 | Il nome della tabella di una migrazione si cerca nelle migrazioni precedenti (`grep batch_alter_table`) e si prova con `tests/core/test_migrations.py` |
| I10-2 | La colonna «Inviata» dell'elenco Candidature era larga 72px: la data si sovrapponeva all'icona del canale a 1366px. Nessun test lo vedeva, si è visto solo alla prima schermata | Basso | Invio automatico I10 | Una tappa di interfaccia si guarda in un browser, con schermate, prima di dichiararla fatta |
| I10-3 | `selector.split_signature` aveva di serie la riga d'informativa standard: un chiamante la ometteva e la lettera rifatta perdeva firma e informativa personalizzata | Grave | Invio automatico I10 | Un valore che dipende dalle impostazioni non ha un valore di serie nel parametro: si passa sempre (test `test_rewritten_letter_keeps_signature_and_custom_privacy_note`) |
| I10-4 | I test dell'esportazione scrivevano nella cartella `data/` del repo invece che in una temporanea | Basso | Invio automatico I10 | Un test che scrive file punta `files.FILES_DIR` su `tmp_path` |
