# Pulizia `commute` (tappa 3 + 4a, lotto 1)

Strumenti da fuori (nessuna dipendenza aggiunta): `uvx vulture commute --min-confidence 60/80`, `uvx radon cc -n C`, `mi`.

| Voce | Esito |
|---|---|
| Righe prima / dopo | 659 / 659 (nessuna modifica al codice) |
| Codice morto (vulture ≥80%) | nessuna segnalazione |
| Candidati al 60% | un solo campo di schema (`monthly_hours`), usato |
| Complessità C o più | `table` C, `route` C, `cached_minutes` C, `commute_for` C |
| Indice di manutenibilità | tutti i file in rango A |

Decisione: nessuna cancellazione e nessuna semplificazione (funzioni C coperte da test di dominio, non eseguibili in
locale per intero; riscrittura senza prova di identità non giustificata).
