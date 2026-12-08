# Roadmap e checklist

Stato del progetto in un posto solo, per chi riprende il lavoro: persona o agente AI, con qualunque provider.
Si aggiorna a ogni task (`scripts/prepr.sh` avvisa se cambia il codice ma non questo file).
Com'è fatto il sistema: [`architettura.md`](architettura.md). Regole: [`../AGENTS.md`](../AGENTS.md).

**Ultimo aggiornamento:** 08/12/2026.

## Dove siamo
- **Fatto:**
  - fasi 1–11 e i piani successivi: miglioramento, rifacimento grafico, lavori rimandati, profilo a mano,
    qualità e velocità, avvio senza password;
  - piano «Stabilizzazione e contratti», S1–S6 chiuse il 03/12/2026 (piano e retrospettiva tolti dal repo nella
    pulizia: vedi la storia di git, PR #6, #7, #8, #24, #35);
  - piano «Otto funzioni + connettori e carriera», T0–T17 unite (T6–T17 il 03/12/2026, PR #17–#33; piano e
    retrospettiva tolti dal repo nella pulizia: vedi la storia di git);
  - piano [Estrazione locale con NuExtract](superpowers/plans/2026-12-03-estrazione-locale.md), E0–E4 chiuse il
    04/12/2026 (PR #40–#45; retrospettiva in `ottimizzazione/estrazione-locale.md`);
  - piani [JS e formati](superpowers/plans/2026-12-04-js-formati.md) (J0–J7 e J7-bis) e [Provider AI liberi](superpowers/plans/2026-12-04-provider-ai-liberi.md)
    (P1–P5), chiusi il 05/12/2026 (retrospettive in `ottimizzazione/js-formati.md` e `ottimizzazione/provider-ai-liberi.md`);
  - riepilogo per piano in `superpowers/plans/` (registro in fondo a ciascuno).
- **Priorità (decisione dell'utente, 02/12/2026):** prima la stabilità, poi tutte le tappe T6–T17. Fatte entrambe
  nel codice; restano le prove a mano dell'utente. Fuori da questo percorso nessuna funzione nuova senza
  richiesta. Il blocco della [proposta del 03/12/2026](proposte/2026-12-03-dopo-otto-funzioni.md) è chiuso: voci
  1, 2, 3, 4 e 7 fatte, 5 e 6 rimandate, 8–10 non si fanno (decisione dell'utente, 03/12/2026).
- **Collaudo di Carlo (05/12/2026):** preparazione chiusa (PR #125, #130, #133 e la PR di chiusura C0b); B0 fatto l'08/12
  (inventario a 892 voci, [differenze](superpowers/plans/2026-12-05-collaudo-carlo-differenze.md)); la
  [guida del collaudo del capo](prove/collaudo-capo.md) è pronta; la fase B
  (collaudo vero sulla copia separata) aspetta il via del capo
  ([piano](superpowers/plans/2026-12-05-collaudo-carlo.md)).
- **Finestra del collaudo (06/12/2026):** blocco finito (F1-F4, PR #136, #140, #144, #145; prova reale ✓ senza
  difetti). La finestra `/collaudo` è pronta per la fase B del collaudo
  ([piano](superpowers/plans/2026-12-05-finestra-collaudo.md), [retrospettiva](ottimizzazione/finestra-collaudo.md)).
- **Pulizia e versione personale (06–07/12/2026):** tappe 0–6 unite
  ([piano](superpowers/plans/2026-12-06-pulizia.md), [retrospettiva](ottimizzazione/pulizia.md));
  `architettura.md` rimanda a `MAPPA.md`.
  - Tappa 7 (spostamento in SearchJob-sviluppo): rinviata a sessioni ferme, la coordina Carlo
  - Tappa 8 (misure «dopo» e confronto): rinviata insieme alla 7, da cui dipende.
  - Residui da ricontrollare dopo #238, #249 e #253 (ancora aperte): `applications/letter.py` `answer_questions` e le
    funzioni di `classifications` senza chiamanti (`occupation`, `occupations_for_isco`, `activity`,
    `ccnl_for_ateco`). `jobs/salary.py` `forfettario` resta (decisione del capo).
- **Funzioni prima del collaudo (08/12/2026):** T1, T3b, T4, T6–T9 (gruppo #234, #263, #281) e T10a/T10b «Andamento»
  (#285) unite ([retrospettiva](ottimizzazione/funzioni-prima-del-collaudo.md)); 27 errori riuniti in `errori.md`.
  Da fare al collaudo: aprire a mano l'indirizzo dell'Albo agenzie; indirizzi Coursera, edX e Federica non verificati;
  test instabile `test_esco_install::test_occupation_pages_go_in_parallel_and_a_429_brakes_them` su Windows.
- **Indagine online su chi assume (07/12/2026):** N0–N4 unite (#250)
  ([piano](superpowers/plans/2026-12-07-indagine-online.md), [retrospettiva](ottimizzazione/indagine-online.md)).
  Da fare:
  - [ ] prova reale su 3 datori con il capo al PC, compresa la finestra con Chromium vero (mai provata);
  - [x] riga nel mockup, variante F (#279, sorgente `design/prototipo/index.src.html`; l'artefatto online va
    rigenerato a mano);
  - [x] avviso del CAPTCHA visibile anche senza il dettaglio dell'annuncio aperto (notifica #279, toast in tutta
    l'app #294);
  - [x] quota di Places sotto lo stesso lucchetto di `companies/finders/places.py` (#279:
    `settings/places_quota.take`, test `test_places_quota_is_one_step_for_parallel_subjects`);
  - [x] test instabile `user-settings.spec.ts:190` (#268, `ottimizzazione/instabili.md`).
- **SearchJob vivo (08/12/2026):** anteprima v2 e spec approvate dal capo
  ([spec](superpowers/specs/2026-12-08-searchjob-vivo.md), [piano](superpowers/plans/2026-12-08-searchjob-vivo.md),
  unito con #295).
  Fase 1 (~59 h: V0a, V0b, V1, V4a, V4b, V3); fase 2 (~74 h) dopo il parere del capo. Prossimo passo: la fase 1,
  dopo il collaudo.
- **Ultimo intervento:**
  - Difetti della prova P5 (05/12/2026), D1–D10 uniti:
    - D1 (#101): i valori dei campi etichettati dei documenti d'identità tolti prima del cloud (`strip_identity`);
      «Cognome:», «Nome:» e «Luogo di nascita:» pseudonimizzati in ogni testo;
    - D2 (#102): lettura delle foto sul PC con `qwen3.5:4b` (12 s su 8 GB), attesa massima 90 s, pausa di 10 minuti e
      notifica se il modello non risponde;
    - D3–D5 (#109): niente testo vuoto al cloud e «solo il testo» non proposto con OCR vuoto; la domanda di conferma
      non è più un errore; l'etichetta dice dove è stato analizzato il testo (migrazione 0103); foto HEIC, testo vuoto
      controllato dopo la MRZ, finestra immagine per le scansioni senza testo;
    - D6 (#108): con l'abbonamento i livelli tornano a scegliere il modello (peso «consumo»: economico haiku,
      bilanciato sonnet, qualità opus); controlli del profilo su haiku e contati come automatici, lettera automatica
      su sonnet; la scelta fissa dell'utente vince sempre;
    - D7 (#115): «Indaga» manda all'AI solo le righe del registro di chi indaga (utente e richiesta su ogni riga;
      l'amministratore vede tutto);
    - D8 (#121): nessun lavoro automatico usa Opus senza scelta fissa (riserva e chiave API comprese); con livello
      «qualita» controlli del profilo e lettera automatica su sonnet (sostituisce la parte «qualita» di D6);
    - D9 (#122): date affiancate non più lette come telefono, telefono dopo una data mascherato, intestazioni dei
      documenti non più nomi;
    - D10 (#123): all'indagatore arriva il testo tecnico dell'errore delle azioni HTTP, ripulito da segreti e dati
      personali, con il filtro per utente di D7;
    - blocco chiuso: errori riuniti in `ottimizzazione/errori.md`;
  - Monitor in tempo reale (05/12/2026), piano [`monitor`](superpowers/plans/2026-12-05-monitor.md): M1 (#110, modulo,
    flusso e stato), M3 (#117, emissione da AI, lavori, fonti, documenti, errori), M2 (#116, finestra, filtri, menu)
    e M4 (scoperta, aziende, link, import, ripiego, affinità, verifica). Prova reale in
    `prove/monitor/2026-12-05-prova-reale.md` (finestra vera con schermate: ricerca, riavvio, uscita; lettura con Ollama
    senza browser). **Restano:** non visti dal vivo una riga AI nella finestra, scoperta, aziende, link, import, ripiego
    e affinità; tre difetti (valutazione fallita data «fatto», avviso di riconnessione sopra l'intestazione, contatore
    in alto in ritardo); `errori-monitor-*.md` li riunisce il blocco di collaudo;
  - Fonti-mappa (05/12/2026), piano `fonti-mappa` chiuso (piano tolto dal repo nella pulizia, vedi la storia di git):
    - F0 (#104): licenza AGPL-3.0;
    - F2 (#106): catalogo «aziende italiane per ATS» (Stapply, CC0) e ricerca per nome in «Aggiungi a mano»; il
      catalogo completo generato dal capo il 05/12 e committato (1325 voci); opzione `--si`; aziende Manatal
      ricavate dagli annunci (il catalogo va rigenerato con `--ats manatal` per includerle);
    - F3 (#113): i punti vicini della mappa si raggruppano, clic sui punti non più perso;
    - F1 (#124): tempi con i mezzi pubblici da Transitous, con il link alle fonti; se non si può, stima come prima;
    - blocco chiuso: errori riuniti in `ottimizzazione/errori.md` (710, 730–732; insieme la 733 di Stabilità 3);
    - rifiniture: passaggio animato solo tra pagine diverse (clic persi, `mappa.spec.ts` instabile), test sulle
      guardie del tetto di Transitous, avviso «possono essere stime» accanto al link dei mezzi;
  - P4-bis (05/12/2026), documenti nel dubbio: la finestra di conferma chiede «È un documento d'identità?»; con «No»
    il documento resta normale (testo pseudonimizzato al cloud, categoria dell'Analista o «altro», letto dal
    Revisore), con «Sì» o senza risposta si archivia come identità; l'immagine parte solo con la sua conferma;
  - P5 (05/12/2026), chiusura dei piani «Provider AI liberi» e «JS e formati»: regole di skill, agenti, architettura
    e spec principale allineate a `run_role(data=, consents=)` e `privacy/destination.py`; prova reale senza AI
    (annunci falsi spariti, carta d'identità finta senza provider resta sul PC, scelta iniziale solo al superuser);
    errori riuniti (639–655); `commit.sh` trova il trailer anche nei worktree; retrospettiva con i token;
  - riordino del layout (04/12/2026): prototipo cliccabile completo, direzione «Scuro preciso», sorgenti in
    [`design/prototipo/`](design/prototipo/README.md) (si ricostruisce con `build.py`; critica e ricerca UX in
    `design/critica-mockup.md` e `design/ricerca-ux.md`);
  - E4 (04/12/2026), chiusura dell'estrazione locale: prova di accettazione su 20 pagine `layout`
    (`prove/2026-12-04-estrazione-locale.md`): NuExtract 95 annunci, 28 voci scartate dalla fedeltà, 21 s a pagina
    (40 s su quelle con annunci), contro `qwen3:8b` sul PC 66 annunci e 97 s; confronto con il cloud non fatto (chiavi
    nella cassaforte), resta all'utente. Registro del piano, errori E1–E4 riuniti in `errori.md`, retrospettiva e
    regole nuove (autorevisione nella skill, bozze `pr-<tappa>.md`, prove con il cloud dall'app);
  - chiusura del blocco dopo le otto funzioni (03/12/2026): voci delle descrizioni di #36, #37 e #38 riunite in
    `errori.md` (534–537), riga di #36 in `ottimizzazione/velocita-sviluppo.md`, stato in cima alla proposta;
  - #38 (03/12/2026): EURES, Jobicy, Himalayas, We Work Remotely e HN «Who is hiring?» accese di serie (richiesta
    dell'utente); prove senza rete vera con `SOURCES_ONLINE=false` e la guardia `_no_real_network`;
  - #37 (03/12/2026): errori per tappa (`errori-<tappa>.md`, chiusura con `scripts/riunisci_errori.py`) e token per
    subagent in `token_audit.py` (proposta, voci 1 e 4);
  - #36 (03/12/2026): `check.sh` con `pytest-xdist` (`-n auto --dist loadfile`, proposta voce 2);
  - PR #35 «Chiusura del blocco: registro, misure, retrospettiva, proposta» (03/12/2026): registri dei due piani,
    colonna nuova in `ottimizzazione/velocita-sviluppo.md`, retrospettiva, tre regole in `processo-di-lavoro.md` §4,
    proposta per il lavoro nuovo, prove a mano completate con «Sposta in…» e aggiornamento con riavvio;
  - `errori.md` riordinato: il secondo 195 (AiCost, R2) diventa 533, 500–501 prima di 510, ricucite la riga 389
    (andata a capo dentro `newline="\n"`) e la tabella spezzata da una riga vuota.

## Prossimi passi (in ordine)
- [x] Inventario dei problemi (2026-12-02; file tolto nella pulizia, vedi la storia di git, PR #6).
- [x] Stabilizzazione S1–S6: PR #13 CI più veloce, #15 E2E robusti e bacheca, #14 pulizia, #16 scanner E2E,
  #21 chiusura di S5, #24 S6 documenti, #25 E2E sull'interfaccia compilata, #28 ripristino robusto; poi
  #31 test MCP ed E2E connettori non più casuali e #34 privacy nel server MCP.
  - Ogni PR verso `main` passa la verifica su GitHub Actions (`.github/workflows/check.yml`): `check.sh` senza E2E
    e 3 giri di E2E, su Linux e su Windows; si unisce solo con 8 controlli su 8. Il PC resta libero (AGENTS.md).
  - Dopo il merge di S1, nel checkout principale su Windows: `py -3 -I scripts/fine-riga.py` (una volta) porta
    in LF i file estratti prima di `.gitattributes`; senza, biome segna i CRLF.
- [x] Otto funzioni T6–T17: #23 T6, #27 T7, #29 T8, #17 T9, #26 T10, #33 T11, #20 T12, #22 T13, #32 T14,
  #18 T15, #19 T16, #30 T17. Ogni PR dell'app con revisione indipendente del diff in parallelo alla CI.
- [x] **Proposta** [`proposte/2026-12-03-dopo-otto-funzioni.md`](proposte/2026-12-03-dopo-otto-funzioni.md)
  (decisione dell'utente, 03/12/2026):
  - fatte: 1 errori per tappa e 4 token per subagent (#37), 2 `check.sh` con `pytest-xdist` (#36), 3 vista Mappa nel
    mockup (artefatto aggiornato, nessuna PR), 7 EURES e fonti remote accese di serie (#38);
  - rimandate: 5 rossi E2E casuali su Windows (si osservano i prossimi giri, traccia a mano alla ricomparsa) e
    6 email codificata `%40` nei link (con la prossima PR di `privacy`);
  - non si fanno: 8, 9 e 10.
- [x] **Piano [Estrazione locale con NuExtract](superpowers/plans/2026-12-03-estrazione-locale.md)** (richiesta
  dell'utente, 03/12/2026): elenco di 114 siti classificato, NuExtract sul PC come alternativa all'Estrattore nel
  cloud; tappe E0–E4 fatte il 04/12/2026 (#40–#45), esito nel registro del piano.
  - [x] **NuExtract Estrattore predefinito (decisione del capo, 05/12/2026; prova #89), #92:** è consigliato e primo in
    «Automatico» se la «Verifica» di Ollama lo trova; le scelte fisse non cambiano; con tetto locale 0 legge il cloud.
  - [x] **Immagini con l'abbonamento Claude (05/12/2026), #94:** `claude -p` riceve le immagini in `stream-json`;
    prova reale con haiku e immagine finta letta giusta; privacy invariata.
  - [ ] 9 pagine `layout` su 20 non hanno annunci nel testo statico (Adecco, Manpower, Synergie, Michael Page e
    sezioni senza offerte): l'esito `layout` non basta a dire che il sito si legge senza browser.
- [x] **Piano [Siti JavaScript, formati e download dei dati](superpowers/plans/2026-12-04-js-formati.md)**
  (richiesta dell'utente, 04/12/2026; spec e piano approvati il 04/12/2026): classificazione corretta, lettura col
  browser, PDF/Word/Excel/locandine/widget ATS/RSS/sitemap, allegati nei Documenti, dati grezzi ed esportazione
  arricchita. Tappe J0–J7 unite il 04-05/12/2026 (#47, #48, #51, #55, #60, #68, #67, #72, J7 #73); esito nel
  registro del piano, prova e retrospettiva in [`ottimizzazione/js-formati.md`](ottimizzazione/js-formati.md).
  - [x] **Errori 635 e 636 corretti (J7-bis, #75):** un JSON diventa annuncio solo con titolo plausibile, link o id
    e un indizio d'annuncio, da risposte dello stesso sito o di un ATS noto; ogni modulo di `jobs/` si importa da
    solo. Prova reale in P5 (05/12/2026): artribune.com 0 annunci in 3 letture (prima 717 falsi), anche se la lista
    dei fornitori del banner (68 KB) è ancora tra le risposte lette; 0 anche su Job in Tourism, Michael Page e
    Talent Garden.
  - Decisioni aperte del piano: in «Decisioni aperte per il capo» qui sotto.
  - [ ] **Prova dell'utente:** 2 bandi scansionati, 2 locandine e un allegato salvato, passi in
    [`prove/2026-12-05-j7-scansioni-locandine.md`](prove/2026-12-05-j7-scansioni-locandine.md) (serve Tesseract con
    l'italiano nel `PATH` e un modello locale con la visione).
- [x] **Piano [Provider AI liberi](superpowers/plans/2026-12-04-provider-ai-liberi.md)** (decisioni dell'utente,
  04/12/2026; spec e piano approvati il 05/12/2026): nessuna funzione obbliga più al modello locale; privacy decisa
  in un punto solo (`privacy/destination.py`); identità al cloud solo con conferma ogni volta. Tappe P1–P5 unite il
  05/12/2026 (#65, #71, #74, #76, #77); esito nel registro del piano, retrospettiva in
  [`ottimizzazione/provider-ai-liberi.md`](ottimizzazione/provider-ai-liberi.md).
  - [ ] **Prova dell'utente** con Ollama e una chiave cloud, solo documenti finti (carta d'identità, attestato,
    locandina, «Invia anche l'immagine, questa volta»): passi in
    [`prove/2026-12-05-provider-ai-liberi.md`](prove/2026-12-05-provider-ai-liberi.md). Fatta in P5 la parte senza AI
    (nessun provider: la carta finta resta sul PC, nessuna chiamata; scelta iniziale solo al superuser).
- [ ] **Decisioni aperte per il capo** (05/12/2026, piani «Provider AI liberi» e «JS e formati»):
  1. ~~Un documento solo «nel dubbio», dopo la conferma, si archivia come identità e perde il testo~~: decisa
     dall'utente il 05/12/2026 e fatta in P4-bis (decide l'utente con «È un documento d'identità?», spec provider §5.3).
  2. ~~J5 rifiuta i PDF con `/OpenAction`, anche bandi innocui~~: deciso dall'utente il 05/12/2026, ora passano le
     azioni che cambiano solo pagina o vista (riga sotto, «Lavori aperti per la stabilità»).
  3. J4 usa una POST GraphQL in sola lettura all'endpoint fisso di join.com (lo spec JS §11 esclude le POST con httpx).
  4. Browser: soglia dello spec superata da maw.it (16,9 s e 798 MB su una pagina molto lunga); accenderlo per tutti
     i siti `serve_js` (oggi uno solo)? Tetto di 10 pagine col browser per giro (nei Limiti, J6); `lim=None` di
     `jsonld` col browser.
  5. `detect_identity` usa «TITOLARE» e «AGENZIA DELLE ENTRATE» come segni d'identità nei testi brevi: sono parole
     generiche, un CV corto con «titolare» e «patente di guida» torna identità (quindi resta sul PC o chiede la
     conferma).
- [x] **Tappa di stabilità SE-4** (04/12/2026, PR #58), server mai fermo sul database: 4 rotte `async def` con
  lavoro sincrono sul database diventano `def` (`upload_documents`, `upload_photo`, `preview_import`, `restore`),
  contratto AST contro le `async def` con sessione o I/O bloccante (`tests/test_async_routes.py`), test con uvicorn
  vero e lock SQLite (`/health-check` da 3,06 s a 0,02 s); i log del backend degli E2E falliti finiscono tra gli
  artefatti della CI. Errori 628–630 e 634 in `ottimizzazione/errori.md`; caso F (stallo su Windows) ancora aperto.
- [x] **Mini-tappa di stabilità «Regole degli errori»** (approvata il 05/12/2026): PR A (#66, unita) colonne e
  gravità del registro in ordine, `scripts/controlla_errori.py` in `check.sh`; PR B (#70, unita) ogni regola Grave o
  Critico cita il test, il lint o lo script che la controlla (9 controlli nuovi; la regola 10 solo in `AGENTS.md`).
- [x] **«Errori mai più»** (E1–E5, 05/12/2026): voci con controllo da 111 su 551 a 261 su 603; una voce nuova
  cita un controllo o «[scritta: motivo]»; ripetuti segnalati alla chiusura. Resta: la 704 deve citare il test di
  D1 (#101). Misura e limiti in [`ottimizzazione/errori-mai-piu.md`](ottimizzazione/errori-mai-piu.md).
- [ ] **Prossimo passo — prova reale dell'utente sul PC (fase 6 del processo):** i passi sono in
  [`prove/stabilizzazione.md`](prove/stabilizzazione.md): 1 avvio da `Avvia SearchJob.bat`, 2 ricerca vera sulle
  fonti attive, 3 bacheca da tastiera e frecce su «Sposta in…» chiuso (in Chrome su Windows possono spostare la
  scheda?), 4 aggiornamento con un clic e riavvio su Windows. Esito nella tabella in fondo al file; ogni difetto
  diventa una voce di `ottimizzazione/errori.md` e una PR. L'utente annota anche i cambiamenti e i miglioramenti
  che vuole.
- [x] **Riordino del layout (PR 96, 05/12/2026):** riordino grafico in variante F e prototipo cliccabile completati
  in [`design/prototipo/`](design/prototipo/README.md), con critiche e correzioni.
- [ ] **Ridisegno variante F nell'app vera (06–07/12/2026):**
  [spec](superpowers/specs/2026-12-05-ridisegno-variante-f.md), [piano](superpowers/plans/2026-12-06-ridisegno-variante-f.md)
  con il registro. R0–R10 unite (di R10: #206, #209, #212, #217 con la #211, #244); chiusura con
  [migliorie per pagina](design/migliorie.md) e [retrospettiva](ottimizzazione/ridisegno.md).
  **Prossimo passo:** immagini a 1366×768 e confronto con il prototipo ([comandi](prove/ridisegno/R10.md)), voto
  del critico e prova reale del capo sulla sua copia.
- [ ] **Poi si riprende il piano:** dopo la prova reale, i cambiamenti e i miglioramenti annotati dall'utente
  diventano voci del piano o PR, con il flusso a sei fasi.
- [ ] **Concorsi, tappa dopo il collaudo (decisione del capo, 07/12/2026):** dal bando (pagina, PDF caricato o
  lettura con l'AI) estrarre numero di posti, tassa di concorso, prove con le date e modo di candidatura (piattaforma,
  PEC, SPID), mostrati nella scheda «Concorsi» di T9; le date delle prove negli avvisi e nel calendario (dopo T6).
- [ ] **Prossimo passo dichiarato (05/12/2026), dopo la prova dell'utente dei provider AI liberi:** riprendere le
  tappe T6–T17 secondo `AGENTS.md` («prima la stabilità, poi tutte le tappe T6–T17»). Da chiarire con il capo
  prima di partire: il codice delle tappe T6–T17 risulta già unito (#17–#33, vedi «Dove siamo»), quindi «riprendere»
  vuol dire chiudere ciò che resta aperto (prove a mano dell'utente e seguiti), non rifarle.
- [ ] **Aperti per la stabilità (05/12/2026), dettagli in `idee/quaderno.md`:**
  - [x] **Stabilità 2 chiusa (05/12/2026)**, PR #83 (SB1), #84 (SB3), #87 (SB2): controlli AST più severi (import
    risolti, `timeout=None` come assente), DTZ011 accesa con date a Roma e cache del catalogo con chiave
    `(st_mtime_ns, st_size)`, rotte GET che non scrivono (`EXEMPT` tolto).
  - [x] **Stabilità 3 chiusa (05/12/2026)**, PR #103 (S3-2, test instabile isolato), #105 (S3-1, nessuna GET scrive
    nel database), #111 (S3-3, controllo AST su alias e `timeout` in posizione). Restano solo i limiti accettati nel
    quaderno («Lavori aperti per la stabilità»): forme rare del controllo AST e corsa nella cache del catalogo.
  - [x] PDF con `/OpenAction` e `/AA` (decisione dell'utente del 05/12/2026): ammessi solo con azioni di vista
    (`/GoTo` o destinazione, su tutta la catena `/Next`), rifiutati con URI, Launch, JavaScript, invio di moduli e gli
    altri tipi, in ogni versione scritta nel file, e nel dubbio (riferimento mancante, `/ObjStm`, chiave ripetuta,
    definizione illeggibile); `documents/pdfcheck.py`.
  - [ ] Domanda per l'utente: ammettere `/OpenAction` innocuo dentro un `/ObjStm` (oggi rifiutato per istruzione; i PDF
    di pdfTeX e hyperref lo hanno spesso).
  - [ ] Prova reale con Ollama e un provider cloud, dall'utente: `prove/2026-12-05-provider-ai-liberi.md`.
  - [ ] Mini-tappa P4-bis: «È un documento d'identità?» chiesto all'utente per i documenti nel dubbio.

## Debiti noti
Rinviati dal ridisegno (07/12/2026, funzioni nuove o backend nuovo): mappe ATS per sistema e Zucchetti; «Riprova adesso», frequenza e limite di
richieste per fonte; «Molto grande» come ridisposizione e non come zoom (F50).

Nessun debito aperto in `errori.md`. Rimandati per decisione dell'utente (03/12/2026), con costo e raccomandazione
nella proposta: rossi E2E casuali su Windows (`settings.spec.ts`, `admin.spec.ts:168`, `notes.spec.ts:191`,
`user-settings.spec.ts:87`) ed email codificata `%40` nei link degli annunci non mascherata dall'MCP (rischio basso).
Da tenere d'occhio (05/12/2026, errori 652 e 653): test instabili su Windows in CI, `tests/catalog/test_user_sites.py`
e `frontend/tests/admin.spec.ts` (gestione utenti); al secondo rosso isolato una tappa di debug.
Da collegare: forfettario (§6.1) pronto nel backend, non collegato a una schermata.

## Checklist di ogni task
- [ ] Branch da `main` aggiornato; lette la sezione dello spec, la tappa del piano e `ottimizzazione/errori.md`.
- [ ] Test prima del codice, anche con campi vuoti.
- [ ] `scripts/quick.sh` verde (numero dei test annotato).
- [ ] `scripts/prepr.sh`: nessun residuo, tipi non peggiorati.
- [ ] Registro del piano, questa roadmap e, se cambia la struttura, `architettura.md` aggiornati.
- [ ] Errori nuovi in `ottimizzazione/errori.md` con la regola che li evita.
- [ ] PR in italiano, squash su `main`, branch e worktree cancellati, `main` locale = GitHub.

## Invio automatico avanzato: chiuso (08/12/2026)
I0–I11 unite (#235, #266, #231, #252, #271, #274, #270, #287);
[piano](superpowers/plans/2026-12-07-invio-automatico.md), retrospettiva in `ottimizzazione/invio-automatico.md`.
Nessun invio vero provato: solo provider, posta e pagine finte.

- **«Da solo»** è spento di serie (la migrazione 0135 lo ha rispento) e vale solo per i profili dell'amministratore.
  Gli altri utenti inviano solo con il clic.

Da fare:
- [x] **Tappa di stabilità «Consensi», PRIMA di ogni accensione di «Da solo»** (decisione di Carlo, 08/12/2026;
  fatta il 08/12/2026, PR #293): un consenso a terzi, partner, marketing, newsletter, profilazione o altre selezioni non si
  spunta mai da solo (`applications/forms/consent.py`), alla prima corsa e nella ricetta, anche salvata prima; se è
  obbligatorio o già spuntato dal sito l'invio si ferma con «altro» e decide il capo, se è facoltativo resta vuoto.
  Il consenso al solo trattamento per la candidatura resta automatico. Lo snapshot legge il testo vicino alla casella.
- [ ] Interruttore «Da solo» per utente (~2 h), dopo il collaudo e la tappa «Consensi».
- [ ] In «approvazione» l'anteprima di un modulo senza ricetta mostra solo la prima pagina, con l'avviso; il resto si
  compila alla conferma (non risolto da #270).
- [ ] Nella riesecuzione una data in `input[type=date]` registrata come «text» non passa dal formato delle date: se
  il sito la rifiuta, il passo si ferma senza clic.
- [ ] La verifica delle risposte aperte ferma 2 risposte innocue su 19 (numeri in lettere), 8 inventate su 8.
