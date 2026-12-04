# Errori della progettazione (Carlo), da riunire in errori.md a fine blocco

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| C1 | Brief dello spec «Provider AI liberi» senza l'obbligo di seguire ogni percorso dei dati verso il cloud (ruoli automatici, riprove, Revisore): lo spec è uscito con 5 ALTA, poi 1 ALTA nuova; costo un critico, due correzioni e un ricontrollo (~225k token di subagent) | Medio | Progettazione (Carlo) | Ogni brief di spec che tocca privacy chiede una tabella «dato → percorsi → controllo» verificata sul codice; il critico fresco parte sempre prima di portare lo spec all'utente |
| C2 | Conversazione di progettazione cresciuta fino a 152k token a chiamata: log, corpi di PR e diff letti qui invece che delegati | Medio | Progettazione (Carlo) | Nella conversazione di progettazione solo rapporti brevi; log e diff a un subagent o alla sessione di esecuzione; a 100k si chiude il blocco e si riparte dal quaderno |
| C3 | Detto all'utente che serviva `claude attach` per sbloccare J2-bis, mentre il messaggio inviato con SendMessage è arrivato da solo | Banale | Progettazione (Carlo) | Dopo un SendMessage a una sessione ferma su una domanda si aspetta l'avviso di consegna; si chiede un'azione all'utente solo se il messaggio risulta trattenuto |
| C4 | Contatore errori azzerato passando al registro unico senza riportare gli errori della conversazione in corso (C1–C3, C5) | Medio | Progettazione (Carlo) | Quando cambia il registro, prima si scrivono nel nuovo gli errori non registrati della sessione, poi si mostra il conteggio |
| C5 | Critica dello spec chiesta a un agente generico, respinta dall'hook `agent_guard` | Banale | Progettazione (Carlo) | Critica di spec sempre con `critico-spec`, correzioni con `fixer-spec` |
