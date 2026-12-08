| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 975 | `main` rosso dopo #298: l'inventario ha 6 voci tolte, che in un giro nuovo contano come fatte, e `collaudo.spec.ts` si aspettava l'avanzamento «0/» e «1/» | Medio | Collaudo B0, fix E2E | Un E2E che legge i dati veri del repo (`docs/collaudo/voci.json`) non fissa conteggi: confronta con il valore di partenza letto dalla pagina. Test: `frontend/tests/collaudo.spec.ts` |
