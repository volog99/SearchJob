# Prova reale: provider AI liberi (P5, 05/12/2026)

Piano: [`../superpowers/plans/2026-12-04-provider-ai-liberi.md`](../superpowers/plans/2026-12-04-provider-ai-liberi.md).
Spec: [`../superpowers/specs/2026-12-04-provider-ai-liberi-design.md`](../superpowers/specs/2026-12-04-provider-ai-liberi-design.md).

## Fatta dall'agente (senza AI, 05/12/2026)
Limiti del capo: Ollama spento, nessuna chiamata a un provider cloud, nessun documento al cloud, PC leggero.

### Annunci falsi dai JSON (errore 635, J7-bis)
`render_page` + `render.jobs` sulle pagine lavoro di 4 siti della prova J7, Chromium vero, Ollama spento.

| Sito | Secondi | RAM Chromium (MB, picco) | Risposte JSON | Annunci dai dati |
|---|---|---|---|---|
| artribune.com `/category/jobs/` (3 letture) | 6,1 / 5,2 / 7,6 | 329 / 334 / 337 | 2 | **0** (in J7: 717 falsi) |
| jobintourism.it `/offerte/` | 11,1 | 391 | 1 | 0 |
| michaelpage.it `/job-search` | 6,1 | 334 | 2 | 0 |
| talentgarden.com `/en/careers` | 12,0 | 365 | 6 | 0 |

Su artribune.com le due risposte JSON sono ancora `clickiocmp.com/.../google-vendor-list.json` (68 KB, la lista dei
fornitori del banner dei cookie) e `purposes-it.json`: vengono lette ma non diventano più annunci (dominio di terzi e
nessun indizio d'annuncio). `talentgarden.org/en/careers` non si apre col browser («La pagina non si apre col
browser»): il sito vero è `talentgarden.com`. RAM misurata con `tasklist` ogni 0,5 s (somma dei processi `chrome.exe`).

### Documento d'identità senza provider e scelta iniziale
Server di prova con `SCHEDULE_SEARCH=false`, `ROUTING_ENABLED=false`, `SOURCES_ONLINE=false`, database e cartella dati
temporanei (cancellati alla fine), solo dati finti.

1. **Carta d'identità finta** (PNG generata, dati inventati, riga MRZ finta) caricata in un profilo senza nessun
   collegamento AI: stato `da_verificare`, «Testo non leggibile automaticamente: installa Tesseract o inserisci i dati
   a mano» (Tesseract non è nel `PATH` di questo PC), file solo nella cartella dati locale, nel registro del server
   «non letta dall'AI: Nessun provider AI collegato». Nessuna chiamata a un provider.
2. **`GET /ai/first-choice`** senza collegamenti: `[]` per il superuser e per l'utente normale (un ruolo senza modelli
   adatti non compare).
3. Con un collegamento Ollama aggiunto (non verificato, Ollama spento: nessuna chiamata): il superuser riceve
   `lettore_foto` (consigliato `qwen3-vl:8b`, locale) ed `estrattore` (consigliato `qwen3:14b`), entrambi
   `chosen: false`; l'utente normale riceve ancora `[]`.

## Da fare con l'utente (Ollama + una chiave cloud)
Solo documenti finti: una carta d'identità di prova (si genera con dati inventati, oppure il fac-simile pubblico del
Ministero), un attestato inventato, una locandina di un'offerta pubblica. Mai documenti veri al cloud.

### Prima
1. Ollama acceso con un modello con la visione (es. `qwen3-vl:8b`); browser di SearchJob non in uso (mai browser e
   Ollama insieme, errore 588).
2. Una chiave cloud in Impostazioni → AI (es. Anthropic o OpenAI), cassaforte aperta, «Verifica» verde.
3. Facoltativo ma utile: Tesseract con l'italiano nel `PATH` (passi in
   [`2026-12-05-j7-scansioni-locandine.md`](2026-12-05-j7-scansioni-locandine.md), «Prima»).

### Passi
1. **Scelta iniziale.** Al primo accesso dopo l'aggiornamento: una notifica (una volta sola) e la scheda «Con quale AI
   leggere foto e siti» in Impostazioni → AI.
   - Atteso: finché non si sceglie, Lettore di foto e lettura dei siti restano sul PC. Con un utente non
     amministratore la scheda non compare.
   - Scegli il modello cloud per il Lettore di foto → «Salva la scelta».
2. **Locandina (dato pubblico).** Carica la locandina o aggiungi l'annuncio col link dell'immagine.
   - Atteso: se l'OCR è incerto, la legge il modello cloud scelto, immagine compresa, senza domande.
3. **Attestato (documento personale).** Carica l'attestato finto come foto.
   - Atteso: al cloud parte solo il testo dell'OCR pseudonimizzato; l'etichetta dice «Letto con l'AI in cloud (solo il
     testo)». Con «Leggi con l'AI» la finestra propone «Solo il testo (consigliato)», «Immagine, solo questa volta»,
     «Immagine, sempre per questo documento»; con l'immagine l'etichetta diventa «in cloud (anche l'immagine)», e
     «Non mandare più l'immagine» toglie il ricordo.
4. **Carta d'identità finta.** Caricala come foto.
   - Atteso: nessun invio automatico; stato «Da confermare: può essere un documento d'identità». La finestra dice a
     quale provider andrà il testo «senza nome, codici e righe MRZ».
   - «Invia solo il testo, questa volta»: il documento si legge una volta, poi si archivia come identità.
   - Ricarica la stessa carta e scegli «Invia anche l'immagine, questa volta»: parte anche l'immagine, solo per quel
     clic; un secondo «Leggi con l'AI» richiede di nuovo la conferma (niente «ricorda» per l'identità).
