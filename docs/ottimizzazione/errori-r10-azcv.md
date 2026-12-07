# Errori di R10(a) Aziende e CV

Colonne: `| # | Errore | Gravità | Fase/Task | Regola applicata |`. Numero libero.

| # | Errore | Gravità | Fase/Task | Regola applicata |
| --- | --- | --- | --- | --- |
| 1 | Un campo di risposta con valore predefinito (`aliases: list[str] = []`) diventa opzionale nel client TypeScript e `tsc` si ferma sul primo uso | Banale | R10(a) | Un campo che il server riempie sempre non ha un valore predefinito nel modello di risposta; dopo ogni modifica dell'API `scripts/client.sh --verifica` (prepr.sh) e `tsc` (`frontend/src/components/Companies/overview.ts`) |
| 2 | Un filtro che toglie dall'elenco il contatto con campi modificati faceva cambiare la scheda da sola, perdendo le modifiche | Medio | R10(a) | Lo stato «sporco» fissa l'elemento mostrato (`editingId`); si lascia solo con la conferma «Esci senza salvare»; il callback passato a un effetto ha identità stabile (`useCallback` con `ref`), sennò la pulizia dell effetto azzera lo stato (`frontend/tests/r10-aziende.spec.ts`) |
| 3 | Una guardia di proprietà (`get_owned_profile`) senza la prova di mutazione: il test dell'estraneo passava con 404 anche senza la guardia, perché la candidatura non aveva un CV salvato | Medio | R10(a) | Ogni guardia di proprietà entra in `GUARDS` (`scripts/mutazioni.py`) e il test dà all'estraneo una risorsa che altrimenti risponderebbe 200; si prova con `scripts/mutate.sh` che tolta la guardia il test fallisce |
| 4 | Dopo `mailer.send` il `freeze` del CV (scrittura di un file) stava prima del commit di «inviata»: un disco pieno dava un secondo invio | Medio | R10(a) | Dopo un invio riuscito si salva prima lo stato «inviata» e solo poi tutto ciò che può fallire (`quick_apply.deliver_email`, test `test_cv_copy_failure_never_cancels_or_repeats_the_send`) |
