# Pulizia `agent_errors` (tappa 3 + 4a, lotto 1)

Strumenti da fuori (nessuna dipendenza aggiunta): `uvx vulture agent_errors --min-confidence 60/80`, `uvx radon cc -n C`, `mi`.

| Voce | Esito |
|---|---|
| Righe prima / dopo | 634 / 634 (nessuna modifica al codice) |
| Codice morto (vulture ≥80%) | nessuna segnalazione |
| Candidati al 60% | solo le rotte FastAPI di `api.py` (registrate dal decoratore) |
| Complessità C o più | `_parse` C, `_record` C |
| Indice di manutenibilità | tutti i file in rango A |

Decisione: nessuna cancellazione e nessuna semplificazione.
