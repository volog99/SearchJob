# Fase 11 — «Crea CV» ottimizzato per i filtri online e importazione dei documenti

## Contesto
L'utente chiede due cose:
- **«Crea CV»:** migliorarlo il più possibile, con tutti gli strumenti per il miglior CV ottimizzato per i filtri
  online (ATS);
- **importazione dei documenti:** leggere meglio documenti, foto e immagini di qualsiasi formato, catalogarli e
  ordinarli, e al primo caricamento mostrare in una finestra tutti i dati trovati e come sono stati ordinati.

Si segue la regola del flusso: idee → spec → ricerca di riuso → piano → approvazione.

### Scelte dell'utente (fase idee)
- **Strumenti CV:** tutti e quattro:
  - punteggio ATS per annuncio;
  - editor prima di generare;
  - arricchimento guidato;
  - modelli ATS con controllo finale del PDF.
- **Foto:** OCR locale migliorato più AI locale con visione (Ollama). Niente cloud per le immagini (regola della
  privacy).
- **Finestra:** una sola a fine analisi, con un riquadro per documento.
- **Formati:**
  - foto dal telefono (HEIC, più pagine);
  - DOC, ODT, RTF;
  - PDF difficili (misti, protetti senza password di apertura, con tabelle);
  - HTML, EML con allegati, ZIP.

### Com'è oggi (esplorazione)
**CV**
- **Modelli:** `moderno`, a colonna singola, con le competenze come «chip» (le parole si attaccano quando i
  filtri estraggono il testo), ed `europass`, a griglia a 2 colonne, meno adatto ai filtri.
  - File: `cv/render.py`, `templates/*.html.j2`, `cv/docx.py`.
- **Punteggio ATS minimo:** `jobs/ats.py` `ats_score`, con 0,75 parole chiave e 0,25 titolo.
- **Controlli esistenti:**
  - `cv/keywords.py`: solo parole già nel profilo;
  - `cv/quality.py`: regole fisse;
  - `pdf_has_text`: esiste ma non viene usato.
- **Mancano:** un'API per modificare la scheda (`PATCH /profiles` cambia solo `name` e `apply_mode`), la foto e
  l'ordine delle sezioni (fisso nel modello).

**Documenti**
- **Lettura** (`documents/extract.py`, `ocr.py`):
  - **PDF:** se tutto il PDF ha meno di 20 caratteri si fa l'OCR delle sole immagini incorporate, quindi i PDF
    misti perdono le pagine scansionate;
  - **Tesseract:** senza preparazione dell'immagine né parametri;
  - **HEIC:** dichiarato ma Pillow non lo apre;
  - **DOC, ODT, RTF, HTML, EML, ZIP:** errore «Formato non supportato»;
  - **TIFF:** solo la prima pagina.
- **Categorie:** `identita | lavoro | formazione | cv_generati | altro`; `doc_type` è testo libero deciso dall'AI.
- **Fronte/retro:** solo da unire a mano (`POST /documents/{id}/pair`).
- **Fine analisi:** nessun «lotto di caricamento»; si sa solo con `phase`/`progress` per documento.


## Specifica

### A. Lettura dei documenti (qualsiasi formato, sul PC)
1. **PDF pagina per pagina:**
   - una pagina con meno di 30 caratteri di testo si disegna a 300 DPI (pypdfium2) e passa all'OCR;
   - l'ordine delle pagine resta;
   - PDF protetti senza password di apertura: `decrypt("")`; altrimenti il messaggio «serve la password».
2. **Tabelle** (pdfplumber), per estratto INPS e scheda anagrafica professionale: le righe diventano testo
   «colonna: valore» prima dell'AI.
3. **Foto e scansioni:** preparazione con OpenCV:
   - raddrizza (OSD di Tesseract), corregge la prospettiva della foto (il contorno più grande con 4 lati);
   - toglie le ombre, raddrizza il testo inclinato, pulisce;
   - prova due versioni (grigio e bianco/nero) e tiene quella con la confidenza OCR più alta.
4. **Parametri di Tesseract:** `--oem 1 --dpi 300`, `ita+eng`; `--psm` scelto per tipo (pagina 3, colonne 4,
   tessere 11).
   - La confidenza media si salva in `Document.ocr_confidence`.
