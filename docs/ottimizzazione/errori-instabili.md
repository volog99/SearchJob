# Errori della tappa «Test instabili»

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1101 | E2E `user-settings` rossi a caso (`socket hang up`, `read ECONNRESET`) in `createUser`: il client Node delle prove riusa la connessione tenuta aperta 5 s, gli stessi dopo cui uvicorn la chiude (causa dedotta). Il registro degli instabili riportava il nome del test e «non nota», senza il messaggio del rosso | Medio | Test instabili | Chiamate all'API dalle prove con una connessione per richiesta (`tests/utils/privateApi.ts`, test `tests/unit/api-di-prova.test.ts`). Di un rosso instabile si legge il log del tentativo 1 prima di guardare test e pagina: `gh api --allow-escape-sequences repos/<repo>/actions/jobs/<id>/logs` |
