# Errori della tappa difetti-p5 D8

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | D6 aveva corretto solo il primo modello di due lavori automatici: la riserva degli automatismi arrivava a opus, e posta, solleciti, riepilogo, ricerca programmata e analisi dei documenti restavano senza regola | Medio | Difetti P5, D8 | La regola sui modelli degli automatismi sta in un punto solo (`ai.runner.unattended`, filtro in `model_chain` su tutta la catena); un lavoro nuovo che parte da solo lo usa. Controllo: `backend/tests/ai/test_subscription_levels.py` |
