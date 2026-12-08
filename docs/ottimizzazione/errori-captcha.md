# Errori della tappa «Avviso CAPTCHA visibile»

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| C-1 | Il lavoro `inquiry.run` partiva senza `profile_id`: `/tasks/active` non trovava il proprietario, quindi con più utenti l'indagine non compariva in «Attività» a chi l'aveva avviata (la vedeva solo l'amministratore) | Medio | Indagine, avviso CAPTCHA | Ogni lavoro di un utente porta `profile_id` nel payload; il test del servizio lo controlla (`backend/tests/inquiry/test_service.py`) |
| C-2 | L'avviso del CAPTCHA a finestra chiusa era montato nel pulsante del dettaglio: senza il dettaglio aperto non compariva | Medio | Indagine, avviso CAPTCHA | Un avviso su un lavoro in background parte da un componente sempre montato (barra di stato), mai dalla pagina che l'ha avviato (`frontend/tests/unit/avviso-captcha.test.tsx`) |
