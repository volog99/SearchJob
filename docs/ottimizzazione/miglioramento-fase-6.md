# Piano di miglioramento — Fase 6 (funzioni mancanti), 9/11/2026

## Consumo per task
| Task | Chi | Token subagente | Chiamate | Tentativi ripetuti |
|------|-----|-----------------|----------|--------------------|
| Errori degli agenti (registro, regole apprese, Correttore, API, pagina `/errori`, Dashboard), eval dei ruoli, agenzie escluse | agente | 164k | 203 | suite completa senza esito (agente fermo mentre aspettava); `openapi-ts` assente nel worktree |
| Revisione indipendente del diff | revisore | 102k | 30 | — |
| Correzioni della revisione (7 difetti) | stesso agente | 139k (totale) | ~45 | heredoc respinto dalla guardia, ordine degli import |
| Rebase su main (conflitti negli import), regole, suite, PR | sessione principale | — | ~15 | — |

## Sprechi trovati e ottimizzazioni applicate
- L'agente si è fermato aspettando la propria suite in background e il rapporto non è arrivato: gli agenti
  lanciano la suite in primo piano oppure la lascia lanciare alla sessione principale (che la lancia una
  volta sola dopo il rebase).
- La revisione ha trovato 2 problemi di privacy (dati di un utente nel registro globale, regole apprese
  non pseudonimizzate), falsi positivi nelle agenzie escluse, doppio invio, pagina senza stati, inserimento
  concorrente: tutti corretti con test (regole 96–99).
- I test usano un SQLite per worktree: suite di worktree diversi possono girare insieme senza disturbarsi.
