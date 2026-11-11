---
description: Riprende il piano «Qualità, velocità e funzioni nuove» dal punto in cui si era fermato
---

Riprendi l'esecuzione del piano `docs/superpowers/plans/2026-11-11-qualita-velocita-funzioni.md`. Il piano è già
approvato dall'utente: non rifare domande, spec o piano.

1. Leggi `docs/superpowers/plans/2026-11-11-qualita-velocita-funzioni-avanzamento.md` (stato delle tappe, regole di
   lavoro, modello dei subagenti) e le ultime 12 righe di `docs/ottimizzazione/errori.md`.
2. Controlla lo stato reale: `git fetch origin main`, `git log --oneline origin/main..HEAD`, `git status --short` e le
   PR aperte del repository. Lo stato reale vince sul registro.
3. Tappa «in corso»:
   - se sul branch ci sono commit della tappa non ancora uniti, il subagente di prima si è fermato a metà: lanciane uno
     nuovo che legga quei commit (`git log`, `git diff --stat origin/main..HEAD`) e completi solo le voci mancanti;
   - se non c'è nulla, lanciala da capo partendo da `main` aggiornato.
4. Per ogni tappa: un solo subagente con il modello indicato nel registro, con un incarico che elenca i documenti da
   leggere (CLAUDE.md, skill `searchjob-dev`, sezione della tappa nel piano, voci del rapporto
   `docs/ottimizzazione/analisi-2026-11-11.md`, spec), il metodo (test rosso, correzione minima, commit per gruppo con
   `scripts/commit.sh`), la chiusura (`scripts/quick.sh`, E2E una volta, riga dei consumi, errori nuovi) e il formato
   del rapporto. Il subagente non apre PR, non fa merge, non lancia altri subagenti.
5. Quando il subagente consegna: verifica (`git status`, numeri dei test), apri la PR in italiano, uniscila con squash,
   riparti da `main` sullo stesso branch, aggiorna la tabella del registro e fai il commit del registro.
6. Prosegui con la tappa successiva senza fermarti, fino alla voce «Fine». Fermati solo per un blocco vero (limite
   d'uso, scelta che spetta all'utente) e dillo in una riga.
