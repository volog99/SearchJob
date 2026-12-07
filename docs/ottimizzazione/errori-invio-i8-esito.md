# Errori invio-i8-esito: esito a tre segnali e rilevamento dei CAPTCHA

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| i8-1 | `@pytest.mark.parametrize` con un parametro chiamato `request` (nome riservato di pytest): errore di raccolta del file intero | Banale | I8 esito | Nei test parametrizzati niente `request` come nome di parametro (si usa `sent`, `req`); lo segnala pytest alla raccolta |
| i8-2 | `outcome.py` e `captcha.py` scritti insieme ai test, prima di vederli rossi: il rosso è stato provato solo dopo, con 21 mutazioni (`scripts/mutate.sh`), tutte rilevate | Banale | I8 esito | TDD anche nei moduli nuovi: prima il test rosso sul contratto vecchio, poi il codice. Se il rosso si salta, ogni guardia si prova con `mutate.sh` prima del commit |
