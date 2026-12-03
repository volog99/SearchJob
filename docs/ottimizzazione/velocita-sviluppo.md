# Velocità del processo di sviluppo — misure nel tempo

Registro per confrontare quanto costa portare una PR su `main`: tempo, giri di CI, carico sul PC, token.
Ogni cambiamento al processo aggiunge una riga in «Cambiamenti» e, appena misurato, una colonna in «Confronto».
I numeri vengono da `gh run list` / `gh run view --json jobs` / `gh pr view` e da
`py -3 -I scripts/token_audit.py <sessione>.jsonl`, mai a stima.

## Come si misura
- **CI per giro verde:** minuti tra `createdAt` e `updatedAt` dei run `check.yml` riusciti (mediana).
- **Job più lento:** dai tempi per job di un run verde (`gh run view <id> --json jobs`).
- **PR aperta → unita:** `createdAt` → `mergedAt` di `gh pr view`.
- **Giri per PR:** run `check.yml` sul branch (ok / ko / annullati). Un ko casuale (E2E fragile) si segna a parte.
- **Carico sul PC:** cosa gira in locale durante lo sviluppo.

## Cambiamenti
| Data | Cambiamento | PR |
|---|---|---|
| 03/12/2026 | Verifica su GitHub Actions: 8 controlli, Linux e Windows | #10 |
| 03/12/2026 | E2E Windows stabili (errori 314–319) | #12 |
| 03/12/2026 | Tutte le verifiche in CI; sul PC solo il singolo test TDD e il lint (decisione dell'utente) | questa |
| 03/12/2026 | Regia + subagent nuovi per tappa, in parallelo su file disgiunti | questa |
| 03/12/2026 | CI: niente `--with-deps` su Windows (Media Foundation, ~3 min a job), cache dei browser, `prepr.sh` in CI (uv e annullo dei giri vecchi c'erano già) | #13 |
| 03/12/2026 | ~55 punti fragili negli E2E corretti (S5 parte A) | da misurare |

## Confronto
| Misura | Partenza (PR #9–#12, 03/12) | Dopo cache e E2E robusti |
|---|---|---|
| CI per giro verde | mediana 10 min (9, 10, 10, 11, 16) | |
| Job più lento | codice Windows 9,7 min; E2E Windows 8,3–9,3 | dopo #13 (run 47073115767): codice Windows 6,4 min; E2E Windows 4,7–7,0 |
| Job veloci | codice Linux 4,7 min; E2E Linux 4–5 | dopo #13: invariati (4,6 con `prepr.sh` in più; 3,9–5,2) |
| Giri per PR | #10: 3 (1 ok, 1 ko, 1 annullato); #11: 3 (1 ok, 2 ko); #12: 2 (1 ok, 1 ko) | |
| Giri rossi su giri finiti | 4 su 8 | |
| PR aperta → unita | #10: 47 min; #11: 94 min; #12: 27 min; #9 (senza CI): 62 min | |
| Carico sul PC | `check.sh` completo con E2E in locale, un agente alla volta per la RAM | |
| Agenti in parallelo | 1 | |
| Token per tappa | da `token_audit.py` a fine S5 | |
