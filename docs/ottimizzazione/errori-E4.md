# Errori della tappa E4

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 695 | Unendo due contatti si perdevano il segno «indirizzo che rimbalza» e le proposte di unione già scartate (trovato dal controllo della regola 401) | Medio | E4 errori | Ogni colonna nuova del contatto si considera in `merge`. Limite: un indirizzo che rimbalza finito in `alt_values` perde il segno (vale solo per `email`). Controllo: `backend/tests/test_error_rules_contracts.py::test_401_merging_contacts_considers_every_column`, `backend/tests/contacts/test_service.py::test_merge_keeps_bounced_address_and_discarded_proposals` |
| 696 | Funzione d'aiuto `tested` in un file di test: pytest la raccoglieva come test e falliva per la fixture mancante | Banale | E4 errori | I nomi degli aiuti nei test non cominciano con «test». Controllo: `backend/tests/test_error_rules_contracts.py` (pytest ferma il giro con «fixture not found») |
