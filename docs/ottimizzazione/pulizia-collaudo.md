# Pulizia `collaudo` (tappa 3 + 4a, lotto 1)

Strumenti da fuori (nessuna dipendenza aggiunta): `uvx vulture collaudo --min-confidence 60/80`, `uvx radon cc -n C`, `mi`.

| Voce | Esito |
|---|---|
| Righe prima / dopo | 755 / 755 (nessuna modifica al codice) |
| Codice morto (vulture ≥80%) | nessuna segnalazione |
| Candidati al 60% | nessuno: solo campi di schemi e funzioni `forget` usate da altri moduli |
| Complessità C o più | nessuna funzione; media A 2,3 |
| Indice di manutenibilità | tutti i file in rango A |

Decisione: nessuna cancellazione e nessuna semplificazione, perché non c'è nulla di morto o troppo complesso.
