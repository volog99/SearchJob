# Errori di R10(a) Aziende e CV

Colonne: `| # | Errore | Gravità | Fase/Task | Regola applicata |`. Numero libero.

| # | Errore | Gravità | Fase/Task | Regola applicata |
| --- | --- | --- | --- | --- |
| 1 | Un campo di risposta con valore predefinito (`aliases: list[str] = []`) diventa opzionale nel client TypeScript e `tsc` si ferma sul primo uso | Banale | R10(a) | Un campo che il server riempie sempre non ha un valore predefinito nel modello di risposta; dopo ogni modifica dell'API `scripts/client.sh --verifica` (prepr.sh) e `tsc` (`frontend/src/components/Companies/overview.ts`) |
| 2 | Un filtro che toglie dall'elenco il contatto con campi modificati faceva cambiare la scheda da sola, perdendo le modifiche | Medio | R10(a) | Lo stato «sporco» fissa l'elemento mostrato (`editingId`); si lascia solo con la conferma «Esci senza salvare»; il callback passato a un effetto ha identità stabile (`useCallback` con `ref`), sennò la pulizia dell effetto azzera lo stato (`frontend/tests/r10-aziende.spec.ts`) |
