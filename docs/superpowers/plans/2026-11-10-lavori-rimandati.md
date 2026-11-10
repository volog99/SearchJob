# Lavori rimandati — piano

**Spec:** `docs/superpowers/specs/2026-11-10-lavori-rimandati-design.md` · **Riuso:**
`docs/riuso/2026-11-10-ricerca-lavori-rimandati.md`

Ogni milestone è una PR che si unisce a `main` appena è verde. Per ognuna:
- TDD, poi `scripts/quick.sh` durante il lavoro e `scripts/check.sh` alla fine;
- aggiornare `docs/avvio.md` ed `errori.md` se nasce una regola nuova.

## R1. Pagine scansionate dei PDF con l'AI locale (backend)
- **`readers/__init__.py`:** `Extraction` ha in più `pages: list[str]` e `scanned: list[int]`.
- **`readers/pdf.py`:**
  - `read_pdf` restituisce un `Extraction` completo;
  - `render_page(data, index, dpi=200) -> bytes` (JPEG) riusa il disegno di pypdfium2.
- **`documents/vision.py`:**
  - `available(session, profile_id) -> bool`: c'è un modello locale con la visione. Si usa la funzione del
    runner che filtra la catena, senza chiamate.
  - `read_pdf_pages(session, doc, data, pages)`: rilegge le pagine una per una, con l'avanzamento.
- **`ingest.run_extract`:**
  - PDF con pagine scansionate e modello disponibile: le pagine vengono rilette, il testo viene ricomposto e
    `read_method` diventa `ai_locale` o `testo+ai_locale`;
  - massimo 50 pagine, il resto resta all'OCR con un messaggio;
  - `commit()` prima di ogni `report` (regola 148).
- **Test:**
  - PDF di due pagine (una testo, una immagine) con un provider locale finto: la pagina immagine viene letta;
  - senza modello locale: nessuna pagina disegnata;
  - il provider cloud finto non viene mai chiamato;
  - limite delle 50 pagine (con il limite abbassato nel test);
  - senza Tesseract.

## R2. Stima del costo AI
- **`ai/estimate.py`:** `Estimate`, `estimate(session, role, user_id, calls)` e `cost_text(eur, local)`.
- **Rotta:** `GET /ai/estimate` in `api/routes/ai_settings.py` o in un file nuovo se cresce troppo.
- **`components/Common/AiCost.tsx`:** usato da «Rafforza il CV», «Indaga», lettera, CV in inglese, colloquio e
  fonti trovate. L'elenco si fa con `grep` dei pulsanti AI al clic.
- **Test backend:**
  - catena con modello locale → «gratis, sul PC»;
  - storico di 5 chiamate → media;
  - senza storico → prezzo del catalogo;
  - nessun provider → «AI non collegata».
- **E2E:** il testo della stima nel pulsante «Rafforza il CV» (rotta simulata).

## R3. Lingue e patenti nel Profilo
- **Cataloghi:** `catalog/lingue.yaml` e `catalog/patenti.yaml`, registrati in `catalog/builtin.py`.
- **Profilo:** `components/Profile/LanguagesEditor.tsx` e `LicencesEditor.tsx`, aperti da «Modifica» nelle
  sezioni di `SheetDetails`. Usano `CatalogPicker`, `QuickChoices` e `PUT /sheet/{section}`.
- **Test backend:**
  - i cataloghi rispondono alle ricerche, anche per sinonimo («English») e senza accenti;
  - nel catalogo `patenti` ci sono tutte le categorie dell'art. 116.
- **E2E:**
  - aggiunge «Inglese B2» e «Patente C + CQC»: il Profilo le mostra e l'anteprima del CV le contiene;
  - una voce vuota non si salva.

## R4. Preferenze salvate da sole e SFL in Obblighi
- **Dipendenza:** `bun add use-debounce@10.0.3`.
- **Hook comune** `hooks/useAutosave.ts`:
  - debounce di 800 ms, `flush` all'uscita dalla pagina;
  - stato «Salvataggio… / Salvato ✓ / errore con Riprova».
- **`preferenze.tsx`:** tolto «Salva», messo l'indicatore; tolto il riquadro SFL.
- **`obblighi.tsx`:** riquadro «Supporto Formazione e Lavoro» con interruttore, data e prossima scadenza.
- **`applications/sfl.py`:** il link del promemoria porta a `/obblighi`.
- **E2E:**
  - una preferenza cambiata e la pagina ricaricata senza premere nulla: il valore è salvato;
  - la SFL si attiva in Obblighi e mostra la scadenza;
  - le Preferenze non hanno più il riquadro.
- **Kit comune:** la regola «salvataggio automatico» va aggiunta alla skill `searchjob-dev`.

## Fine
- Aggiornare `docs/ottimizzazione/fase-11.md`:
  - sezione «Rimandati» svuotata;
  - consumo dei 4 blocchi.
- Aggiungere a `docs/prove/fase-11.md`:
  - PDF scansionato di 10 pagine con Ollama;
  - stime visibili;
  - lingue e patenti;
  - Preferenze senza «Salva».
