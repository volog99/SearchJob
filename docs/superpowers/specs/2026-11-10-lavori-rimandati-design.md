# Lavori rimandati delle Fasi 10 e 11 — design

Fonte: le sezioni «Rimandati» delle retrospettive delle fasi 10 e 11 (file tolti nella pulizia, vedi la storia di git).

## Scelte dell'utente (10/11/2026)
- **Lavori:** tutti e cinque.
- **PDF scansionati:** l'AI locale rilegge **tutte** le pagine scansionate (non solo quelle incerte).
- **Stima del costo:** su **tutti** i pulsanti AI al clic, con un componente unico.
- **Preferenze:** si salvano da sole; il Supporto Formazione e Lavoro (SFL) si sposta in Obblighi.

## R1. Pagine scansionate dei PDF lette dall'AI locale
1. **Pagine scansionate:** `readers/pdf.read_pdf` segna le pagine passate dall'OCR (meno di 30 caratteri di
   testo).
   - `Extraction` porta il testo per pagina (`pages`) e gli indici delle pagine scansionate (`scanned`).
2. **Con un modello AI sul PC con la visione** (stesso controllo di `documents/vision.py`):
   - ogni pagina scansionata si disegna a 200 DPI (pypdfium2), diventa un JPEG ridotto e va all'AI locale;
   - il testo letto sostituisce quello dell'OCR di quella pagina; le pagine con testo restano com'erano;
   - si prova anche senza Tesseract.
3. **Limiti e metodo di lettura:**
   - al massimo 50 pagine per documento: le altre restano con l'OCR e il motivo è scritto nel messaggio;
   - avanzamento «Pagina 3 di 12 con l'AI sul PC»;
   - `read_method`: `ai_locale` se tutte le pagine sono scansionate, altrimenti `testo+ai_locale`.
4. **Senza modello locale con visione:** tutto come oggi, nessuna pagina disegnata in più. Si controlla prima di
   disegnare.
5. **Privacy:** immagini mai al cloud; si riusa `run_role(local_only=True, images=…)`.

## R2. Stima del costo sui pulsanti AI
1. **Backend `ai/estimate.py`:** `estimate(session, role, user_id, calls=1) -> Estimate(eur, local)`.
   - Se il primo modello della catena del ruolo è locale: `local=True`, `eur=0`.
   - Altrimenti la media delle ultime 5 chiamate riuscite del ruolo.
   - Senza storico: il prezzo del catalogo del primo modello × token tipici (ingresso 3.000, uscita metà del
     `max_tokens` del ruolo).
   - Moltiplicato per `calls` (es. «Rafforza il CV» = 2 chiamate).
2. **Rotta:** `GET /ai/estimate?role=…&calls=…` → `{eur, local, text}`.
   - `text` è già pronto: «gratis, sul PC», «meno di 1 centesimo», «circa 2 centesimi», «circa 0,15 €».
3. **Frontend:** componente `AiCost` (`components/Common/AiCost.tsx`) che mostra il testo nel pulsante o
   accanto.
   - **Pulsanti che lo usano:** «Rafforza il CV», «Indaga», lettera del profilo (sostituisce `estimate_eur`, che
     resta come alias), «Genera CV» in inglese, preparazione del colloquio, revisione delle fonti trovate (oggi in
     token).
   - L'elenco completo si ricava con `grep` dei pulsanti che chiamano un ruolo AI al clic.
4. **Profilo vuoto o nessun provider:** «AI non collegata» (nessun errore).

## R3. Lingue e patenti modificabili nel Profilo
1. **Cataloghi nuovi** (`catalog/lingue.yaml`, `catalog/patenti.yaml`) registrati in `catalog/builtin.py`:
   - **`lingue`:** circa 40 lingue utili in Italia, con i nomi italiani presi da CLDR (Unicode-3.0, citato in
     testa).
     - Europee: italiano, inglese, francese, spagnolo, tedesco, portoghese, rumeno, albanese, polacco, ucraino,
       russo…
     - Extraeuropee: arabo, cinese, hindi, bengalese, punjabi, urdu, tagalog, wolof…
     - Ogni voce ha dei sinonimi (es. «English»).
   - **`patenti`:** categorie dell'art. 116 del Codice della Strada, ognuna con una breve descrizione di cosa
     permette di guidare: AM, A1, A2, A, B1, B, BE, C1, C1E, C, CE, D1, D1E, D, DE.
     - La CQC (merci o persone) non è una categoria: resta l'interruttore `cqc`.
2. **Profilo** (`SheetDetails`): le sezioni Lingue e Patenti hanno «Modifica».
   - **Lingua:** scelta dal catalogo (`CatalogPicker`) e livello A1–C2 o «Madrelingua» con `QuickChoices`.
   - **Patente:** categorie dal catalogo, CQC sì/no, scadenza.
   - Si salva con la rotta esistente `PUT /profiles/{id}/sheet/{section}`: le voci nuove sono «inserite da te»,
     quelle venute da un documento lo restano.
3. **Campi vuoti:** consentiti. Una voce senza lingua o senza categorie non si salva e non rompe nulla.

## R4. Preferenze salvate da sole e SFL in Obblighi
1. **Salvataggio automatico:** ogni modifica alle Preferenze si salva 800 ms dopo l'ultima (debounce).
   - Si vede «Salvataggio…» e poi «Salvato ✓»; un errore si mostra con `errorText` e permette di riprovare.
   - Uscendo dalla pagina si salva subito quello che è in sospeso (flush).
   - Il pulsante «Salva» sparisce; «Azzera tutto» resta, con la conferma.
2. **SFL in Obblighi:** il riquadro «Supporto Formazione e Lavoro» si sposta dalle Preferenze alla pagina
   Obblighi.
   - Contiene l'interruttore, la data dell'ultima conferma su SIISL e la prossima scadenza calcolata.
   - I dati restano dove sono (`preferences.sfl_attivo`, `sfl_ultima_conferma`): nessuna migrazione.
   - Il link del promemoria (`applications/sfl.py`) porta a `/obblighi`.

## Privacy e regole
- **Immagini:** solo AI locale. Il registro AI non deve mai avere una chiamata cloud per R1 (test con il provider
  cloud finto che fallisce se chiamato).
- **Profilo vuoto:** stima, cataloghi, editor e salvataggio automatico funzionano anche con il profilo vuoto.
- **Test:** provider finti, nessun token.
