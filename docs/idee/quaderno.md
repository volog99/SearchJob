# Quaderno delle idee

Memoria delle conversazioni di progettazione tra l'utente e il compagno di progettazione (Carlo, dal 04/12/2026).
Chi riprende, persona o AI con qualunque provider, legge questo file prima di proporre qualcosa. Si aggiorna a fine
di ogni conversazione di progettazione e a ogni decisione importante, con una PR piccola. Il dettaglio tecnico sta
negli spec e nei piani linkati; qui solo il perché e ciò che resta aperto.

## Come lavoriamo (decisione dell'utente, 04/12/2026)
- **Compagno di progettazione:** una conversazione con Carlo (skill personale `carlo`, sezione «In SearchJob») per
  idee, scelte, critiche. Carlo non fa la regia delle tappe: niente diff, log o CI nella sua conversazione.
- **Esecuzione:** approvato un piano, Carlo avvia una sessione separata che fa la regia (subagent per tappa in
  worktree, revisione indipendente, 8 controlli verdi, unione, pulizia) e manda solo note brevi.
- **Perché:** nei blocchi del 03–04/12 la regia nella stessa conversazione ha portato il contesto oltre 330k token
  a chiamata ed esaurito il credito settimanale.

## Regole chieste dall'utente in queste conversazioni
| Data | Regola |
|---|---|
| 02/12/2026 | Prima la stabilità; nessuna funzione nuova senza richiesta. |
| 03/12/2026 | Flusso in 6 fasi (AGENTS.md): idea con domande e opzioni con una consigliata, riuso, spec, piano, ognuna con ok esplicito. |
| 03/12/2026 | «Vedi se ci sono migliorie e aggiustamenti»: prima di approvare uno spec o un piano, confrontarlo con il codice vero (le ipotesi non verificate erano sbagliate in 5 punti su 9). |
| 04/12/2026 | Licenze GPL/AGPL e simili ammesse se ne vale la pena: (a) programma esterno, (b) idea o dati riscritti, (c) copia del codice solo con ok per pezzo (renderebbe SearchJob GPL/AGPL; il repo oggi non ha un file di licenza). Scritto in AGENTS.md. |
| 04/12/2026 | Credito quasi finito: una tappa alla volta; con il rinnovo vicino (un'ora) si usa il credito rimasto anche in parallelo. |
| 04/12/2026 | Migliorare a ogni occasione velocità e consumo di token, scrivendo il rimedio nel repo (agenti standard, script, regole). |
| 04/12/2026 | Ricerche di riuso online anche ampie («progetti, software, idee»), per tutto il progetto. |
| 04/12/2026 | L'onestà vale anche contro le scelte dell'utente: si dice il costo, poi si applica la sua scelta (es. «sempre il browser»). |
| 04/12/2026 | Carlo il più umano possibile e intraprendente: propone da sé; giudica ogni idea dell'utente in modo onesto (valida / da migliorare / da scartare, con il perché), senza assecondarlo; è un ottimo ricercatore di materiale da riusare o da cui prendere spunto (fonti verificate, licenza, cosa prendere). |

| 04/12/2026 | Provider AI liberi: ogni funzione oggi «solo locale» può usare qualunque provider; la pseudonimizzazione verso il cloud resta. |
| 04/12/2026 | Documenti d'identità al cloud solo con conferma esplicita, ogni volta (mai «ricorda»). Documenti sanitari liberi come il resto, senza conferma (contro il consiglio: la diagnosi arriva al provider). |
| 04/12/2026 | Immagini dei documenti dell'utente al cloud: prima OCR sul PC e pseudonimizzazione, va solo il testo; l'immagine intera solo con conferma. Locandine degli annunci al cloud come immagine, senza conferma. |
| 04/12/2026 | Alla prima volta l'app chiede il provider per ogni funzione oggi solo locale, lo ricorda, si cambia nelle impostazioni. |
| 05/12/2026 | Licenza AGPL-3.0 (ok del capo a Carlo, conferma diretta): SearchJob è AGPL-3.0; il codice GPL/AGPL si può copiare senza cambiare licenza, ma con l'ok del capo per ogni pezzo; MIT, BSD e Apache-2.0 sono compatibili. |
| 05/12/2026 | Codice con licenza incompatibile o senza licenza (job-ops, autoply, JobRadar, job-radar-agent; ok del capo a Carlo; vale per `third_party/` e i file adattati): resta com'è, niente riscritture né rimozioni; il README lo esclude dall'AGPL. Costo accettato: rischio legale (l'esclusione nel README non dà il permesso di ridistribuirlo) e l'autore può chiederne la rimozione. |

## Decisioni prese (e perché)
- **Estrazione locale con NuExtract** (piano `superpowers/plans/2026-12-03-estrazione-locale.md`, chiuso, PR #40–#45):
  elenco di 114 siti dell'utente classificati; NuExtract3 su Ollama al posto dell'Estrattore nel cloud; siti non
  leggibili tolti dall'elenco. NuExtract non è predefinito finché l'utente non fa il confronto con il cloud dall'app
  (le chiavi sono nella cassaforte; costo stimato ~0,02 €).
- **Siti JavaScript e formati** (piano `superpowers/plans/2026-12-04-js-formati.md`, J0–J7): «download dei dati» =
  allegati nei Documenti + dati grezzi per diagnosi + esportazione arricchita; per i siti JS **sempre il browser**
  (scelta dell'utente; il consiglio era «dal più leggero»: costo in RAM e tempo, un solo Chromium alla volta, tetto
  per giro); tutti i formati (PDF anche scansionati, Word, Excel/ODS, locandine, widget ATS, feed, sitemap,
  «carica altri»); prima tappa la correzione della classificazione.
- **Provider AI liberi** (spec `superpowers/specs/2026-12-04-provider-ai-liberi-design.md`, piano P1–P5, completato
  con le PR #63–#77): decisioni 1–6 del 04/12/2026 (tabella sopra). La privacy si decide in un punto solo
  (`privacy/destination.py`) invece di `local_only` sparsi; restano model2vec, Tesseract, obblighi mai all'AI, riserva
  `solo_locali` facoltativa. Perché: l'utente vuole usare qualunque provider; il costo della Salute al cloud è scritto.
- **05/12/2026:** provider AI non locali ammessi; i documenti d'identità vanno al cloud solo con conferma ogni
  volta (monouso). Documenti nel dubbio: si chiede all'utente «È un documento d'identità?» (mini-tappa P4-bis in
  corso). Registro errori unico `ottimizzazione/errori.md`, anche per la progettazione; le bozze
  `errori-<tappa>.md` si riuniscono con `scripts/riunisci_errori.py`. Compattazione automatica a 100k nelle
  impostazioni dell'utente, con le istruzioni di compattazione in `CLAUDE.md`. Mini-tappa «Regole degli errori»
  (#66, #70): 78 regole su 80 Grave/Critico ora citano un controllo.
- **05/12/2026, Carlo dirige i lavori (decisione del capo):** Carlo, la sessione di progettazione, dirige
  l'esecuzione con costi bassi e approva da solo i piani; al capo restano l'ok su idea e spec e le scelte di
  prodotto. Le sessioni di regia si avviano con `scripts/avvia-regia.sh` (brief + `ottimizzazione/regia.md`, Sonnet di default),
  rispondono a Carlo e non al capo (domande di prodotto comprese), con una sola nota a fine blocco o prima solo per
  una decisione bloccante. Quadro rapido dei lavori: `scripts/stato-lavori.sh`.
- **05/12/2026, sì a Transitous, stapply e markercluster (decisione del capo):** entrano nel prossimo piano, dopo
  Stabilità 2, in quest'ordine. Transitous per il modo «mezzi» di `commute/routing.py`: solo coordinate arrotondate
  (centroide del comune), cache per coppia, attribuzione richiesta; nel `User-Agent` il link al repo, nessuna email.
  Se un giorno SearchJob diventa commerciale si passa a MOTIS in locale. stapply (CC0): script una tantum in
  `scripts/` lanciato dal capo quando vuole aggiornare il catalogo «aziende italiane per ATS», niente download
  automatico mensile. Leaflet.markercluster 2.0 (MIT): copiato in `frontend/src/vendor/` come Leaflet, eccezione
  approvata, priorità bassa. Ricerche in `riuso/2026-12-04-riuso-area-fonti.md` e `riuso/2026-12-04-riuso-area-app.md`.
- **05/12/2026, NuExtract Estrattore predefinito (decisione del capo):** sulle 20 pagine di E4 NuExtract 94 annunci,
  Haiku 103, Sonnet 67; tolte 3 pagine non di offerte 72/71/67. 0 €, testo sul PC; sbaglia job_in_tourism e
  scambieuropei (per quei siti si sceglie il cloud). Dettagli: `prove/2026-12-04-estrazione-locale.md`. Il provider
  `claude_abbonamento` deve accettare anche le immagini (oggi manda solo testo): tappa nel blocco «nuextract-immagini».
- **05/12/2026, SearchJob portabile su chiavetta (decisione del capo):** a fine progetto un pacchetto installabile
  con tutto il necessario. Nella cartella di SearchJob solo i modelli che servono a SearchJob (NuExtract, `qwen3-vl`
  per le immagini, model2vec già in `data/models/`), niente di Ryzhuk o altro. SearchJob avvia un **suo** Ollama con
  quei modelli; se trova un Ollama già acceso chiede all'utente di chiuderlo, senza conflitti. Sostituisce il «niente
  installer». Costi detti: NuExtract occupa 3,2 GB anche nell'Ollama comune finché non lo si toglie da lì; su un PC
  senza scheda grafica i modelli vanno sulla CPU, lenti. Solo a progetto concluso (dopo Stabilità e T6–T17), Ollama di SearchJob compreso: idea → riuso (Ollama portabile,
  Tesseract, Python) → spec con ok del capo → piano. Mai i dati personali di `data/` in chiaro sulla chiavetta.

- **05/12/2026, modello degli automatismi con l'abbonamento (decisione di Carlo, D6, PR #108):** opus, sonnet e haiku
  costano 0 e vinceva sempre opus. Ora il peso «consumo» di `catalog/models.yaml` fa scegliere per livello (economico
  haiku, bilanciato sonnet, qualità opus); controlli del profilo su haiku e contati come automatici, lettera
  automatica su sonnet (opus con livello «qualita»); la scelta fissa dell'utente per un ruolo vince sempre.
- **05/12/2026, D8 (decisione di Carlo, sostituisce la parte «qualita» di D6):** con livello «qualita» anche i controlli
  automatici seguono il livello (sonnet); nessun lavoro automatico, lettera compresa, usa Opus senza scelta fissa, né
  di riserva; con chiave API vale lo stesso.

## Collaudo di Carlo: decisioni del capo (05/12/2026)
- Copia separata: cartella dati nuova solo per il collaudo, l'installazione del capo resta intatta.
- Candidatura vera a una sola offerta, scelta da SearchJob (niente link dati a mano).
- «Candidatura veloce»: anteprima completa, «Confermi l'invio?» e «Conferma» come unico passo che invia.
- «Approvazione» resta invariata.
- Candidature spontanee in modalità C: automatiche.
- Altri invii solo alla casella del capo.
- Fase B solo con il via esplicito del capo.

## Stato al 04/12/2026 (aggiornare)
- J0 unita (#47): pagine del browser con Service Worker bloccati e download spenti (falla di sicurezza già presente).
- J1 unita (#48): classificazione con adattatori, `serve_js`, anti-bot. Misura: Adecco/Manpower/Synergie 33 annunci
  senza AI (prima 0); siti protetti 7, `serve_js` 1.
- J3 unita (#51): annunci in PDF, Word, Excel/ODS, immagini (locandine lette solo sul PC).
- Processo unito (#49, #52): agenti standard (`esecutore-tappa`, `revisore-pr`, `ricercatore-riuso`) e script
  `pr-stato.sh`, `unisci-tappa.sh` (provato su #51 e #52: merge squash, pulizia di worktree e branch).
- Poi: J2 (browser e dati JS), J4+J5 in parallelo, J6, J7.

## Idee aperte (da proporre all'utente, con le ricerche in `riuso/2026-12-04-riuso-area-*.md`)
- **Fonti:** SuccessFactors `/sitemal.xml` e Oracle Recruiting come adattatori; VIES per la partita IVA contro le truffe; Common Crawl per trovare
  aziende su InRecruiting.
- **AI:** controllo «annuncio ancora aperto» da AIHawk `liveness.py` (MIT); modi nuovi di career-ops (calibrazione del
  punteggio, lettura dell'offerta, campanelli d'allarme nei colloqui); JobResQA (CV e annunci finti in italiano) per
  test ed eval; controlli temporali e di settore nella fedeltà del CV; checklist del profilo LinkedIn e frasi «da AI».
- **App:** bozze di solleciti nella cartella Bozze della posta (l'invio resta dell'utente); cache delle risposte AI
  per i ruoli che classificano; notifiche di Windows; errori dell'interfaccia nel log locale; banco di prova della pseudonimizzazione. SearchJob come server MCP solo locale
  (05/12/2026, ok del capo a metterla in coda dopo T6–T17): da Claude Desktop o Claude in Chrome «salva questo
  annuncio», «annunci nuovi sopra 80», «stato della candidatura», «lettera per questo annuncio», stesse regole di
  privacy; scartata la variante «server MCP che scansiona i siti» (doppione della pipeline delle fonti, gira solo quando
  un client AI lo chiama). Prima della spec: ricerca di riuso (SDK MCP ufficiale per Python, server MCP per la ricerca
  di lavoro esistenti, licenze).
- **SPID, «scarica e importa» (05/12/2026):** scartato il collegamento automatico (serve convenzione AgID da
  fornitore di servizi; SearchJob non tocca credenziali SPID; nessuna API INPS/SIISL per cittadini). Valida la
  variante: guida con link ai portali (INPS fascicolo previdenziale/estratto conto, CU, SIISL) e import nei
  documenti esistenti; export GDPR LinkedIn da verificare. Prima della spec: ricerca di riuso.
- **Non si fanno:** invio automatico su LinkedIn (vietato dal contratto d'uso); stealth o captcha.

- **05/12/2026, «Errori mai più»:** ogni voce nuova del registro cita un controllo esistente o «[scritta: motivo]»
  (Grave e Critico solo con controllo); gli errori ripetuti si contano a fine blocco, obiettivo 0
  (`ottimizzazione/errori-mai-piu.md`).

- **05/12/2026, monitor in tempo reale** (codice fatto, spec `superpowers/specs/2026-12-05-monitor-design.md`; prova
  reale con riserve, `prove/monitor/2026-12-05-prova-reale.md`: non visti dal vivo una riga AI nella finestra,
  scoperta, aziende, link, import, ripiego e affinità; 3 difetti aperti, il primo è la valutazione fallita che la
  finestra dà «fatto»; errori del monitor ancora da riunire): finestra solo
  per l'amministratore su ciò che SearchJob sta facendo. Limiti scelti: il server MCP resta fuori (processo separato,
  decisione del capo), come gli script a mano e la modalità sviluppo; niente storico (500 voci, si azzera al riavvio);
  non ferma né rilancia lavori.
- **Confronto visivo automatico (06/12/2026, ricerca notturna di Carlo, da confermare):** `toHaveScreenshot` di Playwright per PR contro main, solo su Linux, con baseline dalla build di main; pixelmatch (ISC, copiato) per app contro prototipo, con % di differenza per pagina. Prima una prova su una pagina per misurare rumore e minuti di CI. Dettagli: `docs/riuso/2026-12-06-confronto-visivo.md`.

## Domande in sospeso per l'utente
1. ~~Confronto NuExtract contro il cloud~~ chiusa 05/12/2026: NuExtract predefinito (prova in PR #89).
2. ~~Transitous e stapply~~ e 3. ~~markercluster~~: sì a tutti (05/12/2026), vedi «Decisioni prese»; fatti il
   05/12/2026 (#106, #113, #124).
4. Quali idee aperte entrano nel prossimo piano, in che ordine.
5. ~~PDF con `/OpenAction`: oggi J5 li rifiuta tutti~~: chiusa il 05/12/2026, decisione dell'utente. `/OpenAction` e
   `/AA` passano solo se l'azione cambia pagina o vista (`/GoTo`, destinazione); si rifiutano le altre (URI, Launch,
   JavaScript, invio di moduli…) e nel dubbio (spec JS e formati §6, `documents/pdfcheck.py`).
6. Prova reale con Ollama e un provider cloud, da fare dall'utente: `prove/2026-12-05-provider-ai-liberi.md`.

Aperte dai difetti della prova P5, tutte chiuse il 05/12/2026:
- ~~Controlli automatici con livello «qualita»~~: decisione di Carlo, seguono il livello (sonnet); nessun lavoro
  automatico usa Opus senza scelta fissa (D8, PR #121).
- ~~Date affiancate di una carta lette come telefono~~: corretto (D9, PR #122; errore 714).
- ~~«Indaga» non riceve la riga tecnica del traceback~~: corretto (D10, PR #123; errore 718).

## Lavori aperti per la stabilità (05/12/2026)
- ~~`get_settings` scrive alla prima lettura, chiamata da 3 GET~~: chiusa (S3-1, PR #105), nessuna GET scrive nel
  database, controllo dinamico su tutte le GET.
- ~~`test_periodic_error_is_logged` instabile su Windows~~: chiusa (S3-2, PR #103), `tasks._PERIODIC` isolato.
- Controllo AST: alias per assegnazione e `timeout` in posizione coperti (S3-3, PR #111); restano ambiti e forme
  rare (limite accettato, voce S3-3 del registro errori).
- Corsa tra thread nella cache del catalogo con stesso `mtime_ns` e stessa dimensione (accettata).

## Riordino grafico: cose aperte (05/12/2026, dopo la PR 96)
- Voto da 1 a 10 con icone «meteo» (fulmine → sole con stella; soglia 65 = 7): proposta, in attesa dell'ok dell'utente.
- Togliere InfoJobs (chiuso a fine 2025) da spec, `docs/fonti`, `docs/riuso` e backend: PR a parte.
- ~~Spec del layout e piano per portare la variante F nell'app vera~~: fatti il 06/12/2026 (spec R0, PR #141;
  piano `superpowers/plans/2026-12-06-ridisegno-variante-f.md`).
- Nel registro di Generale del prototipo resta il riferimento a «Profilo dai documenti» (riquadro tolto dall'utente).

## Finestra del collaudo: decisioni e idee rimaste (06/12/2026)
- Decisioni del 05-06/12: grafica dal Prototipo del capo; registro condiviso e una colonna per server; `.env` mai
  toccato dagli agenti; critico indipendente della UI prima di unire F3 e F4.
- Idee non applicate dal critico di F3 (da riprendere se la fase B le chiede, dettagli in `design/migliorie/collaudo.md`):
  tasti 1-5 e Ctrl+Invio per l'esito; Monitor con limite «Mostra tutte»; celle cliccabili fuori dall'ordine del Tab
  (con test di tastiera); `aria-label` della riga senza gli esiti e clic sul gruppo con filtro attivo (da provare con un
  lettore di schermo vero).
- Dalla prova reale: Ctrl+V e Win+Maiusc+S non provati con gli appunti veri di Windows; lo zip di `copia` contiene
  `esiti.jsonl` con note e titoli (resta in locale): decidere se va bene; Esc con il modulo aperto non torna all'elenco
  (assunto voluto).

## Modo di lavorare di Carlo: decisioni del capo (06/12/2026)
- «Buonanotte Carlo» avvia la modalità notte; «Buongiorno Carlo» la chiude con un artefatto di riepilogo.
- Ordine di notte: lavoro pianificato, poi lavori necessari, poi ricerche online mirate (risultati in `riuso/` con
  verdetto «vale la pena?»).
- Funzioni nuove ammesse, con le 6 fasi. Di notte l'ok su idea e spec lo dà Carlo, segnato «ok di Carlo in modalità
  notte, da confermare»; il capo lo rivede al mattino.
- A ogni tappa un critico indipendente verifica che sia «il meglio ottenibile». Le migliorie sul prototipo vanno in
  `design/migliorie/<tappa>.md` (anche i suggerimenti scartati, con il motivo), poi riunite in `design/migliorie.md`.
- Consumi di token e soglie sotto controllo, con rimedio immediato.

## Indeed e blocchi dei siti: decisione del capo (06/12/2026, tramite Carlo)
- SearchJob deve poter leggere qualsiasi sito senza blocchi automatici; gli accordi con i siti li prende il capo.
- Indeed: avvisi email (A), incolla a mano (B) e JobSpy (D) restano tutti disponibili. JobSpy si accende con un
  interruttore solo e porta l'etichetta informativa «contro i termini di Indeed, rischio di blocco», senza conferma a
  ogni uso (la prima accensione registra la data dell'eccezione).
- robots.txt e termini del sito sono un'informazione nella scheda della fonte, mai un blocco. La lista dei portali
  parte spenta ed è modificabile; spenta sblocca tutto (un test lo documenta). Resta vietata sempre solo la rete di
  casa.
- Portali delicati (LinkedIn e simili), decisione di Carlo in modalità notte, **da confermare dal capo**: nel codice
  nessun portale è «sempre vietato». Partono SPENTI e ognuno ha il suo interruttore in Limiti (`open_portals`). Per
  LinkedIn l'etichetta dice: «I termini vietano la raccolta automatica; LinkedIn può limitare o chiudere l'account
  usato e ha fatto causa a chi raccoglieva dati», e consiglia di non usare l'account personale principale se la
  raccolta usa una sessione con accesso. Un test (`test_code_blocks_no_site_when_the_user_opens_them`) documenta che
  il codice non blocca nessun sito.
- JobSpy (confermato): nessuna finestra di conferma; l'interruttore è la scelta e il rischio resta scritto accanto,
  sempre visibile. La revoca resta.
- Come è fatto (R9d PR1): nessun percorso blocca per robots.txt (lettura a mano, agenzie, sopralluogo, fonti).
  robots.txt si legge comunque: il permesso o divieto e il Crawl-delay vanno nella scheda della fonte, e il
  Crawl-delay (al massimo 60 s) allunga il ritmo di quel sito. «Rispetto di robots.txt» in Limiti resta come scelta
  dell'utente: parte spento, si accende e si spegne senza conferma né audit. La migrazione 0111 lo ha spento in tutti i
  dati esistenti (con la lista dei portali); il downgrade non ripristina le scelte di prima.
- Ritmo delle richieste per sito, regolabile (pausa comune e pause per singoli siti, di serie 2 secondi). Il CAPTCHA lo
  risolve il capo nella finestra visibile; nessuno strumento per aggirare i sistemi anti-bot.
- Restano come prima: `privacy.pseudonymize()` verso il cloud, documenti d'identità con conferma, invii veri solo
  con conferma.

## Firma dell'autore: piano in attesa (06/12/2026)
Richiesta del capo: il suo nome, in chiaro e nascosto, in ogni file, perché nessuno possa copiare SearchJob e
sostituire il nome del creatore. Il capo ha detto: «salvalo, lo riprendiamo in futuro perfezionandolo prima di
eseguirlo». Per ora è solo un'idea: niente spec né esecuzione. Il nome completo non si scrive nel repo finché il
capo non lo decide, perché diventerebbe pubblico per sempre.
- **Limite onesto:** in un repo pubblico ogni segno si può togliere; la protezione vera è legale e di prova, non
  tecnica.
- **Strati proposti da Carlo:**
  1. intestazione REUSE/SPDX (`SPDX-FileCopyrightText`, `SPDX-License-Identifier: AGPL-3.0-or-later`) in ogni file,
     più `AUTHORS`, README e campo autore dei file di configurazione;
  2. «Ideato e creato da …» nella pagina Informazioni dell'app;
  3. clausola AGPL-3.0 §7(b), che obbliga a conservare l'attribuzione all'autore;
  4. prova con data certa: commit firmati, Software Heritage, OpenTimestamps sui rilasci;
  5. impronte nascoste (nome nell'app costruita, filigrana invisibile in icone e logo, poche stringhe-spia); scartati
     i caratteri invisibili nel codice, che rompono lint e test e si trovano subito;
  6. controllo in CI che fa fallire la PR se un file nuovo è senza firma.
- **Quando:** dopo R10 del ridisegno e prima del collaudo, con una PR fatta da uno script (tocca tutti i file).
- **Prima di eseguire:** ricerca di riuso con fonti (§7(b), REUSE, Software Heritage, OpenTimestamps), poi spec da
  far approvare al capo.

## Pulizia finale e versione personale: idea in attesa di spec (06/12/2026)
Richiesta del capo, 06/12/2026: dopo la fine dei lavori (dopo R10) e prima del collaudo, una pulizia e riorganizzazione che ottimizza e alleggerisce tutto: meno righe, più velocità, «perfetto». Spec da scrivere e da far approvare al capo.
- **Due cartelle.** `Desktop\SearchJob` deve contenere solo i file necessari al funzionamento. Il repo git di sviluppo (test, docs, script, CI, `third_party/`, piani) si sposta in `Desktop\SearchJob-sviluppo`. Lo spostamento si fa a sessioni ferme, migrando anche la memoria di Claude, che dipende dal percorso.
- **La cartella `SearchJob`** è una copia generata da `scripts/versione-personale.sh` a partire da `main`:
  - nel codice nessun commento, docstring o descrizione;
  - nessuna citazione di fonti, adattamenti, altri autori o altri progetti;
  - come autore solo Volodymyr Ryzhuk, volog99 e SearchJob;
  - **restano** i nomi delle librerie e delle dipendenze, perché servono per aggiornarle o toglierle (capo, 06/12);
  - **mai toccati** `data/` e `.env`.
  - Lo script fa girare i test sulla copia e cerca nomi estranei: deve trovarne zero.
- **Uso solo locale, senza distribuzione** (capo, 06/12). Il repo pubblico su GitHub tiene le note di licenza; nella versione personale si tolgono.
- **File nella cartella principale.** `MAPPA.md` descrive ogni file: cos'è, com'è fatto, come lavora e cosa serve per la manutenzione. Lo genera in parte uno script, assorbe `docs/architettura.md`, e un controllo in CI fallisce se un file nuovo non è descritto.
- **Ottimizzazione.**
  - Codice morto: vulture, knip e radon, lanciati da fuori senza aggiungerli come dipendenze.
  - Velocità misurata prima e dopo (avvio, pagine, ricerca, valutazione, API), con obiettivi solo dove i numeri lo chiedono.
  - Comportamento invariato e test verdi, una PR per modulo con revisore.
- **Nel repo di sviluppo** si eliminano i file che non servono più (piani chiusi, ricerche superate, pezzi di `third_party/` non usati) dopo un elenco controllato.
- **Collaudo** sulla versione personale. Stima: 6–8 h; il collaudo slitta di circa mezza giornata.

## Licenze e invio automatico: decisioni del capo (07/12/2026)
- Il codice di qualunque licenza (GPL e AGPL comprese) si copia senza un ok per ogni pezzo; restano «Adattato da»,
  `SOURCE.md` e `docs/riuso/`. Primo uso: Skyvern e ApplyPilot (AGPL) in `third_party/`, mappa per tappa nello spec
  `docs/superpowers/specs/2026-12-07-invio-automatico-avanzato.md` §10.
- Spec dell'invio automatico avanzato: le 4 scelte approvate come consigliate (1C, 2A, 3A, 4A).

## Decisioni del capo (07/12/2026, sera)
- **Spec unite:** #214 (invio automatico avanzato, scelte 1C, 2A, 3A, 4A) e #216 (8 funzioni utili prima del
  collaudo, scelte 1b, 2b, 3b, 4a) approvate e unite. La «Banca delle domande di colloquio» è tolta definitivamente.
- **Funzione nuova:** corsi gratuiti e a pagamento, e concorsi pubblici (tappe T8 e T9).
- **Velocità al massimo:**
  - E2E a 1 giro dopo un aggiornamento pulito;
  - bozze solo su Linux;
  - critico in parallelo;
  - sviluppo anticipato;
  - contratti per primi (C0).
- **GitHub Pro:** «per ora no».
- **Aziende preferite:** funzione approvata. L'invio aspetta sempre la conferma del capo.
- **Misure del valore (idea approvata, in attesa della spec):** candidature autonome a settimana, tasso di risposta,
  minuti del capo per candidatura; confronto ogni due settimane con un avviso.
- **Potatura delle regole (approvata, dopo il collaudo):** escono dal testo le regole già fatte rispettare da un controllo.
- **Carlo** dà consigli sul progetto mentre i lavori girano.
- **File per il capo:** `docs/capo/errori-e-soluzioni.md`, generato da `scripts/errori_capo.py` a ogni chiusura di
  blocco (`riunisci_errori.py`); gli agenti non lo leggono.

## CI più leggera: decisioni del capo (07/12/2026)
- **Push su main:** solo Linux, E2E a 1 giro.
- **PR pronte:** E2E a 3 giri su Linux, 1 su Windows. Come sostituto, un workflow notturno (verso le 03:17) fa girare
  su main tutta la matrice Windows con E2E a 3 giri.
- **Mutazioni:** solo su Linux.
- **PR in bozza:** niente mutazioni.
- **Forfettario (§6.1 annunci affidabili):** si collega alla scheda annuncio dopo il collaudo (capo, 07/12/2026).

## Decisioni del 07/12/2026 (pomeriggio)

### Decisioni del capo
- 07/12/2026, capo: indagine online, le recensioni di Google Places si salvano 30 giorni, come da spec (scelta B), con un'etichetta di rischio visibile nelle impostazioni.
- 07/12/2026, capo: concorsi (T9) con scadenza evidente (gialla da 7 giorni, rossa da 2), «Aggiungi al calendario» tramite T6, etichette «Serve il PDF» e «Da leggere con l'AI».
- 07/12/2026, capo: dopo il collaudo, una tappa nuova che estrae dal bando posti, tassa, prove con le date e modo di candidatura.
- 07/12/2026, capo: forfettario (§6.1 di «annunci affidabili») collegato alla scheda dell'annuncio dopo il collaudo.
- 07/12/2026, capo: lo spazio liberato stasera va prima all'invio; RyzhukOSv parte dopo la fine dell'invio.
- 07/12/2026, capo: Sonnet dove conviene per risparmiare; opus solo per privacy, sicurezza e contratti.
- 07/12/2026, capo: Carlo punta sempre alla lode; ogni rimprovero diventa un controllo automatico.

### Decisioni di Carlo
- 07/12/2026, Carlo: unioni a gruppi per invio e indagine, con tappe rivedute una per una e un solo giro completo sul gruppo.
- 07/12/2026, Carlo: invio I2, la lettera ha un riferimento alla voce del profilo per ogni frase e la verifica locale.
- 07/12/2026, Carlo: invio I5b «prima ricetta», la ricetta non salva mai i valori del profilo.
- 07/12/2026, Carlo: le aziende preferite restano in «anteprima» fino alla conferma del capo.
- 07/12/2026, Carlo: pulizia, la tappa 7 (spostamento in SearchJob-sviluppo) e la tappa 8 sono rinviate a sessioni ferme dopo il collaudo.
- 07/12/2026, Carlo: una tappa dopo il collaudo per i 3 errori ripetuti senza controllo nel codice (795, 917, 935).
- 07/12/2026, Carlo: regola sulla CI, `gh pr ready` prima dell'ultimo push.

### Idee aperte
- Un «treno» di unioni in `unisci-tappa.sh`, cioè più PR pronte provate insieme, da progettare dopo il collaudo (idea di Carlo, 07/12/2026).

### Indagine online: unita, cosa resta (07/12/2026, sera)
- N0–N4 su `main` con #250 (22:04). Non ancora provata dal vivo: serve il capo al PC per 3 datori e per la finestra
  con Chromium vero.
- Cose da fare: elenco in `../superpowers/plans/2026-12-07-indagine-online.md` («Da fare»).

### Invio automatico: decisione e domanda aperta (08/12/2026)
- Carlo: «Da solo» vale solo per i profili dell'amministratore; l'interruttore per utente (~2 h) dopo il collaudo.
- Aperta: le caselle di consenso obbligatorie si spuntano tutte, anche cessione a terzi o dichiarazioni sostanziali.
  Quali lasciare al capo, e in quale tappa? Dettagli in `../roadmap.md`. Risolta con la tappa «Consensi» (#293).

### Decisioni dell'08/12/2026
- 08/12/2026: SearchJob vivo, spec approvata; fase 1 (~59 h) e fase 2 (~74 h) dopo il collaudo.
- 08/12/2026: eccezione al controllo delle unioni per la #284, che correggeva il controllo stesso dopo la #282.
- 08/12/2026: esportazione automatica in chiaro nella cartella dei dati (decisione del capo del 07/12), con la rilevazione vera delle cartelle sincronizzate, non dal solo nome.
- 08/12/2026: regola P-4, una tappa con codice dell'app va a una regia oppure al `revisore-pr`.
- 08/12/2026: invio I11 prudente, «Da solo» spento di serie.
- 08/12/2026: hook pre-push con controlli da secondi prima di ogni push (#290).
- 08/12/2026: la tappa «Consensi» viene prima di ogni accensione di «Da solo» (unita con #293).
- 08/12/2026: Carlo avviato su Ryzhuk OS in una sessione separata.
