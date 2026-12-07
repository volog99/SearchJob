# Pulizia `monitor` (tappa 3 + 4a, lotto 1)

Strumenti da fuori (nessuna dipendenza aggiunta): `uvx vulture monitor --min-confidence 60/80`, `uvx radon cc -n C`, `mi`.

| Voce | Esito |
|---|---|
| Righe prima / dopo | 741 / 741 (nessuna modifica al codice) |
| Codice morto (vulture ≥80%) | nessuna segnalazione |
| Candidati al 60% | nessuno: `hooks.task/progress/periodic` sono usati per nome dai decoratori, il resto sono campi di schemi |
| Complessità C o più | `since` C |
| Indice di manutenibilità | rango A; `safe.py` non è leggibile da radon/vulture (sintassi `def f[E]` di Python 3.12), riletto a mano: nulla di morto |

Decisione: nessuna cancellazione e nessuna semplificazione.
