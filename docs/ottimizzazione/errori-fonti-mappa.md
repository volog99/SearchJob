# Errori delle rifiniture fonti-mappa

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 734 | `defaultViewTransition: true` animava anche i cambi dei soli parametri dell'URL (scelta di un annuncio): durante la View Transition il browser non consegna i clic, e il clic subito dopo si perdeva (`mappa.spec.ts` instabile, PR #124). Causa ricavata da log, schermata e codice, non riprodotta | Medio | fonti-mappa rifiniture | Un passaggio animato parte solo se cambia la pagina (`lib/pageTransition.ts`). Controllo: `tests/unit/passaggio-pagina.test.ts` e il conteggio dei passaggi in `mappa.spec.ts` |
