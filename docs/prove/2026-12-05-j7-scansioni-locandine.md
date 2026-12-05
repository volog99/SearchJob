# Prova J7 da fare con l'utente: bandi scansionati e locandine (spec js-formati §9)

La prova di accettazione (J7, 05/12/2026) ha letto col browser i siti e 3 PDF con testo; i risultati sono in
`docs/ottimizzazione/js-formati.md`. Restano 2 bandi scansionati e 2 locandine, che non si sono potuti provare
dall'agente:
- **Tesseract** su questo PC è in `C:\Program Files\Tesseract-OCR` ma non è nel `PATH` e ha solo le lingue `eng` e
  `osd`, mentre SearchJob chiede `ita+eng` (`documents/ocr.py`): senza `ita.traineddata` l'OCR non parte e la
  scansione resta «da verificare».
- **Locandine e scansioni lette male** passano dal modello con la visione sul PC (`documents/vision.py`, es.
  `qwen3-vl` su Ollama): serve Ollama acceso, e la regola è mai browser e Ollama insieme (errore 588). Dal 05/12/2026 (provider AI liberi) il cloud solo se scelto per il Lettore di foto.

## Prima (una volta)
1. Scarica `ita.traineddata` (repo `tesseract-ocr/tessdata_fast`, file `ita.traineddata`) in
   `C:\Program Files\Tesseract-OCR\tessdata\`.
2. Aggiungi `C:\Program Files\Tesseract-OCR` al `PATH` dell'utente (Impostazioni di Windows → Variabili d'ambiente),
   poi chiudi e riapri SearchJob. Verifica in un terminale nuovo: `tesseract --list-langs` mostra `ita`.
3. In Impostazioni → AI, un modello locale con la visione (es. `qwen3-vl`) acceso in Ollama.

## Passi (con SearchJob aperto, nessun altro programma pesante, browser di SearchJob non in uso)
1. **Bando scansionato 1 e 2:** cerca su un albo pretorio comunale due bandi di concorso pubblicati come scansione
   (PDF dove il testo non si seleziona). In «Aggiungi annuncio» incolla il link del PDF nel campo «Link dell'annuncio».
   - Atteso: l'annuncio si crea con mansione, ente e scadenza; nell'esportazione la colonna «Letto con» dice «documento».
   - Se Tesseract manca: messaggio in italiano che il documento va verificato, nessun errore tecnico.
2. **Locandina 1 e 2:** due locandine di offerte (immagine JPG/PNG grande, ad esempio dalla pagina di un centro per
   l'impiego o di un'agenzia). Stesso percorso con il link dell'immagine.
   - Atteso: testo letto dall'OCR; se l'OCR è incerto, riletto dal Lettore di foto (sul PC finché non scegli un altro provider in Impostazioni → AI).
3. **Allegato di un annuncio:** apri un annuncio con un PDF allegato → «Cerca allegati nella pagina» → «Salva nei documenti».
   - Atteso: il file finisce nei Documenti con la categoria annuncio; un PDF che all'apertura va solo a una pagina
     (`/OpenAction` con `/GoTo`) si salva, uno che apre un indirizzo web o un programma viene rifiutato con un
     messaggio chiaro che dice quale azione ha trovato (decisione dell'utente del 05/12/2026).

## Da annotare
Per ogni file: secondi, testo letto sì/no, campi trovati, eventuale messaggio. Niente nomi, titoli o dati di terzi
in questo documento: solo i numeri, in `docs/ottimizzazione/js-formati.md` (sezione «Prova di accettazione»).
