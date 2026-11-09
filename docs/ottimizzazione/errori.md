# Registro degli errori e regole per non ripeterli

Da leggere all'inizio di ogni task. Ogni errore commesso va aggiunto qui con la regola applicata.

| # | Errore | Fase/Task | Regola applicata |
|---|---|---|---|
| 1 | Codice scritto prima del test (TDD saltato) | F1 T22, F2 T3, T11 | Prima il test, poi il codice. Se capita, almeno una mutazione: si disattiva il codice e il test deve fallire |
| 2 | Test che usa un'API sbagliata (`is_unlocked()` è una proprietà) | F2 T1 | Prima di scrivere il test, `grep` della firma reale |
| 3 | `check.sh` fallito perché il backend non era avviato | F2 A | `check.sh` avvia e ferma da solo il backend |
| 4 | Migrazione con FK senza nome; colonna NOT NULL senza default | F1 0013, F2 0014 | Ricetta nella skill: FK con nome, `server_default`, up→down→up, `alembic check` |
| 5 | `from x import limiter`: il monkeypatch non lo sostituiva, quindi attese reali nei test | F2 T12 | Nel codice si scrive `modulo.variabile` per tutto ciò che i test sostituiscono |
| 6 | Test dipendenti dallo stato lasciato da altri test (provider, modello fisso, cache ESCO) | F2 T8, T14 | Il fixture che crea uno stato globale lo pulisce (`yield` + teardown); l'atteso si calcola dallo stato reale |
| 7 | Sessione SQLAlchemy condivisa tra thread in un test (instabile 1 volta su 3) | F2 T12 | Mai usare `db` o oggetti legati a una sessione dentro i thread; si passa l'id e si apre una sessione nuova |
| 8 | Test di sicurezza verde per il motivo sbagliato (client finto che rispondeva 404) | F2 C | Ogni test di sicurezza o di guardia va verificato con una mutazione |
| 9 | Date senza fuso orario verso SQLModel (`StatementError`), viste solo nella prova reale | F2 T16 | Date sempre con fuso; fixture con dati «sporchi»; prova reale via API a fine milestone |
| 10 | Errori accumulati su un oggetto scaduto dopo un commit e quindi persi | F2 T9 | Nei processi lunghi i contatori restano locali e si assegnano alla fine |
| 11 | Commit lasciati senza push a fine turno | F2 D | Push subito dopo ogni gruppo di commit, sempre prima di chiudere il turno |
| 12 | Merge di una PR con lo SHA corto (rifiutato) | F2 A | `expectedHeadSha` sempre preso da `git rev-parse HEAD` (40 caratteri) |
| 13 | Lint `ARG001` ripetuto su parametri e fixture non usati | F2 T7, T9, T11 | Parametri di interfaccia con prefisso `_`; fixture usate per l'effetto con `@pytest.mark.usefixtures` |
| 14 | Patch su testo già riformattato da ruff (import spostati, sostituzione mancata) | F2 T14 | Dopo `quick.sh` si rilegge la riga prima di sostituirla; ogni sostituzione verifica `assert old in s` |
| 15 | Problemi di sicurezza trovati solo a fine milestone (casella email di altri utenti, indirizzi privati) | F2 A, C | Checklist nella skill: proprietario su ogni accesso; nessuna lettura di indirizzi privati; testo esterno ripulito prima dell'AI |
| 16 | Pianificazione automatica che faceva ricerche web reali su profili vuoti ed E2E | F2 C | Le funzioni automatiche partono solo con dati sufficienti; `SCHEDULE_SEARCH=false` negli E2E; fixture `_no_real_web` |
