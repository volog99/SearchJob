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
| 03/12/2026 | 103 punti fragili negli E2E corretti, bacheca con `DragOverlay` (S5 parte A) | #15 |
| 03/12/2026 | Scanner E2E anche sulle letture dopo `goto` (7 punti) | #16 |
| 03/12/2026 | Tappe T6–T17 preparate in parallelo per corsie, unite una alla volta | roadmap |

## Confronto
| Misura | Partenza (PR #9–#12, 03/12) | Dopo cache e E2E robusti (PR #13–#16, 03/12) |
|---|---|---|
| CI per giro verde | mediana 10 min (9, 10, 10, 11, 16) | mediana 8 min (7, 8, 8, 9, 11; l'11 con 5 PR in coda sui 20 job) |
| Job più lento | codice Windows 9,7 min; E2E Windows 8,3–9,3 | run 47073115767: codice Windows 6,4 min; E2E Windows 4,7–7,0 (#16: 5,6; 6,4–8,4) |
| Job veloci | codice Linux 4,7 min; E2E Linux 4–5 | invariati (4,1–4,6 con `prepr.sh` in più; 3,9–5,2) |
| Giri per PR | #10: 3 (1 ok, 1 ko, 1 annullato); #11: 3 (1 ok, 2 ko); #12: 2 (1 ok, 1 ko) | #13: 6 (1 ok, 3 ko, 2 annullati: la CI stessa in prova); #15: 6 (1 ok, 2 ko, 3 annullati); #14: 5 (2 ok, 2 ko, 1 annullato; 1 job rilanciato); #16: 2 (2 ok, 0 ko) |
| Giri rossi su giri finiti | 4 su 8 | 7 su 13 nel lavoro di stabilizzazione stesso; #16, prima PR dopo: 0 su 2 |
| PR aperta → unita | #10: 47 min; #11: 94 min; #12: 27 min; #9 (senza CI): 62 min (mediana 55) | #13: 35; #15: 41; #14: 57; #16: 21 (mediana 38) |
| Carico sul PC | `check.sh` completo con E2E in locale, un agente alla volta per la RAM | solo il test TDD e il lint; tutto il resto in CI |
| Agenti in parallelo | 1 | 6 (T6, T9, T12, T13, T15, T16) su moduli disgiunti |
| Token per tappa | — | scanner (#16): 86k token del subagent, 29 chiamate, 12 min; regia: ~252k in tutta la sessione (207 chiamate, 21% testo di sistema, 21% promemoria) |

**Lettura (03/12):**
- un giro verde costa il 20% in meno (10 → 8 min) e una PR arriva su `main` in circa il 30% di tempo in meno (55 → 38 min);
- il guadagno grande viene dal parallelo: 6 tappe insieme invece di una;
- i rossi non sono ancora scesi nei numeri, perché quasi tutti sono nati nelle PR che correggevano proprio la CI e gli E2E;
- la #16, la prima PR dopo, non ha avuto rossi. Il dato vero arriverà con le PR delle tappe T6–T17.
