# Qualità, velocità e funzioni nuove — avanzamento

Registro per riprendere il lavoro in una sessione nuova (comando `/avvia-lavoro`). Si aggiorna alla fine di ogni tappa.
Piano: `docs/superpowers/plans/2026-11-11-qualita-velocita-funzioni.md`.

## Come si lavora
- Da T4 il coordinatore esegue le tappe direttamente (scelta dell'utente, 11/11/2026): niente subagenti per il
  codice, una tappa alla volta sul branch della sessione, PR unita (squash) e ripartenza da `main`.
- Regole operative: `docs/ottimizzazione/processo-di-lavoro.md` (tetti contro i loop, prove contro le
  allucinazioni, briefing a cascata, `scripts/prepr.sh` prima della PR).
- Subagenti solo per ricerche ampie o revisioni indipendenti, al massimo tre insieme (regola 233).
- E2E nel container: serve `.env` alla radice (copia di `.env.example`) e
  `VITE_API_URL=http://localhost:8000 scripts/e2e.sh` (regola 236). Sporadici sotto carico, non legati alle tappe:
  `devmode.spec.ts:95`, `notes.spec.ts:59`, `onboarding.spec.ts:3` (Invio sulla zona mentre l'elenco si aggiorna).

## Stato delle tappe

| Tappa | Stato | PR |
|---|---|---|
| Analisi, ricerca, spec, piano | unita | #114 |
| T1 Sicurezza e privacy (S1–S17, B9) | unita | #115 |
| T2 Bug del backend (B1–B8, B10–B20) | unita | #117 |
| T3 Bug del frontend e accessibilità | unita | #118 |
| T4 Velocità | unita | #120 |
| T5 Grafica dal vivo (+ chiavi in `queryKeys.ts`) | unita | #121 |
| T6 Ricerca veloce e comandi | unita | #122 |
| T7 Affinità in locale | unita | #123 |
| T8 Annuncio fantasma e nuove fonti | unita | #124 |
| Fine (check completo, documenti, skill) | unita | #125 |

## Scelte dell'utente già prese
T7 (11/11/2026): eccezione alla regola «nessuna dipendenza» per `model2vec` e `sqlite-vec`, come nello spec.
Tutto a tappe; registrazione chiusa con interruttore; documenti non riconosciuti come oggi ma con più tipi; funzioni
nuove: ricerca veloce e comandi, affinità in locale, annuncio fantasma e fonti (niente estensione del browser); piano
approvato; esecuzione affidata a subagenti con il modello adatto.

## Chiusura (11/11/2026)
- `scripts/check.sh` completo su `main` dopo T8: backend 1908 verdi (test del browser compresi), lint e build verdi,
  E2E 192/193. L'unico rosso è `onboarding.spec.ts:3` (Invio sulla zona mentre l'elenco si aggiorna), sporadico sotto
  carico e verde 6/6 da solo: resta aperto come voce da rendere robusta (gara tra l'attesa della ricerca e l'Invio
  in `CatalogPicker`).
- Voci rimandate di T5 con il motivo: `docs/ottimizzazione/grafica-t5.md`. JS iniziale 734 kB contro l'obiettivo 700:
  serve un client API a funzioni singole (`docs/ottimizzazione/velocita-t4.md`).
