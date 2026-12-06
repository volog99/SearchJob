## Cosa cambia (tappa R7b del ridisegno variante F: ciò che R7 aveva rimandato)
- **Primo avvio in 4 passi (C8):** «Il tuo CV» (letto sul PC senza AI, `profiles/quick_read.py`: nome, email, telefono, patenti, mai dai documenti d'identità) → «Collega l'AI» (+ «Con quale AI leggere foto e siti» solo se serve) → «I dati letti» (correggibili sul posto, «Giusto, continua») → «Cosa cerchi e dove». Il passo della password resta solo se la cassaforte non si è aperta da sola; il profilo nasce al passo del CV con il nome provvisorio «Il mio profilo» (se c'è già, «Il mio profilo 2»…) e si rinomina al passo dei dati. «Salta» dell'AI diventa «Continua senza AI».
- **Lettura animata (F36):** nell'anteprima di un documento il pulsante «Mostra la lettura»: pagina come immagine, parole che si accendono, dati della scheda trovati sulla pagina in verde con la loro etichetta, «Rivedi la lettura», pagine avanti e indietro; «meno movimento» = tutto subito. `documents/layout.py` e le rotte `GET /documents/{id}/reading` e `/page-image`: calcolate al momento sul PC (PDF con testo o OCR locale), mai salvate né mandate a un'AI.
- **Attestati completi (F37):** `durata`, `esito`, `numero` (e `scadenza`) nel modulo e nella riga della scheda; l'AI li tiene **solo se scritti nel documento** (`profiles/proposals.py::grounded`, ruolo `analista_documenti` aggiornato). Titolo «Dove li metto?» per i documenti generici nella finestra «Dati trovati».
- **«Inserito a mano» (F39):** una voce modificata porta `manual_fields` (solo i campi cambiati, messi dal server); la scheda scrive «inserito a mano: Ente»; l'avviso «Salvato» ha «Annulla» che rimette la voce com'era, con la sua provenienza, solo se è ancora quella appena salvata.
- Prove in `docs/prove/ridisegno/R7b.md` (1366×768, tema scuro, prima/dopo/prototipo), migliorie in `docs/design/migliorie/R7b.md`, errori R7b-1…5 in `docs/ottimizzazione/errori-ridisegno.md`.

## Deviazioni dal prototipo e dallo spec (e cosa NON è fatto)
- Senza AI il primo avvio legge solo nome, email, telefono e patenti: non promette «4 esperienze, 1 attestato» (C19), che sono dell'AI. Il passo «I dati letti» non ha «Giusto / Correggi» per voce ma campi modificabili.
- La lettura animata sta nell'anteprima del documento, non in una finestra a tre colonne durante il caricamento: il worker non manda eventi per pagina e campo, le posizioni si calcolano al momento. Niente «Verifica» né «Conferma e aggiungi» nella lettura (la conferma resta in «Dati trovati»).
- **Nessuna migrazione dei dati:** i campi dell'attestato e `manual_fields` sono facoltativi, le schede salvate si leggono com'erano; le Certificazioni (`certificates`) e il CV generato non usano ancora i campi nuovi.
- «Dove li metto?» è solo un titolo sull'elenco già esistente: nessuna proposta nuova di Preferenze o di mese d'inizio. Manca anche il segno «da una risposta in chat» (arriva con R8) e la riga «Ultima modifica alle … · Annulla».
- «Senza AI: ricerca per data e distanza» (F40 intero) resta a T13. Contrasto non rimisurato (colori solo di token; `info` e `success` sulla pagina bianca).
- Il testo «inserito da te» della scheda diventa «inserito a mano» (come nel prototipo); nelle Offerte (R8) resta com'era.
- Il «prima» del primo avvio è `R7/primo-avvio-dopo.png` (main com'era), perché il giro iniziale non si ripete su un database già usato.

## Errori nuovi
R7b-1 … R7b-6 in `docs/ottimizzazione/errori-ridisegno.md` (sezione R7b).

## Prove
Backend 61 passati nei sei file toccati (`test_sheet`, `test_manual`, `test_proposals`, `test_quick_read`, `test_layout`, `test_documents_manage`), ruff pulito; `bun test tests/unit` 689 passati; biome e tsc puliti; client rigenerato e allineato; mutazione sulla guardia di fedeltà rilevata (anche in `scripts/mutazioni.py`); E2E locali (Ollama spento, porta 8031) `profile-r7b`, `onboarding`, `profile-manual`, `documents`, `profile`, `profile-r7`: 25 passati su 25 con il setup. JS iniziale 594,7 KB (R7 593,5 KB, +0,2 %). Merge di `origin/main` fatto (nessun conflitto).

## Riga del registro (per il piano)
`| R7b | #168 | fatta: primo avvio in 4 passi con il CV letto sul PC senza AI (`profiles/quick_read.py`, `Onboarding/CvStep.tsx`, `DataStep.tsx`), lettura animata F36 (`documents/layout.py`, `DocumentReading.tsx`, rotte `reading` e `page-image`), attestati completi F37 (durata, esito, numero, solo se scritti nel documento; «Dove li metto?»), «inserito a mano» sul campo cambiato con Annulla F39 (`manual_fields`); non fatti: lettura durante il caricamento con eventi del worker, esperienze e attestato letti senza AI, segno «da una risposta in chat»; critico e migliorie in docs/design/migliorie/R7b.md |`

🤖 Generated with [Claude Code](https://claude.com/claude-code)
