# Errori fonti-prefs: catalogo

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 779 | Campi di una scheda riempiti dalle Preferenze con un `useEffect` che si riesegue a ogni arrivo dei dati: se la risposta arriva dopo che l'utente ha scritto, il testo sparisce (e il test E2E, che scriveva subito, era instabile su Windows lento: righe sources-find.spec.ts:110, run 47591379237 e 47606131292) | Medio | fonti-prefs-corsa | Un campo precompilato da dati asincroni si riempie solo se l'utente non l'ha toccato (ref `touched`), e il test E2E aspetta la risposta prima di scrivere. Controllo: `frontend/tests/unit/fonti-prefs-corsa.test.tsx` |
