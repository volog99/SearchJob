# Indagine online: retrospettiva del blocco (07/12/2026)

Piano: `../superpowers/plans/2026-12-07-indagine-online.md`. N0–N4 unite con una sola PR (#250).

## Tempi (07/12)
| Momento | Ora | Durata |
|---|---|---|
| Avvio di N0 | 12:07 | |
| Codice pronto | circa 14:50 | circa 2 h 45 |
| Unione di #250 | 22:04 | circa 7 h 15 dopo il codice pronto |

Il piano prevedeva la chiusura l'08/12 alle 13:00 (48 ore di lavoro stimate nella spec). Circa il 70% delle 10 ore a
orologio è passato dopo che il codice era pronto.

## Parallelismo
N0 prima, poi N1, N2 e N3 insieme dal suo branch su file disgiunti; N4 dopo. Ha funzionato: contratti fissati per
primi e un solo giro completo sul gruppo.

## Difetti trovati in revisione
| Tappa | Gravi | Medi |
|---|---|---|
| N1 | 1 | 5 |
| N3 | 1 | |
| N2 | | 4 |
| N4 (revisione e critico) | circa 10 difetti in tutto | |

Nel registro l'indagine ha 23 voci (3 gravi, 15 medie, 5 banali), con gravità non sempre uguale ai rapporti di
revisione qui sopra. Una sola voce è segnata «RIPETUTO» (979, nomi di modelli doppi, regola 53): il controllo ora vede
il doppione già dal contratto (`test_error_rules_contracts.py::test_53_979_a_new_model_does_not_reuse_a_class_name`).

## Cause dei ritardi
- Coda della CI, con molte PR aperte insieme.
- `main` che avanzava: a ogni unione di `main` si riallineava la migrazione (0130) e si rifaceva il giro.

## Cosa si tiene e cosa si cambia
- Si tiene: contratti per primi, tappe parallele, unione di gruppo.
- Si cambia: gli E2E nuovi devono girare almeno una volta prima della revisione (il difetto grave di N4, client che
  trasforma `null` in `{}`, è arrivato alla PR perché l'E2E non era mai stato eseguito).
- Coda CI: l'idea del «treno» di unioni è nel quaderno, da progettare dopo il collaudo.

Token per agente non misurati (`token_audit.py` non eseguito sulle sessioni di questo blocco).

## Residui (08/12/2026)
- PR: #268, #294, #296 e quella di chiusura; esecutori sonnet, 0 tappe rifatte. La tappa Places era già fatta da #279.
- Revisore opus: 1 difetto grave (CI rossa della #294, test con la radice condivisa).
- Errori ripetuti: 1 (voce 1112, regola 305, controllo già nel pre-push con #296). La segnalazione sulla voce 1110 è un falso positivo: «errore 4» era il numero locale della tappa Consensi (ora 1108).
