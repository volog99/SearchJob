# Errori della tappa T3 delle missioni del collaudo

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | Il testo `sr` (assoluto) delle icone di stato, senza un antenato posizionato dentro il contenitore che scorre, allungava la pagina: a fisarmonica la finestra intera scorreva e la testata spariva (visto negli screenshot) | Medio | Missioni T3 | Chi contiene un `.sr` è `position: relative`; le schermate con elenchi che scorrono si guardano in uno screenshot dopo uno `scrollIntoView`. [scritta: nessun controllo] |
| 2 | Verifica di stabilità con `--repeat-each` senza `--workers=1`: le ripetizioni giravano in parallelo sullo stesso registro e git finto e sembravano un difetto dell'app | Banale | Missioni T3 | Un file E2E con stato condiviso del server si ripete con `--workers=1`. [scritta: nessun controllo] |
