# Errori della tappa pulizia 3, lotto 2

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| P3b-1 | Analisi di 14 moduli (vulture, radon e un `grep` per candidato) in primo piano con il limite di 120 s: comando finito in background a metà | Banale | Pulizia T3 | I giri su molti moduli partono subito in background, con un solo `grep` per tutti i nomi [scritta: dipende da come si lancia il comando, nessun controllo possibile] |
