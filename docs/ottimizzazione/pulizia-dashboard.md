# Pulizia `dashboard` (tappa 3 + 4a, lotto 1)

Strumenti da fuori (nessuna dipendenza aggiunta): `uvx vulture dashboard --min-confidence 60/80`, `uvx radon cc -n C`, `mi`.

| Voce | Esito |
|---|---|
| Righe prima / dopo | 589 / 589 (nessuna modifica al codice) |
| Codice morto (vulture ≥80%) | nessuna segnalazione |
| Candidati al 60% | solo le rotte di `api.py` (registrate dal decoratore) |
| Complessità C o più | `dashboard` E, `_todo` D, `_occupations` D, `agenda` C |
| Indice di manutenibilità | tutti i file in rango A |

Decisione: nessuna cancellazione e nessuna semplificazione. `dashboard` (E) è la funzione più complessa del lotto:
candidata a una divisione in pezzi, ma solo con la suite del modulo eseguibile (CI) e su richiesta, perché oggi non
c'è nulla da cancellare e il rischio supera il guadagno.
