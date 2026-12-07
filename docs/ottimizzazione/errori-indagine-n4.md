# Errori indagine-n4: pulsante e finestra dell'indagine

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| n4-1 | Revisione #250: «Aggiorna» in attesa di conferma viveva solo nello stato della pagina: dopo un ricaricamento «Avvia» confermava senza rifare la raccolta | Medio | Indagine N4 (revisione) | Ciò che una conferma in due passi deve eseguire si salva sul server con la richiesta in attesa; test `backend/tests/inquiry/test_service.py::test_refresh_survives_the_cost_confirmation` |
| n4-2 | Revisione #250: «Rifai il giudizio» si deduceva da una fonte «testo incollato», che resta anche dopo il nuovo giudizio | Medio | Indagine N4 (revisione) | Lo stato «da rifare» lo dice il server (`InquiryOut.stale`), mai dedotto da un testo descrittivo; test `backend/tests/inquiry/test_service.py::test_stale_says_when_pasted_text_waits_for_a_new_judgement` |
| n4-3 | Revisione #250: l'attesa del capo (3 minuti) si vedeva solo a finestra aperta | Medio | Indagine N4 (revisione) | Un lavoro che aspetta una persona entro un tempo si annuncia anche fuori dalla sua finestra; test `frontend/tests/unit/indagine-n4.test.tsx` («a finestra chiusa») |
