# Fase 8 — consumo e ottimizzazioni

## Consumo per blocco
| Blocco | Chi | Token subagenti | Note |
|---|---|---|---|
| Ricerca riuso (3 ricerche parallele) | subagenti | ~389k (123k + 122k + 144k) | una sola volta per 7 funzioni; risultati in `docs/riuso/2026-11-09-ricerca-fase-8.md` |
| Adattamento del piano a `main` (PR #53–#67) | sessione principale | — | A e B ridotte ai punti mancanti: niente lavoro doppio |
| Milestone A–G | sessione principale («Diretto») | — | un check completo ogni due-tre milestone invece di uno per milestone |

## Sprechi trovati
- **Due check completi persi** per una suite «bloccata»: era `model_chain` cubico (n. 136), scoperto con
  `uvx py-spy dump --pid`. Regola: suite ferma → py-spy prima di riprovare.
- **Modifiche al codice durante un check:** il check usa i file del momento (E2E compreso). Si scrive codice nuovo
  in moduli nuovi o si aspetta la fine del check.
- **Due E2E già rossi in `main`** (n. 135, 137): dopo un merge di `main` si lancia l'E2E del file prima di cambiarlo.

## Ottimizzazioni applicate
- Il tragitto e la verifica delle chiavi non fanno richieste in test ed E2E (`ROUTING_ENABLED=false`, servizi finti).
- La scheda annuncio chiede il tragitto solo al clic: niente N richieste per pagina.
- Una PR per più milestone quando il check completo è uno solo (risparmio di ~10 minuti a check).

## Problemi minori della revisione finale
Tutti e 6 risolti (errori n. 141–146), ciascuno con un test che prima falliva: cache dei tragitti, benefit tipizzati,
origine dei campi delle offerte, filtro delle regole apprese, spostamenti contemporanei nella Bacheca, comune di
partenza del tragitto.
