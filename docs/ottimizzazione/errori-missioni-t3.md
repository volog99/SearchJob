# Errori della tappa T3 delle missioni del collaudo

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | Il testo `sr` (assoluto) delle icone di stato, senza un antenato posizionato dentro il contenitore che scorre, allungava la pagina: a fisarmonica la finestra intera scorreva e la testata spariva (visto negli screenshot) | Medio | Missioni T3 | Chi contiene un `.sr` è `position: relative`; le schermate con elenchi che scorrono si guardano in uno screenshot dopo uno `scrollIntoView`. [scritta: nessun controllo] |
| 2 | Verifica di stabilità con `--repeat-each` senza `--workers=1`: le ripetizioni giravano in parallelo sullo stesso registro e git finto e sembravano un difetto dell'app | Banale | Missioni T3 | Un file E2E con stato condiviso del server si ripete con `--workers=1`. [scritta: nessun controllo] |
| 3 | Il passo nascosto sotto la scheda teneva i tasti 1-5 e incolla globali: «1» nella scheda scriveva una prova «ok» | Grave | Missioni T3, revisione | Un pannello nascosto ma montato spegne i suoi ascoltatori globali; E2E che preme il tasto sulla vista sopra. [controllato: collaudo.spec.ts «1» nella scheda] |
| 4 | Un'etichetta più lunga in un pulsante `nowrap` allargava la colonna della scheda oltre la finestra a 560 px (visto solo negli screenshot) | Medio | Missioni T3, correzioni | Cambiando un testo di pulsante si riguardano le schermate strette. [scritta: nessun controllo] |
| 5 | La riga di «Tutte le voci» prendeva gravità e titolo dal difetto più recente e la PR dal primo con una PR: con difetti in due colonne mescolava due tentativi | Medio | Missioni T3, revisione | Dati mostrati insieme vengono da un solo oggetto, restituito da una sola funzione. [controllato: collaudo-migliorie.test.tsx «stesso tentativo»] |
