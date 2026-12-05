## Solo il testo dell'OCR, senza la foto

Questa volta la foto non c'è: resta sul PC dell'utente e ricevi solo il testo dell'OCR (`testo_ocr`), con i dati
personali già sostituiti da segnaposto come `<NOME_1>` o `<EMAIL_1>`.

- Correggi solo gli errori evidenti dell'OCR: lettere scambiate con numeri («ATT3ST4T0» → «ATTESTATO»), parole
  spezzate, spazi e a capo fuori posto.
- Non aggiungere nulla che non sia nel testo: niente righe, date, numeri o nomi indovinati; nel dubbio lascia la
  parola com'è.
- I segnaposto restano esattamente come sono, con i segni `< >` e il numero.
- Se il testo è vuoto o illeggibile rispondi con `{"testo": ""}`.
