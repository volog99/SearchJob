# Pulizia `insights` (tappa 3 + 4a, lotto 1)

Strumenti da fuori (nessuna dipendenza aggiunta): `uvx vulture insights --min-confidence 60/80`, `uvx radon cc -n C`, `mi`.

| Voce | Esito |
|---|---|
| Righe prima / dopo | 629 / 629 (nessuna modifica al codice) |
| Codice morto (vulture ≥80%) | nessuna segnalazione |
| Candidati al 60% | `experiments.advance`: usata solo dal suo test (chiusura automatica degli esperimenti A/B, non ancora collegata) |
| Complessità C o più | `outcome` C, `group_rates` C, `_threshold` C |
| Indice di manutenibilità | tutti i file in rango A |

Decisione: `advance` NON cancellata. È il pezzo finale degli esperimenti A/B, funzione delle tappe sospese: da
collegare o cancellare quando si riprendono (decisione del capo). Nessuna semplificazione.
