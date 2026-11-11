# Qualità, velocità e funzioni nuove — avanzamento

Registro per riprendere il lavoro in una sessione nuova (comando `/avvia-lavoro`). Si aggiorna alla fine di ogni tappa.
Piano: `docs/superpowers/plans/2026-11-11-qualita-velocita-funzioni.md`.

## Come si lavora
- Un subagente per tappa, uno alla volta, sul branch di lavoro della sessione. Il coordinatore non scrive codice:
  controlla il rapporto, apre la PR, la unisce (squash) e riparte da `main`.
- Modello dei subagenti: **Opus** (Sonnet ha il limite settimanale esaurito fino al 13/11/2026 alle 15:00 UTC; dopo
  quella data le tappe già specificate voce per voce possono tornare a Sonnet).
- Al massimo tre subagenti insieme (regola 233); per le tappe di codice sempre uno solo.
- E2E nel container: serve `.env` alla radice (copia di `.env.example`) e
  `VITE_API_URL=http://localhost:8000 scripts/e2e.sh` (regola 236). Sporadici sotto carico, non legati alle tappe:
  `devmode.spec.ts:95`, `notes.spec.ts:59`.

## Stato delle tappe

| Tappa | Stato | PR |
|---|---|---|
| Analisi, ricerca, spec, piano | unita | #114 |
| T1 Sicurezza e privacy (S1–S17, B9) | unita | #115 |
| T2 Bug del backend (B1–B8, B10–B20) | in corso: affidata a un subagente Opus l'11/11 alle 17:05 UTC | — |
| T3 Bug del frontend e accessibilità | da fare | — |
| T4 Velocità | da fare | — |
| T5 Grafica dal vivo | da fare | — |
| T6 Ricerca veloce e comandi | da fare | — |
| T7 Affinità in locale | da fare | — |
| T8 Annuncio fantasma e nuove fonti | da fare | — |
| Fine (check completo, documenti, skill) | da fare | — |

## Scelte dell'utente già prese
Tutto a tappe; registrazione chiusa con interruttore; documenti non riconosciuti come oggi ma con più tipi; funzioni
nuove: ricerca veloce e comandi, affinità in locale, annuncio fantasma e fonti (niente estensione del browser); piano
approvato; esecuzione affidata a subagenti con il modello adatto.
