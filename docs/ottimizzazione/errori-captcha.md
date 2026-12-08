# Errori della tappa «Avviso CAPTCHA visibile»

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| C-1 | Il lavoro `inquiry.run` partiva senza `profile_id`: `/tasks/active` non trovava il proprietario, quindi con più utenti l'indagine non compariva in «Attività» a chi l'aveva avviata (la vedeva solo l'amministratore) | Medio | Indagine, avviso CAPTCHA | Ogni lavoro di un utente porta `profile_id` nel payload; il test del servizio lo controlla (`backend/tests/inquiry/test_service.py`) |
| C-2 | L'avviso del CAPTCHA a finestra chiusa era montato nel pulsante del dettaglio: senza il dettaglio aperto non compariva | Medio | Indagine, avviso CAPTCHA | Un avviso su un lavoro in background parte da un componente sempre montato (barra di stato), mai dalla pagina che l'ha avviato (`frontend/tests/unit/avviso-captcha.test.tsx`) |
| C-3 | PR rossa in CI: `mountInRouter` ha il nodo corrente condiviso tra i file; un albero lasciato montato da un altro test ridisegnava la sonda al `rerender`, con l'hook montato due volte (verde da solo, rosso nella suite) | Grave | Indagine, avviso CAPTCHA | Un test che conta effetti (avvisi, chiamate) e non usa il router monta una radice propria con `mount` (`frontend/tests/unit/avviso-captcha.test.tsx`) |
| C-4 | Frase di fine attesa scritta solo sul ritorno normale di `_wait`: con un errore l'avviso senza scadenza restava acceso | Medio | Indagine, avviso CAPTCHA | Ciò che spegne un avviso persistente sta in un `finally` (`backend/tests/inquiry/test_handoff.py`) |
