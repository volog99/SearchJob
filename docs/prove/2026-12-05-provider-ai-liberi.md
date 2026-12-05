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

### Esito (da compilare)
| Passo | Atteso visto? | Note |
|---|---|---|
| 1 | | |
| 2 | | |
| 3 | | |
| 4 | | |
| 5 | | |
| 6 | | |

Ogni difetto diventa una voce di `docs/ottimizzazione/errori.md` (con la regola) e una PR.
