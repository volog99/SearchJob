# Ricerca web: invio automatico delle candidature (07/12/2026)

Metodo: stelle, ultimo push e licenza dei repo con `gh api repos/...` il 07/12/2026; il resto da pagine aperte con WebFetch o
da risultati di ricerca (dove è scritto «da ricerca» il numero non l'ho letto alla fonte primaria). Cifre di venditori marcate **[V]**.
Già nel progetto (non rifatto): modulo `applications/` con anteprima + conferma, `quick_apply.py`, `send.py`, `mailer.py`,
`followup.py` (bozze di solleciti), `forms/` (agente per i form, da AIHawk/autoply), `mail/replies.py` (lettura risposte),
`companies/exclusions.py` (esclusioni), `third_party/{AIHawk, autoply, career-ops, job-ops, JobSpy}` e `docs/riuso/`. Regola del quaderno:
niente invio automatico su LinkedIn, niente stealth/captcha.

## 1. Pezzi riusabili

| Nome | Link | Licenza | Stato (07/12/2026) | Cosa prendere | Come |
|---|---|---|---|---|---|
| ApplyPilot (Pickle-Pixel) | https://github.com/Pickle-Pixel/ApplyPilot | AGPL-3.0 (API GitHub) | 1,9k★, ultimo push 08/03/2026 | Pipeline a 6 fasi (scopri, arricchisci con cascata JSON-LD→CSS→AI, punteggio 1-10 con soglia, CV su misura, lettera, invio), `--dry-run`, lista siti bloccati in `config/sites.yaml`, N lavoratori con un Chrome ciascuno. Invio fatto da Claude Code + Playwright MCP: costoso, non lo copiamo | (b) idea; (c) solo con ok per singoli file. SearchJob è AGPL: compatibile, ma serve l'ok dell'utente per pezzo |
| AIHawk (feder-cr) | https://github.com/feder-cr/Jobs_Applier_AI_Agent_AIHawk | MIT | 32,8k★, push 02/12/2026 | Già in `third_party/`: banca risposte con provenienza, chiave canonica URL, agente form. Una fork di ApplyPilot lo descrive «solo LinkedIn Easy Apply» (affermazione di terzi) | già copiato (MIT, annotare) |
| autoply (khrees) | https://github.com/khrees/autoply | nessuna (API: `none`) | 0★, push 01/11/2026 | Già in `third_party/autoply`: CLI Greenhouse/Lever/Ashby, snapshot dei campi, opzione Patchright | solo idea (senza licenza non si copia in modo pulito: già annotato «solo uso personale») |
| career-ops | https://github.com/career-ops-hq/career-ops | MIT | 87k★, push 07/12/2026 | Già in `third_party/`: scanner ATS, modi di valutazione A-H, template, soglie | copia (MIT) |
| job-ops (DaKheera47) | https://github.com/DaKheera47/job-ops | Commons Clause (API: NOASSERTION; letto in `third_party/job-ops/LICENSE`) | 4,3k★, push 02/12/2026 | Router LLM delle email di risposta con soglie, dedup. Commons Clause vieta la vendita: per uso personale va bene, ma non è open source OSI | (b) idea / copia solo per uso personale: da dichiarare |
| Auto_job_applier_linkedIn (GodsScion) | https://github.com/GodsScion/Auto_job_applier_linkedIn | MIT | 3,1k★, ultimo commit 10/09/2026 | Solo come studio dei limiti Easy Apply (pause, domande aggiuntive). Contrario al contratto LinkedIn | no (nostra regola) |
| LinkedIn-Easy-Apply-Bot (nicolomantini) | https://github.com/nicolomantini/LinkedIn-Easy-Apply-Bot | Apache-2.0 | 1,2k★, push 30/11/2026 | Nulla: stesso rischio | no |
| claude-apply (LeoLaborie) | https://github.com/LeoLaborie/claude-apply | MIT | 4★, push 17/07/2026 | Idea: classifica gli ATS come «auto-capable» (Ashby) o «assistiti» (da ricerca) | (b) idea |
| Instaply (Aditya-00a) | https://github.com/Aditya-00a/Instaply | MIT | 19★, push 01/07/2026 | Idea: coda di bozze per Greenhouse/Lever/SmartRecruiters, l'utente approva | (b) idea |
| TagDig (ArmanJR) | https://github.com/ArmanJR/TagDig | nessuna | 0★, push 17/09/2025 | Solo lo schema di etichette (SUBMITTED, REJECTED, FIRST_INTERVIEW_INVITATION, SUBSEQUENT_..., OFFER_LETTER, NOT_APPLICABLE) e il trattamento dei rifiuti eufemistici («abbiamo scelto un altro profilo») | (b) idea, riscritta |
| ApplyTrail (rutuu) | https://github.com/rutuu/ApplyTrail | MIT | 1★, push 28/05/2026 | Classificazione email senza LLM a parole chiave (come prefiltro) | (b) idea |
| browser-use | https://github.com/browser-use/browser-use | MIT | 123k★, push 07/12/2026 | Solo se l'agente dei form attuale non basta; sarebbe una dipendenza nuova | no (eccezione da chiedere) |
| Greenhouse Job Board API (POST candidatura) | https://docs.greenhouse.io/job-board.html | documentazione ufficiale | letta 07/12/2026 | `POST boards-api.greenhouse.io/v1/boards/{token}/jobs/{id}`, Basic auth con chiave API **dell'azienda**: non utilizzabile da un candidato. Utile: elenco domande (`?questions=true`) per precompilare e campi `data_compliance` (GDPR) | (b) dati di fatto: il form web si compila col browser |
| Lever Postings API | https://github.com/lever/postings-api | doc ufficiale | letta 07/12/2026 | `POST /v0/postings/SITE/ID?key=` serve chiave del Super Admin; limite 2 POST/s. Stesso discorso: solo form web | (b) |
| Ashby `applicationForm.submit` | https://developers.ashbyhq.com/reference/applicationformsubmit | doc ufficiale | letta (parziale) | Serve chiave con `candidatesWrite` (azienda). Il feed delle offerte pubbliche è in sola lettura, senza chiave | (b) |
| SmartRecruiters Application API | https://developers.smartrecruiters.com/docs/application-api | doc ufficiale | da ricerca | `POST /postings/{uuid}/candidates` con `X-SmartToken`; pensata per siti partner | (b) |
| Gmail: requisiti mittenti | https://support.google.com/a/answer/14229414 | doc ufficiale | da ricerca | SPF/DKIM per tutti, DMARC per bulk (5.000+/giorno, cifra da blog), spam rate < 0,1% mai ≥ 0,3% | (b) dati |
| Anthropic «Building effective agents» | https://www.anthropic.com/engineering/building-effective-agents | articolo | da ricerca | Workflow a passi fissi + pochi passi LLM per compiti ben definiti; agente libero solo dove serve flessibilità; si parte semplici | (b) criterio di progetto |
| arXiv 2605.05257 (Career-Aware Resume Tailoring) | https://arxiv.org/pdf/2605.05257 | paper | da ricerca (solo sommario) | Provenienza per ogni frase del CV; il testo inventato non va mai sotto un datore reale | (b) idea |
| arXiv 2608.26171 (fabrication in hiring pipelines) | https://arxiv.org/pdf/2608.26171 | paper | da ricerca (solo sommario) | Misura di guardrail nei prompt e checkpoint umani | (b) idea |

## 2. Prodotti commerciali (fonti per lo più concorrenti: leggere con cautela)

- LazyApply: Trustpilot «bassa, circa 2» e lamentele su candidature saltate o compilate male (blog del concorrente LoopCV, https://blog.loopcv.pro/lazyapply-review/). **[V, concorrente]**
- LoopCV: bersaglio migliore dei bulk, ma ruoli di seniority sbagliata; una recensione isolata dice 2 candidature inviate su 60 tentate (da ricerca, aneddoto singolo).
- AIApply: auto-apply come componente a pagamento, costo reale sopra il prezzo annunciato, valutazione BBB F secondo una fonte; da verificare.
- JobCopilot: apprezzato l'autofill, lamentele su doppio addebito (da ricerca).
- Sonara: fonti discordi (chiusura febbraio 2024 secondo una, ancora attiva secondo altra): non affidabile, non usare come prova.
- Wonsulting: avrebbe chiuso l'invio in massa ad agosto 2025 dopo 1 colloquio ogni 50 candidature (circa 2%), fonte secondaria https://gracker.ai/blog/ai-job-apply-bots-2025, non verificata.
- Cause ricorrenti dei fallimenti (più fonti: Jobscan, Hiration, Kickresume, Trustpilot): form ATS complessi, verifica email, captcha, domande aperte compilate male, addebiti e rimborsi. 404 Media: «I applied to 2,843 roles» https://404media.co/i-applied-to-2-843-roles-the-rise-of-ai-powered-job-application-bots (non letto in dettaglio).
- Sulla pagina Indeed i divieti verso bot sull'Indeed Apply sono riportati solo da un sito di monitoraggio (https://conductatlas.com/platform/indeed/indeed-terms-of-service/provision/CA-P-028259/automation-of-indeed-apply-process-prohibited/): da controllare sui termini italiani prima di agire. LinkedIn: automazione vietata dalle sue pagine di aiuto https://www.linkedin.com/help/linkedin/answer/a1341387 e https://www.linkedin.com/help/linkedin/answer/90586 (account limitato o chiuso).

## 3. Prove: cosa fa ottenere risposte

| Tema | Dato | Fonte | Qualità |
|---|---|---|---|
| Volume vs mirato | Colloqui per candidatura nel Q1 2026: 11-20 candidature 9,25%; 21-50 6,96%; 51-100 4,65%; 100+ 2,58% (139.927 candidature) | https://huntr.co/research/job-search-trends-q1-2026 | utenti di una piattaforma, correlazione, [V] |
| Idem | 6-15 ruoli in tracciamento attivo = conversione più alta (260.000 utenti) | https://enhancv.com/blog/enhancv-data-study-active-pipeline-job-tracking/ | [V], non letto alla fonte |
| Idem | Chi manda 100+ candidature non ottiene più colloqui di chi ne manda 10-20 (indagine su laureati, campione non dichiarato) | https://www.ideas42.org/blog/its-not-a-numbers-game-why-quality-beats-quantity-in-the-job-search | non è un esperimento |
| Su misura vs generico | CV AI su misura 18% di risposte positive vs AI generico 10% (51 candidature per versione, 204 totali); **ma** CV umano a una colonna 31% e a due colonne 12% | https://www.kickresume.com/en/press/job-application-experiment/ | [V], osservazionale, USA, ruoli vendite/assistenza. Insegnamento: formato semplice a una colonna conta quanto il tailoring |
| Su misura | Callback 2,1 volte più alti col CV su misura | https://wellfound.com/blog/how-to-double-your-interview-rate-what-500-000-job-applications-revealed | [V], metodo non verificato |
| Lettera | Esperimento sul campo: 7.287 candidature finte (lug 2019-gen 2020); lettera su misura +53% di callback vs nessuna lettera. Il tasso della lettera generica non compare nel testo che ho letto | https://www.resumego.net/research/cover-letters/ | [V] ma disegno con gruppo di controllo; 2019, USA |
| Lettera, lettura | 83% dei selezionatori la legge «spesso/sempre» (Resume Genius, https://resumegenius.com/blog/cover-letter-help/cover-letter-statistics); 26% in un'altra indagine ResumeBuilder 2024 (da ricerca) | | indagini, contraddittorie |
| Segnalazione/rete | Chi ha avuto colloqui: 62% candidatura online, 14% segnalazione, 13% contattato dal recruiter, 12% rete (503 rispondenti); mediana candidatura→colloquio circa 6 giorni | Huntr (link sopra) | autodichiarato |
| Segnalazione | «11 volte più probabilità di assunzione» per i segnalati | ideas42 (link sopra) | cifra citata, non verificata |
| Contatto diretto | Email brevi (<100 parole) 11,9% di risposte vs 1,9% tra 100 e 200 parole (6.000 email di studenti) | https://www.wayup.com/guide/community/5-ai-prompts-to-write-networking-emails-that-actually-get-a-reply/amp/ | [V], metodo non verificato |
| Follow-up | Dopo 3-5 giorni: risposte da 5% a 14% (un solo caso) | https://www.trykondo.com/blog/the-numbers-game-understanding-cold-networking-success-rates | aneddoto [V]. **Nessuno studio controllato trovato**; Kickresume: la maggior parte delle risposte arriva entro 3 giorni |
| Tempo di invio | Martedì il giorno più citato (SmartRecruiters su 270.000 annunci USA/Canada; ZipRecruiter); meno di un quarto candida il primo giorno, quasi il 60% entro la settimana; meglio entro 48 ore | https://www.cnbc.com/2023/08/15/best-day-of-the-week-to-apply-for-a-new-job-according-to-ziprecruiter.html | [V], USA, non per ATS. Per l'ora: nessuna prova |
| Affollamento | 254 candidati per annuncio su Greenhouse, candidature per recruiter +412%; 90% dei datori pensa di aver scartato candidati veri perché sembravano falsi o AI; 86% ha cambiato il processo (49% aggiunge un colloquio umano) | https://fortune.com/2026/07/27/greenhouse-ceo-daniel-chait-ai-doom-loop-job-seekers-spam-interview-applications-unemployment/ e https://www.greenhouse.com/newsroom/nine-in-ten-employers-believe-theyve-turned-away-real-candidates-as-ai-floods-job-applications | [V] ma dati di grande piattaforma |
| Controcampione | 300+ candidature di neolaureati: 12% di qualunque risposta, indipendente dall'aderenza ai requisiti | https://www.business.com/hiring/new-graduates-job-search-experiment/ | piccolo; contro il tailoring |
| ATS e parole chiave | Nessun numero indipendente che dimostri un rifiuto automatico per parole chiave: **non trovato** | – | lacuna |
| Posta | Mittente non bulk: richiesti SPF e DKIM; spam rate < 0,1%; il limite «500 al giorno» per account personale **non** l'ho trovato in fonti ufficiali | https://support.google.com/a/answer/14229414 | ufficiale |
| Italia, GDPR | Per CV spontanei il consenso non è dovuto; l'informativa art. 13 va data al primo contatto utile (art. 111-bis Codice Privacy); la «formuletta» nel CV non è necessaria. Fonti secondarie; testo di legge **da verificare** | https://www.legiscope.com/blog/curriculum-spontanei-informativa-consenso.html , https://www.cybersecurity360.it/legal/privacy-dati-personali/curriculum-vitae-gdpr-compliant-cosa-cambia-per-lautorizzazione-al-trattamento-dati/ | secondarie |
| Fedeltà | Paper 2026 su fabbricazione: baseline inventa contenuti (anche intestazioni); guardrail e checkpoint umani li riducono | https://arxiv.org/pdf/2608.26171 | solo sommario letto |
| Architettura | Workflow a passi fissi per compiti ben definiti, agenti solo dove serve flessibilità; si parte da chiamate dirette | https://www.anthropic.com/engineering/building-effective-agents | articolo ufficiale |
| Classificazione email | Etichette a 6 classi + approvazione umana prima di cambiare lo stato | TagDig (link in tabella), n8n https://n8n.io/workflows/15463-track-daily-job-applications-from-gmail-to-google-sheets-via-gpt-4o-mini-with-approval/ | progetti piccoli |

Lacune dichiarate: nessun dato controllato su follow-up, ora di invio, parole chiave ATS e portali italiani (InfoJobs, Subito, Jobrapido non trovati). Reddit/HN non indicizzati dalla ricerca.

## 4. Canali: sintesi operativa

1. Email diretta (candidatura o contatto): è il canale con meno attrito tecnico. Da account personale basta SPF/DKIM del provider, volumi bassi (decine al giorno, mai a raffica), allegato PDF piccolo, oggetto chiaro, nessun tracker/pixel. Rate limit e cool-down per azienda li imposta SearchJob.
2. Form ATS: le API di invio sono riservate all'azienda (chiave del datore). Per un candidato resta il form web in browser. Greenhouse, Lever, Ashby sono i più regolari; Workday richiede un account per azienda e ha flussi lunghi: fuori dal perimetro dell'invio autonomo, solo bozza/compilazione assistita.
3. Easy Apply LinkedIn/Indeed Apply: vietato dai contratti d'uso, rischio account; nostra regola già lo esclude.
4. Pattern browser: per ATS noti un compilatore deterministico (Playwright, selettori per sito) e l'LLM solo per le domande libere; agente libero solo come ripiego con anteprima (l'unica fork di ApplyPilot che ho visto in tal senso: https://github.com/ibarrajo/ApplyPilot, non verificata in dettaglio).

## 5. Dieci idee in ordine di valore per SearchJob

1. **Soglia di qualità + tetto giornaliero basso** (decine, non centinaia): i dati Huntr/Enhancv/ideas42 dicono che meno e meglio vince; oggi `quick_apply._limit_reason` esiste, estenderla con punteggio minimo e numero massimo per settimana. Costo basso.
2. **Preferire l'email a un referente al form**: invio diretto a recruiter/responsabile (messaggio sotto 100 parole, un solo invito all'azione) quando l'annuncio o il sito dà un contatto; il form resta il ripiego. Le prove sono deboli ma coerenti col 13-14% di recruiter e segnalazioni di Huntr. (b)
3. **Cancello di fedeltà con provenienza**: ogni frase del CV/lettera collegata a un fatto del profilo (idea di arXiv 2605.05257); blocco dell'invio se una frase non ha origine. È già nelle regole non negoziabili: renderlo test obbligatorio prima di «invia».
4. **Dedup e cool-down per azienda**: stessa azienda e stesso ruolo su più portali (normalizzazione azienda+titolo, già in job-ops/AIHawk key.sql), una sola candidatura per azienda ogni N giorni (es. 30), lista nera già presente.
5. **Compilatore deterministico per Greenhouse/Lever/Ashby + LLM solo per risposte aperte**, con `--dry-run` e anteprima dei campi (screenshot); Workday/portali chiusi = solo «apri e prepara» (bozza). Evita i costi e gli errori dei prodotti agent-only.
6. **Ciclo di apprendimento dagli esiti**: classificare le risposte in 6 classi (TagDig) con prefiltro a parole chiave e conferma umana per cambiare stato (n8n); poi report «tasso di risposta per fonte, punteggio, variante di lettera» e proposta (non automatica) di alzare la soglia. Parte già in `mail/replies.py`.
7. **Sollecito unico a 5-7 giorni, breve, con un fatto nuovo**: già in `followup.py` (bozze); aggiungere tetto di un solo sollecito e registro per misurare l'effetto, perché nessuno studio lo dimostra.
8. **A/B interno di lettere e CV a una colonna**: due varianti assegnate a caso, esito misurato dopo 14 giorni; Kickresume mostra che il formato a una colonna pesa quanto il tailoring. Servono 30+ invii per variante prima di concludere: dirlo nell'interfaccia.
9. **Orario di invio**: invio in giornata lavorativa (martedì-giovedì mattina) ma soprattutto entro 48 ore dalla pubblicazione; la ricerca di annunci freschi vale più dell'ora. Lo scheduler deve dare priorità ai nuovi annunci.
10. **Italia: informativa invece della formuletta**: allegare/linkare l'informativa art. 13 breve al primo contatto, nessuna riga di consenso obbligatoria, mai campi vuoti; esporre in impostazioni il testo e farlo verificare da un consulente o dal testo vigente dell'art. 111-bis prima di dichiarare la conformità.

## Consiglio (3 righe)
Non costruire un agente libero che «clicca ovunque»: i prodotti commerciali falliscono proprio lì (form, captcha, domande aperte, addebiti). Meglio un flusso deterministico con pochi passi LLM, email diretta come canale preferito, form compilati solo per ATS regolari, soglia alta e tetto basso.
Il vantaggio sta nel cancello di qualità (fedeltà, dedup, cool-down, lista nera) e nel ciclo di apprendimento: sono ciò che gli altri non hanno e dove i dati dicono che si vince. ApplyPilot (AGPL) serve solo come idea (b); nessuna copia (c) proposta.

# AGGIUNTA (richiesta del capo): compilare qualunque form, imparare un sito una volta sola

Già nel codice (letto in `applications/forms/`): `snapshot.py` legge i campi dall'albero di accessibilità di Playwright
(`aria_snapshot(mode="ai")`, riferimenti `[ref=eN]`), `agent.py` si ferma su CAPTCHA, login, dati sensibili, campi sconosciuti,
troppi passaggi («Serve intervento»), `fields.py` classifica i campi. Manca: la **ricetta salvata per sito** e il rilevamento della deriva.

## 6. Agenti browser e compilatori (stato verificato con `gh api` il 07/12/2026)

| Pezzo | Link | Licenza | Stato | Cosa prendere | Come |
|---|---|---|---|---|---|
| Skyvern | https://github.com/Skyvern-AI/skyvern | AGPL-3.0 | 23,6k★, push 07/12/2026 | Modello «registra e riesegui»: dopo un'esecuzione riuscita genera codice per blocco, le esecuzioni successive saltano modello e screenshot; se il codice incontra layout cambiato o campo nuovo, rilancia l'agente e rigenera la cache; API per cancellare gli script https://www.skyvern.com/docs/developers/features/code-caching | (b) idea (la stessa strategia che vogliamo); (a) usarlo come processo esterno è pesante, sconsigliato; (c) no |
| Stagehand | https://github.com/browserbase/stagehand | MIT | 26,3k★, push 07/12/2026 | Cache di `act()`: chiave = istruzione + contenuto pagina (albero di accessibilità) + opzioni, con nomi delle variabili e non i valori; a un cambio della pagina la chiave non corrisponde e si richiama l'LLM. Nessun auto-riparo descritto https://docs.stagehand.dev/v3/best-practices/caching . È TypeScript | (b) idea di chiave di cache; copia (c-MIT, senza obbligo) possibile ma non portabile in Python |
| browser-use | https://github.com/browser-use/browser-use | MIT | 123k★, push 07/12/2026 | Agente generico; dipendenza pesante (ne controlla il browser e le chiamate LLM) | no (eccezione da chiedere); idea del ciclo osserva-agisci già coperta da `forms/agent.py` |
| LaVague | https://github.com/lavague-ai/LaVague | Apache-2.0 | 6,4k★, ultimo push 21/01/2025 (abbandonato) | Nulla | no |
| Agent-E | https://github.com/EmergenceAI/Agent-E | MIT | 1,3k★, push 04/05/2026 | Analisi del DOM per l'LLM (skill di lettura del DOM, nessuna ricetta) | (b) idea, valore basso |
| Playwright MCP | https://github.com/microsoft/playwright-mcp | Apache-2.0 | 40,6k★, push 01/12/2026 | Lo snapshot di accessibilità che SearchJob già usa; niente da aggiungere | già in uso come concetto |
| Steel Browser | https://github.com/steel-dev/steel-browser | Apache-2.0 | 8,1k★, push 05/12/2026 | Browser come servizio; non serve in locale | no |
| AIHawk (form logic), autoply, ApplyPilot (CAPTCHA con CapSolver opzionale) | link nel §1 | MIT / nessuna / AGPL | – | Banca risposte e agente form già copiati. **CapSolver e simili: non prendere** (evasione, escluso dal capo) | – |
| Selettori che si riparano: Playwright healer, playwright-eir, arXiv 2603.20358 | https://arxiv.org/pdf/2603.20358 , https://blog.devgenius.io/building-playwright-eir-a-self-healing-locator-engine-with-a-measured-0-false-heal-rate-70eac1c27bf7 | paper / blog | letti solo i sommari | Ricerca di un elemento rotto per ruolo+nome da albero di accessibilità, con soglia di confidenza prima di riprovare; confronto di due snapshot ARIA per vedere la deriva | (b) idea |

## 7. Ricetta per sito: come salvarla e quando reimparare (proposta di progetto, ricavata dalle fonti sopra)

- **Chiave:** `ats_tipo` (riconosciuto dall'URL, come `career-ops/ats-vendor.mjs`) + host + percorso normalizzato dell'annuncio (senza parametri di tracciamento: Stagehand filtra gli stessi). Una ricetta per ATS vale per tutte le aziende che lo usano; l'host specifico sovrascrive.
- **Contenuto per passo:** (1) mappa semantica `campo canonico → {ruolo, nome accessibile, etichetta normalizzata, tipo, obbligatorio, opzioni}` (non il selettore soltanto: Skyvern e i paper usano ruolo e nome); (2) più localizzatori in ordine: `get_by_role+name` → `get_by_label` → `name/id` → testo vicino → ultimo, `xpath`; (3) azione (compila, scegli opzione, carica file, avanti); (4) segnale di fine passo (pulsante «Avanti» atteso, titolo del passo); (5) iframe/shadow DOM: percorso del frame. I valori **non** si salvano nella ricetta (come le variabili di Stagehand): dal profilo.
- **Impronta (fingerprint) per rilevare la deriva:** hash dell'insieme ordinato `(ruolo, nome normalizzato, tipo, obbligatorio)` dei campi del passo, calcolato su `aria_snapshot`; due livelli: *stretta* (uguale = esegui la ricetta senza LLM) e *morbida* (somiglianza di insieme, es. ≥0,9: esegui ma segna «da verificare»); sotto soglia o campo obbligatorio nuovo = si ferma e reimpara.
- **Fallimento di passo:** campo non trovato dopo la scala di fallback, errore di validazione del sito dopo l'invio del passo, pulsante «Avanti» assente, URL/titolo inatteso = deriva. Azione: invalida la ricetta di quel passo (non dell'intero sito), rilancia l'agente solo da quel passo, salva la nuova versione con numero e data, e tieni la precedente per confronto (idea del Clear Cached Scripts di Skyvern).
- **Prima volta:** sempre con anteprima dei campi e conferma dell'utente; la ricetta diventa «fidata» dopo N invii riusciti (suggerito: 2) e solo allora passa senza anteprima dei campi (l'anteprima finale prima dell'invio resta, come oggi).
- **Cautela:** le ricette si salvano senza dati personali (solo struttura); test di contratto con pagine HTML finte per ogni ATS (vedi `backend/tests/`), nessun sito reale in CI.

## 8. Domande aperte, file, widget, flussi lunghi

- **Banca risposte:** domanda → risposta con provenienza (AIHawk `answers`, già copiato). Ordine: corrispondenza esatta sul profilo → corrispondenza semantica (affinità locale già presente) → se manca, **stop e domanda all'utente**, poi si memorizza con la formulazione normalizzata. Mai risposte inventate: prassi già nelle regole non negoziabili; arXiv 2608.26171 conferma che i guardrail nel prompt non bastano senza checkpoint umano. Campi sensibili (stipendio, disabilità, nazionalità, dati di diversità) sempre all'utente o «preferisco non rispondere» se l'opzione esiste.
- **Upload:** `set_input_files` su `input[type=file]`; se il campo è nascosto, usare `expect_file_chooser` (documentazione Playwright). Verifica dopo il caricamento che compaia il nome del file nell'albero. Lettera allegata solo se il campo la chiede; formato PDF, nome file neutro (`attachment_name` esiste).
- **Menu a tendina:** `select_option` per `<select>`; per combobox personalizzati (React-Select) aprire, digitare, scegliere l'opzione con `role=option` e rileggere il valore. **Date:** preferire la digitazione nel formato del placeholder; se il widget la blocca, usare il campo nascosto o chiedere all'utente. **Iframe:** `frame_locator`; **shadow DOM:** i localizzatori Playwright lo attraversano per CSS e ruolo, non per XPath. **Più pagine/popup:** attendere il nuovo passo dal segnale di fine passo, gestire `context.expect_page` per modali in finestra nuova. Tutto da verificare con prove su pagine finte prima di dichiararlo.
- **Limite di passi e tempo** (già in `agent.py`): mantenerlo come interruttore di sicurezza.

## 9. CAPTCHA e anti-bot: solo rilevare e passare all'utente

- Già fatto in `forms/agent.py` (iframe `recaptcha/hcaptcha`, testo «non sono un robot»). Aggiungere Cloudflare Turnstile (iframe `challenges.cloudflare.com`) e pagine «verifica del browser» (titolo «Just a moment»); mappa dei marcatori da verificare sulle pagine reali.
- Azione: sospendere l'esecuzione, aprire la finestra visibile del browser con focus sul passo, notificare in app, riprendere dopo il «fatto» dell'utente (il browser resta aperto, stato conservato). Nessun CapSolver, nessun stealth, nessun cambio di impronta (decisione del quaderno).
- Verifica via email («conferma il tuo indirizzo»): non cliccare i link automaticamente se arrivano da mittenti fuori elenco; l'utente conferma o la lettura IMAP già presente indica il link con anteprima.

## 10. Rilevare il successo (nessuno standard: segnali combinati)

1. Pagina di conferma: URL con `confirmation|thank|success|grazie|candidatura inviata`, titolo o heading simile, scomparsa del pulsante di invio e del form (confronto con l'impronta del passo finale).
2. Risposta di rete: la richiesta POST finale con stato 2xx (osservabile con `page.expect_response`), più utile del testo.
3. Email di conferma dell'azienda nell'inbox entro 10-30 minuti (lettura IMAP già presente, classe SUBMITTED di TagDig); molti ATS la mandano.
4. Stato «Inviata, non confermata» finché non arriva un segnale: mai contare un invio come riuscito col solo clic. Screenshot della pagina finale e dei campi inviati in archivio cifrato come prova.
5. Se i segnali sono assenti dopo il tempo massimo: avviso all'utente, nessun secondo invio automatico (evita candidature doppie).

## Idee aggiuntive in classifica (si inseriscono nella top 10 sopra)
A. **Ricette per ATS con impronta a due livelli** (§7): è il cuore della richiesta e il vantaggio rispetto a Skyvern/Stagehand che richiamano l'LLM a ogni deriva senza storia. (b), nessuna copia; lavoro stimabile in due tappe: archivio ricette + riesecuzione, poi deriva e reimparare.
B. **Banca risposte con stop e domanda** (§8): è già in parte presente; completare la memoria della formulazione.
C. **Rilevamento del successo a tre segnali** (§10): evita sia i falsi invii sia i doppi invii.
Consiglio: non adottare Skyvern/browser-use come dipendenza; riscrivere l'idea «registra e riesegui» sopra il codice di `forms/` (Playwright e aria snapshot già presenti), con la cache per ATS e host e il passo all'utente su CAPTCHA.

## 11. Copia del codice (decisione del capo del 07/12/2026)
Il capo ha ammesso la copia (c) di Skyvern e ApplyPilot e, da oggi, di codice di qualunque licenza senza un ok per pezzo.
Clone superficiale il 07/12/2026; in `third_party/` solo i file utili, con `SOURCE.md`.

| Progetto | Commit | Data del commit | Licenza | Cartella |
|---|---|---|---|---|
| Skyvern | `7a33296a2dcf8095b38c6d2bd5c51508bb4f2f6c` | 07/12/2026 | AGPL-3.0 (file `LICENSE`) | `third_party/skyvern/` |
| ApplyPilot | `4a8d521f67f5139811c0a910ef37410f8e6d836a` | 08/03/2026 | AGPL-3.0 (file `LICENSE`) | `third_party/applypilot/` |

Mappa per tappa (file e funzioni → modulo di SearchJob): spec `docs/superpowers/specs/2026-12-07-invio-automatico-avanzato.md`
§10. Da non portare: la parte CapSolver di ApplyPilot e la sua regola «answer YES» sulle competenze dello stesso dominio.
