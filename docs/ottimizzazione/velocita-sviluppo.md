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
| 03/12/2026 | Revisione indipendente del diff avviata appena la PR è aperta, in parallelo alla CI | #17–#34 |
| 03/12/2026 | Una PR CLEAN con 8 su 8 si unisce subito, senza riallinearla a `main` | #17–#34 |
| 03/12/2026 | Riallineamento a `main` di una PR alla volta, non di tutte dopo ogni unione | #17–#34 |
| 03/12/2026 | `check.sh` con `pytest-xdist` (`-n auto --dist loadfile`): job `check.sh` Windows da 10,0–13,7 a 4,8–6,2 min, Linux da 5,2–7,7 a 3,2–3,6 min; pytest Windows da 543–595 a 146–178 s (5 run di `main` prima, 2 giri dopo sullo stesso commit) | #36 |

## Confronto
| Misura | Partenza (PR #9–#12, 03/12) | Dopo cache e E2E robusti (PR #13–#16, 03/12) | Tappe T6–T17 e stabilità (PR #17–#34, 03/12) |
|---|---|---|---|
| CI per giro verde | mediana 10 min (9, 10, 10, 11, 16) | mediana 8 min (7, 8, 8, 9, 11; l'11 con 5 PR in coda sui 20 job) | mediana 11,5 min su 59 giri verdi (7,3–25,5; un giro da 54,3 di #26 in coda); fino a 6 PR aperte insieme sui 20 job |
| Job più lento | codice Windows 9,7 min; E2E Windows 8,3–9,3 | run 47073115767: codice Windows 6,4 min; E2E Windows 4,7–7,0 (#16: 5,6; 6,4–8,4) | `check.sh` Windows 10,7–13,0 min (run 47125295687, 47128593771, 47132922102); E2E Windows 4,2–6,6 |
| Job veloci | codice Linux 4,7 min; E2E Linux 4–5 | invariati (4,1–4,6 con `prepr.sh` in più; 3,9–5,2) | `check.sh` Linux 5,7–7,1 min; E2E Linux 3,1–4,5 |
| Giri per PR | #10: 3 (1 ok, 1 ko, 1 annullato); #11: 3 (1 ok, 2 ko); #12: 2 (1 ok, 1 ko) | #13: 6 (1 ok, 3 ko, 2 annullati: la CI stessa in prova); #15: 6 (1 ok, 2 ko, 3 annullati); #14: 5 (2 ok, 2 ko, 1 annullato; 1 job rilanciato); #16: 2 (2 ok, 0 ko) | 85 giri su 18 PR: 59 ok, 16 ko, 10 annullati; da 1 (#21) a 10 (#17) |
| Giri rossi su giri finiti | 4 su 8 | 7 su 13 nel lavoro di stabilizzazione stesso; #16, prima PR dopo: 0 su 2 | 16 su 75 (21 %): 7 solo E2E Windows in 1–2 giri su 3 (casuali), 7 su Linux e Windows insieme (difetto vero o conflitto dopo un'unione), 2 con `check.sh` Linux rosso (uno anche con un giro E2E Windows), non analizzati |
| PR aperta → unita | #10: 47 min; #11: 94 min; #12: 27 min; #9 (senza CI): 62 min (mediana 55) | #13: 35; #15: 41; #14: 57; #16: 21 (mediana 38) | mediana 58 min su 18 PR (11–162); solo le 12 tappe 69 min (25–162) |
| Carico sul PC | `check.sh` completo con E2E in locale, un agente alla volta per la RAM | solo il test TDD e il lint; tutto il resto in CI | invariato: solo il test TDD e il lint |
| Agenti in parallelo | 1 | 6 (T6, T9, T12, T13, T15, T16) su moduli disgiunti | fino a 6 tappe insieme, più le revisioni indipendenti avviate in parallelo alla CI |
| Token per tappa | — | scanner (#16): 86k token del subagent, 29 chiamate, 12 min; regia: ~252k in tutta la sessione (207 chiamate, 21% testo di sistema, 21% promemoria) | per tappa non misurato; in tutto: regia ~804k token in 432 chiamate (40 % promemoria di sistema), 46 trascritti di subagent con 3812 chiamate e 2,29 M token di uscita (campi `usage`) |

**Lettura (03/12):**
- un giro verde costa il 20% in meno (10 → 8 min) e una PR arriva su `main` in circa il 30% di tempo in meno (55 → 38 min);
- il guadagno grande viene dal parallelo: 6 tappe insieme invece di una;
- i rossi non sono ancora scesi nei numeri, perché quasi tutti sono nati nelle PR che correggevano proprio la CI e gli E2E;
- la #16, la prima PR dopo, non ha avuto rossi. Il dato vero arriverà con le PR delle tappe T6–T17.

**Lettura (03/12, tappe T6–T17 e stabilità):**
- il guadagno è nel numero: 18 PR unite tra le 09:53 (apertura della #17) e le 15:11 (unione della #32), 12 tappe comprese;
- ogni singola PR è più lenta: giro verde 8 → 11,5 min, PR aperta → unita 38 → 58 min. Due cause insieme e non
  separate nei numeri: la coda (fino a 6 PR sui 20 job, una PR ne usa 8) e il `check.sh` Windows cresciuto da
  6,4 a 10,7–13,0 min con i test delle tappe. Oggi il collo di bottiglia è quel job, non gli E2E;
- i rossi scendono da 7 su 13 a 16 su 75 (21 %). Metà sono E2E Windows casuali in un giro solo; l'altra metà
  sono difetti veri o conflitti dopo un'unione, cioè lavoro che la CI doveva fermare;
- i token per tappa non sono misurati: c'è solo il totale della sessione (regia e subagent insieme).
