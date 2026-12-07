# Errori della tappa T3b (dati ESCO scaricati dall'app)

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 900 | `get_page(..., limit: int = PAGE)`: il valore predefinito si fissa quando la funzione è definita, quindi il test che abbassava `esco_fetch.PAGE` a 2 non avrebbe cambiato la richiesta (visto prima di eseguire i test) | Banale | T3b dati ESCO | Una costante che i test cambiano con `monkeypatch` si legge dentro la funzione, mai come valore predefinito di un parametro. Controllo: `backend/tests/jobs/test_esco_install.py` conta le pagine richieste con `PAGE = 2` |
| 901 | Nell'API ESCO `offset` è il numero della pagina, non della voce (`offset=1&limit=2` dà la terza e la quarta voce), e la ricerca «più recente» ha 2942 mestieri contro i 3039 delle versioni v1.2.0 e v1.2.1: a memoria si sarebbe paginato male | Medio | T3b dati ESCO | Un'API esterna si prova dal vivo con poche richieste (paginazione, ultima pagina, oltre la fine) prima del parser, come la regola 460; il server finto dei test riproduce la paginazione verificata |
