# Errori della tappa E1 (copertura del registro)

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| E1-1 | Il piano partiva da numeri di un'euristica non verificata: 6 righe «rotte» che avevano già `\|`, e 306 voci «con un controllo» contate sulle parole | Banale | E1 | I numeri sul registro si prendono da `scripts/copertura_errori.py` e `scripts/controlla_errori.py`, che leggono `\|` e verificano che il controllo citato esista |
