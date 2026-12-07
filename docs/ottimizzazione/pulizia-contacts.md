# Pulizia `contacts` (tappa 3 + 4a, lotto 1)

Strumenti da fuori (nessuna dipendenza aggiunta): `uvx vulture contacts --min-confidence 60/80`, `uvx radon cc -n C`, `mi`.

| Voce | Esito |
|---|---|
| Righe prima / dopo | 830 / 830 (nessuna modifica al codice) |
| Codice morto (vulture ≥80%) | nessuna segnalazione |
| Candidati al 60% | 22 (azioni, ingest, promemoria, fusioni): tutti usati da altri moduli, rotte o scheduler |
| Complessità C o più | `known_at` C, `_group` C, `handle_contact_reply` C, `find` C, `merge` D |
| Indice di manutenibilità | tutti i file in rango A |

Decisione: nessuna cancellazione e nessuna semplificazione. Le funzioni complesse sono coperte dai test di dominio
ma non da una suite eseguibile in locale: riscriverle senza prova del comportamento identico costa più del guadagno.
Da riprendere solo se un'altra tappa tocca quel file.