5. **Confidenza bassa** (sotto 60): se c'è un modello AI **locale** con visione (Ollama, capacità «visione» del
   catalogo, es. qwen3-vl), legge l'immagine. Mai il cloud, nemmeno su richiesta.
6. **Formati:**

   | Formato | Come si legge |
   |---|---|
   | HEIC | pi-heif |
   | TIFF su più pagine | si leggono tutte le pagine |
   | ODT | zip + `content.xml` |
   | RTF | striprtf |
   | DOC | `soffice --headless` se installato, altrimenti «salvalo come DOCX o PDF» |
   | HTML | parsel |
   | EML | testo, e ogni allegato diventa un documento a sé |
   | ZIP | ogni file diventa un documento a sé |

   - Limiti per lo ZIP: al massimo 200 file, 100 MB in tutto, rapporto di compressione al massimo 100, al massimo
     2 livelli, solo in memoria.
7. **Più foto dello stesso documento:** nel caricamento di più immagini compare «Unisci in un solo documento
   (pagine)». Le foto diventano un PDF unico.
8. **Errori chiari:** ogni formato o file illeggibile dice cosa fare.

### B. Catalogo e ordine
1. **Riconoscimento del tipo, prima e senza AI:** parole chiave ed espressioni (con simplemma e rapidfuzz contro
   gli errori dell'OCR). Tipi riconosciuti:
   - CIE e carta d'identità, passaporto (MRZ), patente, permesso di soggiorno, tessera sanitaria e codice fiscale;
   - cedolino, CU, estratto conto contributivo INPS;
   - scheda anagrafica professionale (SAP), DID, patto di servizio;
   - UNILAV/contratto;
   - attestati (sicurezza D.Lgs. 81/08, HACCP, carrelli), diplomi e titoli;
   - CV ed Europass;
   - documenti di invalidità o L. 68/99.

   L'AI (pseudonimizzata) si usa solo se il tipo non si riconosce.
2. **Categorie nuove:** `previdenza` (cedolini, CU, INPS), `impiego` (SAP, DID, patto) e `salute` (invalidità,
   L. 68/99).
   - **`salute` sono dati sensibili** (GDPR art. 9): restano sul PC come i documenti d'identità; l'AI solo se
     locale.
3. **Nome e scadenza:** nome d'archivio come oggi; la scadenza si legge vicino a «SCADENZA» o «VALIDA FINO AL».
4. **Fronte e retro uniti da soli:** due documenti d'identità dello stesso tipo caricati insieme diventano un
   gruppo; il retro è quello con la MRZ o con meno testo. Si possono sempre separare.

### C. Finestra «Dati trovati» (al primo caricamento)
1. **Lotto di caricamento:** ogni caricamento ha un `upload_batch` (id).
   - Rotta nuova `GET /profiles/{id}/uploads/{batch}`: stato di ogni documento e, a fine analisi, il riepilogo.
2. **A fine lotto si apre una sola finestra** con un riquadro per documento:
   - tipo riconosciuto, categoria, nome nuovo e scadenza;
   - qualità della lettura (OCR buono, incerto, letto con l'AI locale);
   - dati trovati divisi per sezione della scheda, ognuno con il suo stato e i pulsanti sul posto:

     | Stato | Pulsanti |
     |---|---|
     | «aggiunto» | Annulla |
     | «da confermare», con il conflitto | Accetta / Rifiuta |
     | «già presente» | — |
   - «Visualizza» il documento;
   - i documenti già caricati prima dicono «già in archivio» e non aprono altri dati.
3. **La finestra si apre solo per i caricamenti fatti ora**, non per le analisi ripetute.
   - Chiusa, si riapre da «Ultimo caricamento» nell'Archivio.

### D. «Crea CV»: studio del CV (pagina nuova `/cv`)
1. **Editor a sinistra:**
   - titolo e profilo (sommario);
   - esperienze con i punti modificabili;
   - competenze in evidenza (al massimo 12) come riga di testo con virgole;
   - ordine delle sezioni trascinabile (dnd-kit sortable), sezioni nascoste;
   - foto sì/no e foto caricata.
   - Le modifiche vanno nella scheda con la provenienza «inserito da te».
   - Le impostazioni del CV (`Profile.cv_settings`: ordine, sezioni nascoste, competenze in evidenza, foto) sono
     facoltative: vuote = come oggi.
2. **Anteprima a destra:** HTML del modello con i dati attuali (`POST /profiles/{id}/cv/preview`), aggiornata
   mentre scrivi (in un iframe `srcdoc` con sandbox).
3. **Modelli:**
   - nuovo **«ATS essenziale»**: colonna singola, solo testo, titoli standard, competenze con virgole, nessuna
     tabella;
   - **«Moderno»** con le competenze come testo e foto facoltativa;
   - **«Europass»** con l'avviso «meno adatto ai filtri online, usalo se l'annuncio lo chiede».

### E. Punteggio ATS e controllo finale
1. **Punteggio per annuncio** (scegli un annuncio salvato o incolli il testo).
   - Riuso `jobs/ats.py`, esteso con i pesi di Resume-Matcher:

     | Voce | Peso |
     |---|---|
     | parole chiave | 0,40 |
     | competenze | 0,20 |
     | titolo | 0,15 |
     | sezioni | 0,15 |
     | date | 0,10 |
   - Titoli delle sezioni riconosciuti in italiano e in inglese; sinonimi ESCO già presenti.
   - **Il risultato mostra:**
     - parole presenti e mancanti;
     - titolo dell'annuncio nel titolo o nel profilo;
     - sezioni standard e date coerenti;
     - consigli in ordine di importanza.
2. **Controllo finale del PDF generato** (pdfplumber, rilettura come fa un filtro). Blocchi che limitano il
   punteggio:
   - testo estraibile (senza: 10);
   - colonna singola e ordine di lettura (senza: 55);
   - nome, email e telefono leggibili nel corpo (senza: 50);
   - esperienze con date (senza: 60).

   Avvisi:
   - caratteri rotti o legature;
   - corpo sotto i 10 pt, più di 3 caratteri tipografici;
   - date in formati diversi o trattini non standard;
   - nome del file;
   - numero di pagine.

   Le regole stanno in `cv/data/ats_rules.yaml`. Il risultato si salva nel report del CV e si mostra con
   «Correggi» quando la correzione è automatica.
3. **Italia:**
   - variante senza foto sempre disponibile;
   - clausola privacy (GDPR art. 13 e D.Lgs. 196/2003) facoltativa, in fondo;
   - date MM/AAAA.

### F. Arricchimento guidato e parole chiave confermate
1. **«Rafforza il CV»:** l'AI (skill nuova `arricchimento` del Redattore) trova i punti vaghi e fa al massimo 6
   domande (numeri, mezzi, risultati).
   - Con le risposte scrive punti nuovi **solo con quei fatti**; la verifica di fedeltà usa le risposte come fatti
     ammessi.
   - I punti nuovi compaiono come proposte da accettare.
2. **Parole chiave confermate:** dalle parole mancanti dell'ATS, «Lo so fare» le aggiunge alle competenze
   («inserito da te»). Il coach dei colloqui avvisa di prepararsi a dimostrarle.
3. **Costi:** l'arricchimento è al clic, con il costo stimato.

### Privacy e regole
- **Immagini e documenti d'identità o sanitari:** mai al cloud.
- **Testo al cloud:** sempre pseudonimizzato.
- **Profilo vuoto:** l'editor e l'ATS funzionano lo stesso (campi «—», punteggio con i motivi).
- **Test:** provider finti e immagini sintetiche (Tesseract non c'è nei test: OCR finto per la parte numerica,
  preparazione dell'immagine provata a parte).


## Piano (milestone, una PR ciascuna, unita a `main` appena verde)
1. **N0. Documenti e mockup**
   - Spec e ricerca salvate.
   - Mockup «Anteprima UI» con due tavole: «Studio CV» (editor, anteprima, ATS) e finestra «Dati trovati».
2. **D1. Lettura robusta**
   - Moduli nuovi: `documents/readers/` (pdf, images, office, mail_zip) e `documents/preprocess.py` (OpenCV).
   - Modifiche a `extract.py` (smista per formato) e `ocr.py` (parametri, confidenza).
   - Migrazione `Document.ocr_confidence`.
   - Dipendenze: pypdfium2, pdfplumber, opencv-python-headless, pi-heif, striprtf.
   - EML e ZIP creano documenti figli in `ingest.py`.
   - Test:
     - PDF misto con una pagina disegnata;
     - TIFF su due pagine;
     - ODT, RTF, EML con allegato;
     - ZIP con file troppo grande o compresso in modo sospetto;
     - immagine sintetica ruotata e in prospettiva raddrizzata;
     - scelta della versione migliore con un OCR finto.
3. **D2. Catalogo**
   - `documents/classify.py`: regole in `documents/data/tipi.yaml`.
   - Categorie nuove: `previdenza`, `impiego`, `salute` (sensibile: niente AI cloud).
   - Scadenza; fronte/retro automatico.
   - Lettura con l'AI locale (`documents/vision.py`, solo provider locale con «visione»).
   - Test:
     - un testo per ciascun tipo, anche con errori dell'OCR;
     - per `salute`, il provider cloud finto fallisce se chiamato;
     - fronte e retro uniti.
4. **D3. Finestra «Dati trovati»**
   - `Document.upload_batch` (migrazione).
   - Rotta `GET /profiles/{id}/uploads/{batch}` con il riepilogo per documento e sezione.
   - Frontend `components/Profile/UploadSummaryDialog.tsx` (aperta da `DropZone` a fine lotto, azioni sul posto
     che riusano undo/accept/reject).
   - «Ultimo caricamento» nell'Archivio.
   - E2E: carica → finestra con i riquadri → «Annulla» e «Accetta».
4b. **(dentro D3) Più foto in un PDF:** l'opzione in `DropZone` e la rotta `POST …/documents?merge_images=true`.
5. **C1. ATS e modelli**
   - `jobs/ats.py` esteso; `cv/ats_pdf.py` (controllo finale) con `cv/data/ats_rules.yaml`.
   - Modello «ATS essenziale», competenze in testo in «Moderno», avviso su «Europass».
   - Rotte `POST /profiles/{id}/cv/ats` (annuncio o testo) e controllo finale salvato nel report.
   - Test:
     - punteggio con i pesi;
     - titoli delle sezioni in italiano;
     - PDF a due colonne finto → blocco a 55;
     - PDF senza testo → 10;
     - email divisa in due pezzi.
6. **C2. Studio CV (editor e foto)**
   - Rotte per modificare la scheda (`PUT /profiles/{id}/sheet/{section}`, con la validazione di `Sheet`).
   - `Profile.cv_settings` (migrazione).
   - `POST …/cv/preview`; foto (documento cifrato `foto_cv`, facoltativa).
   - Pagina `/cv` («Crea CV» nel menu Io) con l'editor, `@dnd-kit/sortable`, l'anteprima, il pannello ATS e
     «Genera».
   - Il pulsante del Profilo porta lì.
   - E2E: modifica del sommario → l'anteprima cambia; riordino delle sezioni; genera.
7. **C3. Arricchimento e parole chiave confermate**
   - Skill `roles/redattore_cv/skills/arricchimento.md` (adattata da Resume-Matcher, Apache).
   - Rotte domande → risposte → proposte; fedeltà con le risposte come fatti.
   - «Lo so fare» dal pannello ATS; avviso nel coach.
   - Test: domande con un provider finto; un fatto inventato rifiutato.

Ogni milestone:
- **Test e controlli:** TDD; `scripts/quick.sh` durante; `scripts/check.sh` a fine milestone.
- **Documenti:** `docs/avvio.md`; retrospettiva e prova della fase 11 (file tolti nella pulizia, vedi la storia di git).
- **Unione:** con il metodo «merge», poi riallineamento del branch.

## Verifica
- **Backend:** test dei lettori, del catalogo, del riepilogo del lotto, dell'ATS, del controllo del PDF,
  dell'editor e dell'arricchimento, sempre con provider finti.
- **E2E:**
  - finestra «Dati trovati» dopo il caricamento;
  - studio CV (modifica, anteprima, riordino, punteggio ATS, genera);
  - parole chiave confermate.
- **Prova a mano** (prova della fase 11, file tolto nella pulizia):
  - foto storta del telefono di un attestato, HEIC, PDF misto, ZIP con più documenti;
  - un CV generato riletto con il controllo finale e incollato in un controllo ATS online gratuito.
