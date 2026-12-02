---
description: Riprende il piano in corso (indicato in docs/roadmap.md) dal punto in cui si era fermato
---

Riprendi l'esecuzione del piano in corso. Il piano è già approvato dall'utente: non rifare domande, spec o piano.

1. Leggi `docs/roadmap.md`, che indica il piano in corso e i prossimi passi. Poi leggi il piano, con la tabella delle
   tappe e il registro in fondo, e le ultime 12 righe di `docs/ottimizzazione/errori.md`.
2. Controlla lo stato reale: `git fetch origin main`, `git log --oneline origin/main..HEAD`, `git status --short` e le
   PR aperte del repository. Lo stato reale vince sul registro e sulla roadmap.
3. Tappa «in corso»: se su un branch ci sono commit della tappa non ancora uniti, completa solo le voci mancanti;
   altrimenti parti da `main` aggiornato con un branch nuovo.
4. Esegui la tappa direttamente, come coordinatore, seguendo `AGENTS.md` e la skill `searchjob-dev`:
   - sezione dello spec;
   - test rosso, correzione minima, commit per gruppo con `scripts/commit.sh`;
   - `scripts/quick.sh`, E2E una volta, `scripts/prepr.sh`;
   - errori nuovi in `errori.md`.
5. PR in italiano, unita con squash. Riparti da `main`, aggiorna il registro del piano e `docs/roadmap.md`, e fai il
   commit di entrambi.
6. Prosegui con la tappa successiva senza fermarti, fino alla voce «Fine». Fermati solo per un blocco vero (limite
   d'uso, scelta che spetta all'utente) e dillo in una riga.