5. **Con il modello sul PC.** Rimetti il Lettore di foto su Ollama e ricarica la carta finta.
   - Atteso: si legge sul PC senza domande (il PC può ricevere l'identità); l'etichetta dice «sul PC».
6. **Siti.** Su una fonte con «Leggi con l'AI invece della ricetta» acceso, l'interruttore mostra il provider accanto;
   con l'Estrattore sul cloud la pagina va al cloud solo dopo la scelta iniziale.

### Esito (prova reale del 05/12/2026, agente, Claude abbonamento + Ollama `qwen3-vl:8b`)
Server di prova con dati e database temporanei, cassaforte di prova, solo documenti finti (carta con MRZ finta,
attestati e locandine inventati, generati e cancellati). Ciò che è partito verso il cloud si è letto da un
programma `claude` di passaggio che registrava lo standard input (cancellato alla fine). Chiamata minima di verifica
prima di cominciare: `haiku`, risposta «OK».

| Passo | Atteso visto? | Note |
|---|---|---|
| 1 | Sì | Notifica «Scegli con quale AI leggere foto e siti» una volta; scheda nel giro iniziale (passo 2 di 5), predefinito sul PC. «Salva la scelta» su `sonnet`: il Lettore di foto passa al cloud; nello stesso salvataggio resta sul PC (consigliato) anche l'Estrattore, che risulta scelto. Con `SCHEDULE_SEARCH=false` la notifica non parte da sola (la manda il worker): chiamata a mano. Utente non amministratore: non riprovato qui (già coperto nella parte senza AI). |
| 2 | Sì | Locandina nitida: l'OCR (95%) basta, nessuna immagine al cloud. Locandina storta e sfocata: OCR vuoto, il Lettore di foto (`sonnet`) l'ha letta con l'immagine, senza domande; l'annuncio è nato con ruolo, locale e scadenza giusti. |
| 3 | In parte | Attestato nitido (OCR 95%): al cloud solo il testo pseudonimizzato, ma l'etichetta resta «Lettura buona» (errore 5). «Letto con l'AI in cloud (solo il testo)» compare quando la rilettura passa dal Lettore di foto (OCR sotto il 60%). «Leggi con l'AI», «Solo il testo (consigliato)»: metodo `ai_testo`, nessuna immagine. «Immagine, solo questa volta»: parte l'immagine (blocco `image` nell'invio), metodo `ai_immagine`. «Immagine, sempre»: la lettura seguente manda l'immagine senza chiedere; dopo «Non mandare più l'immagine» torna solo il testo. Le etichette «in cloud (...)» si sono viste solo nei dati, non sullo schermo. Su un'immagine senza testo OCR «solo il testo» manda un testo vuoto (errore 3). |
| 4 | Sì, con difetti | Carta finta: nessun invio automatico, stato «Da confermare», la finestra dice a quale provider va il testo «senza nome, codici e righe MRZ». «Invia solo il testo, questa volta»: letta, archiviata come identità, MRZ e numero tolti. Ricaricata: «Invia anche l'immagine, questa volta» manda l'immagine una volta; la lettura successiva richiede di nuovo la conferma e non invia nulla; nessun «ricorda» per l'identità. Difetti: il cognome dopo «Cognome:» parte in chiaro (errore 1); prima del cloud si aspettano 5 minuti il modello sul PC (errore 2); toast rosso per un documento da confermare (errore 4). |
| 5 | No (parziale) | Lettore di foto rimesso su Ollama: nessuna domanda e nessun invio al cloud (0 invii registrati), ma `qwen3-vl:8b` su questa scheda da 8 GB non risponde entro i 300 s dell'app (6 timeout su 6; a mano senza «thinking» 148 s). Il documento resta all'OCR, l'etichetta «sul PC» non si è vista (errore 2). |
| 6 | Sì | Con l'Estrattore su Claude abbonamento (`sonnet`) l'interruttore dice «Con Claude abbonamento (sonnet), cloud, pseudonimizzato»; dopo «Tutti al consigliato» (scelta da rifare) dice «Solo con un modello sul PC finché non si sceglie con quale AI leggere i siti». Una pagina vera al cloud non è stata letta (fonti spente, `SOURCES_ONLINE=false`). |

Consumo cloud della prova: 32 chiamate all'abbonamento (74,5 mila token in, 23,9 mila out), di cui 9 del Lettore di
foto e 12 dell'Analista; le altre (Valutatore, Copywriter, Revisore su `opus`) non erano richieste dalla prova:
Copywriter e Revisore sono lavori automatici dopo i dati nuovi del profilo, il Valutatore parte solo da annunci
importati o dalla ricerca (non dal caricamento di documenti).

Ogni difetto è in `docs/ottimizzazione/errori-prova-p5.md`, con la regola.
