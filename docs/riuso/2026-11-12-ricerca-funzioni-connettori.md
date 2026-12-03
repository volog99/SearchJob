# Ricerca: funzionalità, strumenti, connettori e plugin per SearchJob (12/11/2026)

Cinque ricerche in parallelo (fonti di annunci, prodotti concorrenti, integrazioni, servizi italiani, AI e sviluppo),
circa 300 ricerche web e prove dal vivo con curl. Sono escluse le cose che SearchJob ha già (verificato nel codice):
netto da RAL con addizionali MEF (`jobs/salary.py`), CCNL con codice CNEL (`jobs/ccnl.py`), ESCO (`jobs/esco.py`), NASpI
e obblighi, banca risposte, storie STAR, A/B dei CV, annunci fantasma, trattativa, compilazione dei form.
Legenda: ✔ provato dal vivo · ~ solo fonti secondarie · **Dip.** = serve una dipendenza nuova (eccezione dell'utente).

## A. Costi e qualità dell'AI (verificato nel codice: oggi assenti)
| Voce | Cosa porta | Note |
|---|---|---|
| Prompt caching Anthropic | Input ripetuto (system dei ruoli, profilo) a 0,1× del prezzo | `ai/providers/anthropic.py` non manda `cache_control` e non legge `cache_read_input_tokens` (costi stimati sbagliati) |
| Structured outputs Anthropic | JSON sempre valido, niente tentativi ripetuti | Oggi `json_schema` arriva al provider Anthropic e viene ignorato |
| Message Batches API | −50% sui lavori non urgenti (analisi notturna annunci, riepiloghi), cumulabile con la cache | Risultati quasi sempre < 1 h |
| Citations API | Ogni frase di CV/lettera porta la frase sorgente → verifica di fedeltà più forte | Non insieme al JSON strutturato |
| Routing tra modelli | Modello economico per estrarre/classificare, forte solo per scrivere | Logica copiata da RouteLLM (Apache-2.0) |
| Ricerca ibrida FTS5 + model2vec (RRF) | Ricerca veloce e affinità con sinonimi | ~30 righe, FTS5 e numpy già presenti |
| Riconoscitori italiani di Presidio | P.IVA, patente, passaporto, CIE con checksum nella pseudonimizzazione | MIT, si copiano le regex |
| LLM locale piccolo (Qwen3 via Ollama, provider esistente) | Estrazione dagli annunci senza token cloud | Con `json_schema`; nessuna dipendenza |
| NER italiano rizzo-pii-0.3B | Nomi senza etichetta che le regex mancano | **Dip.** torch (~0,5 GB RAM) |

## B. Più annunci (fonti nuove)
| Fonte | Cosa porta | Come | Note |
|---|---|---|---|
| **Lettore generico sitemap + JSON-LD** ✔ | Randstad, Adecco (6.660), Gi Group (4.336), Helplavoro (~11.000), Umana (1.271), Synergie: >30.000 annunci IT | sitemap con `lastmod` + lettore JSON-LD esistente | Rispettare Crawl-delay (Gi Group 120 s → solo novità) |
| **EURES** ✔ | Offerte dei CPI italiani (4.672) e di tutta la UE, filtro per URI ESCO | API JSON pubblica non documentata, senza chiave | Ritmo lento (10 s), adattatore robusto. Fatto in T10: schema da rorar/EURES-API-Documentation (MIT, non ufficiale), province NUTS-3 da ISTAT «Elenco dei comuni» (CC BY 4.0); riuso dei dati consentito citando la fonte («via EURES») |
| ATS Ashby ✔, Recruitee ✔, Teamtailor ✔ (RSS), Workable | Lavori per azienda (Ashby anche RAL) | API pubbliche come gli ATS già presenti | Workable con rate limit stretto |
| ATS Breezy, BambooHR, Pinpoint, Manatal, HireHive, Rippling, Gem, Polymer ~ | Lavori delle aziende seguite | JSON per azienda | Non documentati: fragili |
| Jobicy ✔ (`geo=italy`), Himalayas ✔ (`country=IT`) | Remoti per l'Italia | API gratuite | Citare la fonte; Jobicy max 1/ora |
| We Work Remotely ✔, Real Work From Anywhere ✔, Working Nomads ✔ | Remoti | RSS/JSON | — |
| HN «Who is hiring» ✔ | Thread mensile, molti remoti/UE | API Algolia | Testo libero → estrattore AI |
| Careerjet v4 | Aggregatore `it_IT` | API con chiave partner gratuita | Vuole IP/UA dell'utente |
| Openjobmetis ✔, Manpower | Agenzie | sitemap + HTML (niente JSON-LD) | Manpower fragile |
| Euraxess | Ricerca/dottorati | sitemap + HTML | robots vieta la ricerca: solo sitemap |
| Ticonsiglio/Concorsando ✔ | Notizie su concorsi | RSS | Articoli, non annunci |
| Miglioramenti esistenti | Lever host UE; Jobicy endpoint nuovo; SmartRecruiters: robots vieta i bot (annotare) | — | — |
| Da escludere | Bakeca, Subito, Trovolavoro, ConcorsiPubblici (robots/anti-bot), Welcome to the Jungle (chiave non ufficiale), Indeed Publisher (chiusa), LinkedIn MCP (ban) | — | — |

## C. Telefono, avvisi e Windows
| Voce | Cosa porta | Note |
|---|---|---|
| **ntfy** | Avvisi push su Android/iOS (annunci affini, scadenze, colloqui) | Un POST HTTP; inviare solo testi generici su ntfy.sh pubblico, oppure ntfy in proprio |
| **PWA + Web Share Target** | App installabile; «Condividi» un annuncio dal telefono → SearchJob | Share target solo Chrome Android; serve HTTPS (Tailscale Serve) |
| Tailscale Serve (guida) | Accesso da fuori casa con HTTPS, senza aprire porte | Programma esterno gratuito; mai Funnel (pubblico) |
| **Feed ICS in abbonamento** | Il calendario del telefono/Outlook si aggiorna da solo | URL con token lungo e revocabile |
| **Inviti iMIP via SMTP** | Il colloquio arriva come invito nella propria casella | Riusa SMTP; da provare con Gmail/Outlook veri |
| Notifiche toast di Windows | Avviso nativo anche a browser chiuso | WinRT via PowerShell |
| Avvio automatico + icona nella tray | SearchJob parte all'accesso; menu Apri/Pausa/Esci | `winreg` + ctypes (codice infi.systray BSD-3) |
| Scorciatoie PWA, «Apri con SearchJob» per PDF/DOCX | Come un'app vera | Manifest |
| Webhook in uscita (HMAC) | Un solo meccanismo per n8n, Home Assistant, Make, Zapier | — |
| Telegram, Gotify, Pushover, Matrix | Alternative a ntfy | **Telegram è fuori ambito nello spec principale (§16)**: serve un'eccezione |
| Calendari bidirezionali (Google, Microsoft Graph, CalDAV) | Colloqui scritti nel calendario online | **Fuori ambito (§16)**: serve un'eccezione; il feed ICS copre gran parte |
| WhatsApp Cloud API, Signal | Avvisi | Costosi o pesanti: sconsigliati |

## D. SearchJob come server MCP
| Voce | Cosa porta | Note |
|---|---|---|
| **Server MCP stdio** | Da Claude Desktop (abbonamento dell'utente): leggere annunci e candidature, aggiungere un annuncio, preparare bozze | `mcp` 2.3.0 già installato (`MCPServer`); tutto ciò che esce passa da `pseudonymize()`, mai documenti d'identità; azioni di scrittura confermate |
| Playwright MCP per l'assistente | Navigare i portali dall'assistente | Serve Node; non è un confine di sicurezza |

## E. Preparazione ai colloqui
| Voce | Dove si vede | Note |
|---|---|---|
| Domande vere per azienda (da web e Reddit) nella scheda di preparazione | Glassdoor, Exponent, Final Round | Niente scraping di Glassdoor |
| Simulazione in inglese e altre lingue | Yoodli, LinkedIn Premium | Parametro lingua all'Intervistatore |
| «Parlami di te» in 30/60/120 s per annuncio | Careerflow, Big Interview | AI + verifica di fedeltà |
| Domande da fare al selezionatore | Big Interview | — |
| Email di ringraziamento dopo il colloquio | Huntr, AIApply | Come i solleciti |
| Lista del giorno del colloquio (ora di partenza dal tragitto, documenti, storie) | Notion, Huntr | Riusa tragitto |
| Andamento dei punteggi delle simulazioni | Yoodli | Dati già prodotti |
| Analisi di una risposta scritta (punti toccati e mancanti, termini del mestiere) | Google Interview Warmup | Locale, senza AI |
| **Simulazione a voce** (trascrizione + voce del selezionatore, intercalari, ritmo) | Yoodli, Big Interview | Senza dipendenze: whisper.cpp come programma esterno + voce italiana di Windows (o Piper, GPL, esterno). faster-whisper/Kokoro = **Dip.** Web Speech di Chrome manda l'audio a Google |
| Trascrizione di un colloquio vero registrato | Final Round | Dati di terzi: solo uso personale |
| Allenamento ai test (logici, numerici, inglese, quiz dei concorsi) | Indeed Assessments | Licenza delle banche quiz da verificare |
| Copilota durante il colloquio vero | Final Round, AIApply | **Sconsigliato** (etica, esclusione) |

## F. Offerta, contratto e soldi
| Voce | Cosa porta | Note |
|---|---|---|
| **Revisione del contratto/lettera d'offerta** | Periodo di prova, non concorrenza, preavviso, superminimo assorbibile, livello CCNL vs mansioni, domande da fare | Regole locali + AI pseudonimizzata; «non è consulenza legale» |
| **Forchetta di stipendio di mercato** | Mediana e p25–p75 per ruolo e zona dalle RAL degli annunci raccolti + Eurostat SES 2022 ✔ | Mostrare l'ampiezza del campione e la data |
| **Offerta contro NASpI residua** | «Conviene accettare?» con i parametri NASpI 2026 | Parametri da verificare su INPS prima del codice |
| **Incentivi che il candidato può citare** | 20% NASpI residua al datore, Bonus Giovani/Donne/ZES 2026 | Regole sui dati facoltativi del profilo; argomento in lettera e colloquio |
| Valore dell'offerta negli anni (scatti, welfare) | Levels.fyi | Estende il confronto offerte |
| **Salute dell'azienda** | Tavoli di crisi MIMIT, cassa integrazione, notizie di licenziamenti | Ricerca web + regole, AI solo per il riassunto |
| Scadenza del CCNL dell'annuncio (open data CNEL settimanale ✔) | Il CCNL è in rinnovo? | Arricchisce `jobs/ccnl.py` |
| Dati azienda da P.IVA (OpenAPI.it) | ATECO, sede, fatturato | A pagamento oltre poche chiamate: facoltativo |

## G. Carriera, profilo e costanza
| Voce | Cosa porta | Note |
|---|---|---|
| Profilo dall'archivio di LinkedIn (ZIP) | Profilo pronto in un minuto | File dell'utente, nessun ToS violato |
| Revisione del profilo LinkedIn (testo incollato) | Titolo, «Informazioni», competenze per i ruoli cercati | AI |
| Ruoli vicini e cambio di carriera (ESCO) | Ruoli affini, competenze in comune, lacune → corsi | ESCO oggi solo per i sinonimi |
| Obiettivi settimanali | Ritmo e prova di ricerca attiva per la NASpI | Senza AI |
| Richiesta di segnalazione (chi conosco nell'azienda + messaggio) | Jobright, Teal | Da verificare con contatti e collegamenti |
| Rubrica come CRM (forza del legame, ogni quanto risentirsi) | Careerflow | Estende i promemoria dei contatti |
| Analisi di rifiuti e silenzi + diario dell'umore | Steady | Solo in locale |
| Registro delle referenze | Notion | Dati di terzi |
| Mappa di annunci e aziende per tempo di tragitto | Huntr | Leaflet 1.9.4 copiato in `frontend/src/vendor/leaflet/` (BSD-2, T16) |
| Ricerca a parole libere → filtri | LinkedIn AI | Da verificare con l'assistente |
| Rapporto per mentore o operatore del CPI | Huntr Advisor | Estende il Registro |
| Avviso subito sugli annunci molto affini | LinkedIn, Jobright | Con ntfy o email |
| CV come pagina web con QR | Kickresume | QR con OpenCV già presente ✔ |
| Voto «quanto mi interessa» | Teal | Da verificare |

## H. Servizi pubblici e avvisi normativi (Italia)
| Voce | Cosa porta | Accesso |
|---|---|---|
| SIISL e Fascicolo elettronico del lavoratore | Dal 1/12/2026 le offerte agevolate passano da SIISL: link e promemoria | Solo sito con SPID |
| Portale politiche attive, ClicLavoro | Link guidati dagli obblighi | Solo sito |
| Dimissioni per fatti concludenti (codice FC: NASpI persa) | Avviso negli obblighi | Regole |
| Collocamento mirato L. 68/99 | Campo facoltativo, annunci e concorsi riservati in evidenza | Regole; mai al cloud |
| GOL, Garanzia Giovani, assegno formazione, ITS Academy | Promemoria per regione ed età, link ai cataloghi | Siti/PDF regionali |
| Excelsior Unioncamere | Professioni richieste nella provincia | Cruscotto |
| ISTAT CP2021 + raccordo ISCO ✔, ATECO 2025 ✔ | Ponte tra mansione, azienda e CCNL | xlsx statici |
| Europass (CV, credenziali EDC) | Import/export del CV europeo | Formato verificato in T13 (sotto) |
| Atlante del Lavoro (INAPP) | Qualificazioni certificabili | Solo consultazione |

## I. Backup e dati
| Voce | Note |
|---|---|
| Backup cifrato su WebDAV/Nextcloud, S3 (R2/B2 gratis fino a 10 GB), OneDrive, Dropbox | httpx + `cryptography` già presenti; chiave mai insieme al backup |
| Esportazione verso Notion, Trello, Google Sheets | Consenso esplicito per ogni export (dati negli USA) |
| Syncthing per le copie di backup tra PC | Programma esterno |
| Gestione credenziali di Windows per le chiavi API | ctypes |

## J. Strumenti per sviluppare (solo sviluppo, fuori dal prodotto)
| Voce | Cosa migliora | Note |
|---|---|---|
| Regole Ruff `S` (bandit) e `ASYNC` | Sicurezza a costo zero | Oggi non selezionate |
| Plugin `pyright-lsp` e `typescript-lsp` | Errori di tipo subito, meno letture e grep (token) | Marketplace ufficiale |
| Hypothesis + Schemathesis | Test a proprietà («nessun campo obbligatorio», `pseudonymize`) e fuzz dell'API | MPL-2.0 / MIT |
| import-linter | Fa rispettare «non si importano gli interni di un altro modulo» | BSD |
| `toMatchAriaSnapshot`, `toHaveScreenshot`, @axe-core/playwright | Regressione visiva e accessibilità negli E2E | Playwright già presente |
| Plugin `session-report`, hook Ruff PostToolUse | Misurano e riducono i giri sprecati | — |
| `uv audit` / osv-scanner | Vulnerabilità di `uv.lock` e `bun.lock` | — |
| pytest-testmon, mutmut 3, knip, scalene | Test solo dei file toccati, mutazioni, codice morto, profilo | Supporto 3.14 da verificare |
| Context7 | Documentazione aggiornata delle librerie | Servizio remoto |

## Eccezioni che servirebbero
- Spec principale §16: bot Telegram e calendari online sono fuori ambito.
- Dipendenze: faster-whisper, Kokoro/onnxruntime, rizzo-pii/GLiNER2/mDeBERTa (torch), pyHanko. Alternative senza dipendenze
  indicate sopra (programmi esterni via HTTP o PowerShell).

## Limiti della ricerca
Prezzi dei prodotti e importi 2026 (IRPEF, NASpI, bonus) vengono da fonti secondarie: vanno verificati su fonti ufficiali
prima di scriverli nel codice. Non coperti per fine del budget di ricerca: JazzHR/Jobvite/Taleo, InfoJobs API, feed di
università e ASL, formato Europass.

## T13: archivio LinkedIn ed Europass (verificato il 03/12/2026)
Codice in `backend/searchjob/profiles/imports/`; nessuna dipendenza nuova (stdlib `csv`, `zipfile`, `xml.etree`; `pypdf` già
presente per l'XML dentro il PDF).
- **Export Europass:** adattato da firedigger/linkedin-resume-parser `linkedin_resume_parser/europass.py` (Unlicense),
  corretto secondo J0ker98/europass-cv `docs/format.md` e `codifications.md` (CC-BY-4.0, verificati sull'importatore di
  europass.europa.eu): `Communication` con `CountryDialing` obbligatorio, date con la loro precisione, testo HTML
  escapato, competenze senza doppioni, `SectionsOrder` (senza, l'editor nasconde le sezioni), certificazioni come
  `Others` (gli elementi `Certification` l'editor li ignora).
- **Import Europass:** formato «Candidate» dal 2020 (XML, anche `attachment.xml` dentro il PDF dell'editor) da J0ker98 e
  Raskolny/europass-cv `research/europass-candidate-format.md` (MIT); vecchio v3 «SkillsPassport» XML/JSON solo come
  formato dagli esempi di europass/ewa-cedefop (codice AGPL/EUPL: non copiato). Il formato attuale non ha JSON.
- **XML sicuro senza dipendenze:** rifiuto di DTD ed entità adattato da defusedxml `expatreader.py` (PSF-2.0):
  gestori di expat che rifiutano, in qualunque codifica.
- **Archivio LinkedIn:** intestazioni dei CSV da export pubblicati in cgdops/project-clearspace e remixed2/linkedin-zip-parser
  (MIT). Si leggono solo Profile, Positions, Education, Skills, Languages, Certifications, Email Addresses e PhoneNumbers:
  mai collegamenti, messaggi o altri dati di terzi.
- **Credenziali EDC:** JSON-LD del modello ELM 3 (`http://data.europa.eu/snb/model/context/edc-ap`), verificato su
  dc4eu/educational-pilot `euhed-unsigned.json`; chiavi con prefisso e testi per lingua. Le vecchie EDC in XML firmato
  non si leggono.
