# Pulizia `maintenance` (tappa 3 + 4a, lotto 1)

Strumenti da fuori (nessuna dipendenza aggiunta): `uvx vulture maintenance --min-confidence 60/80`, `uvx radon cc -n C`, `mi`.

| Voce | Esito |
|---|---|
| Righe prima / dopo | 604 / 604 (nessuna modifica al codice) |
| Codice morto (vulture ≥80%) | nessuna segnalazione |
| Candidati al 60% | nessun metodo o funzione; solo campi di schemi |
| Complessità C o più | `orphan_files` C, `_run` C |
| Indice di manutenibilità | tutti i file in rango A |

Decisione: nessuna cancellazione e nessuna semplificazione (`orphan_files` tocca file su disco: non si riscrive senza
suite eseguibile).
