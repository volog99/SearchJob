| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | L'unione delle finestre usava solo `dedup.same_job`, che riceve un `JobPosting` senza `external_id`: due annunci uguali senza azienda né link (il caso tipico dell'Estrattore) restavano doppi | Medio | E3a NuExtract | Chi deduplica `RawJob` fuori da `upsert_jobs` confronta prima le stesse chiavi (`external_id`, `native_id`, `canonical_key`) e solo dopo `same_job`, come fa `upsert_jobs` |
| 2 | Nel test di una finestra fallita il runner passava alla riserva («consigliato»), cioè agli altri modelli dello stesso Ollama finto: 8 richieste invece di 2 | Banale | E3a NuExtract | Nei test che contano le richieste a un modello scelto si fissa `fallback="fermati"`, altrimenti la catena di riserva aggiunge chiamate |
