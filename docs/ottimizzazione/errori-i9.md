# Errori I9: apprendimento ed esportazione

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| I9-1 | Unendo I3 (riga dell'informativa in fondo all'email) con I1b (verifica dei fatti sulla lettera), «Da solo» non avrebbe inviato nessuna email di primo contatto: la riga era presa per un fatto inventato, e la firma non veniva più tolta dal testo per il Selezionatore. Ogni ramo da solo era verde | Grave | Invio automatico I9 | Un testo aggiunto al corpo dell'email si toglie in `selector.split_signature`, unico punto che separa lettera e coda. Tappe parallele che toccano lo stesso materiale si provano unite prima della PR. Controllo: `test_selector.py` e `test_auto_apply.py` |
| I9-2 | Il sollecito usava l'indirizzo dell'annuncio anche quando la candidatura era partita al referente o dal modulo, e una consegna incerta liberava il segno permettendo un secondo invio | Grave | Invio automatico I9 | Il destinatario è quello dell'evento «inviata» e solo per il canale email; `DeliveryUncertain` tiene il segno. Controllo: `test_followup_auto.py` |
