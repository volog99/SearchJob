# Errori della tappa T2 delle missioni del collaudo

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | Il modello d'ingresso della rotta `POST /collaudo/verdetti` si chiamava `CollaudoVerdictIn` come lo schema del modulo `collaudo`: il client generato avrebbe avuto due tipi con lo stesso nome | Banale | Missioni T2 | Un modello di rotta che estende uno schema del modulo prende un nome suo (`CollaudoVerdictPost`). [controllo: `test_error_rules_contracts.py::test_53_979_a_new_model_does_not_reuse_a_class_name`] |
| 2 | `py -3 -I scripts/genera_mappa.py` su Windows si ferma con `UnicodeEncodeError` (la freccia `→` in cp1252) se non si passa `-X utf8` | Banale | Missioni T2 | Su Windows gli script che stampano testo del repo si lanciano con `-X utf8` (o scrivono in UTF-8 da sé). [scritta: nessun controllo] |
