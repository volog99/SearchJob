# Riuso online — area «fonti di annunci, raccolta e qualità dei dati» (04/12/2026)

Ricerca in sola lettura. Esclusi i pezzi già presenti in `docs/riuso/` (JobSpy, JobRadar, career-ops, ats-scrapers 0.3
come codice, EURES, Adzuna/Jooble, JSON-LD + sitemap, SIISL, InRecruiting, ESCO, CP2021↔ISCO, CNEL, Eurostat SES,
OSRM/FOSSGIS, Overpass, Valhalla, ghost-post, EMSCAD, Datapizza, Crawl4AI, Scrapling, Crawlee, NuExtract3,
webappanalyzer, ddgs/Tavily/Brave). ✔ = provato con una richiesta reale oggi.

Classi: **dip** = dipendenza · **copia** = copiare con licenza · **idea** = riscritto da noi · **esterno** =
programma/servizio esterno · **no** = da non usare. GPL/AGPL: nessuno dei pezzi consigliati lo è.

## 1. Fonti e ATS

| Pezzo | Licenza / stato | Cosa riusare concretamente | Modulo | Classe | Voto |
|---|---|---|---|---|---|
| **Dataset stapply** ([manifest](https://storage.stapply.ai/jobs/v1/manifest.json)) prodotto da [ats-scrapers](https://github.com/kalil0321/ats-scrapers) | dati **CC0 1.0**, codice MIT; 0.4.0, push 04/12/2026; snapshot giornaliero ✔ | 95 ATS, 6 M annunci con `country_iso`, `lat/lon`, `salary_min`; file per ATS (`<ats>/jobs.csv`, `<ats>/companies.csv`). ✔ SuccessFactors: 4.754 annunci IT di **226 aziende** (ACEA, ATM Milano, Alfasigma…). Uso: uno script una tantum (`scripts/`) che scorre i CSV e produce il catalogo «aziende italiane per ATS e slug» per l'elenco fonti (E1). Gli annunci poi si leggono dagli ATS, non dal dataset | `jobs/sources`, `catalog` | idea + dati (CC0) | **alto** |
| ↳ limite onesto | — | File grandi: SuccessFactors 1,7 GB, Oracle 1,4 GB, Workday 6,4 GB. Da scaricare in streaming una volta al mese, filtrando le righe IT; niente parquet (servirebbe pyarrow) | — | — | — |
| **SuccessFactors RMK `/sitemal.xml`** | servizio pubblico; robots vieta solo `/services/` ✔ | ✔ `jobs.lavazza.com/sitemal.xml`: RSS completo con `g:id`, `g:expiration_date`, `g:job_function`, `g:location`, descrizione. Meglio di `tile-search-results` (senza data). Impronta: `rmkcdn.successfactors.com` nell'HTML ✔ (oggi assente in `ats/detect.py`). Ripiego: `career-ops/providers/successfactors.mjs` (già in `third_party/`, MIT: tile-search + JSON «CSB») | `jobs/sources/ats/successfactors.py`, `detect.py` | copia (MIT) + idea | **alto** |
| **Oracle Recruiting Cloud (CX)** | endpoint pubblico senza autenticazione ✔ | `GET https://<host>.oraclecloud.com/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true&expand=requisitionList&finder=findReqs;siteNumber=CX_n,keyword=…,limit=25` ✔ (titolo, sede, `PostedDate`). Impronta `/hcmUI/CandidateExperience/`; host già riconosciuto da `career-ops/ats-vendor.mjs` ma senza provider. Aziende IT: dal dataset stapply (`oracle`) | `jobs/sources/ats/oracle.py` | idea | medio |
| Eightfold (`/api/pcsx/search`), Avature, iCIMS, Taleo, Phenom, Talentsoft | non documentati; presenti nel dataset stapply | Solo se il catalogo mostra aziende italiane rilevanti. Non verificati da me | `ats/` | idea | basso |
| **Indice CDX di Common Crawl** (`index.commoncrawl.org`) | dati pubblici, termini d'uso CC; indice 2026-47 ✔ | Scoperta dei tenant ATS senza motore di ricerca: `?url=intervieweb.it&matchType=domain&output=json&fl=url` ✔ ha dato 18 tenant InRecruiting (Alpitour, Eataly, Ferroli, Gruppo MOL, Milano Cortina 2026…). Vale per gli ATS italiani assenti dal dataset stapply (InRecruiting, Altamira, Factorial). ~40 righe httpx, ritmo lento | `jobs/sources/ats/detect.py`, scoperta fonti | idea | **medio-alto** |
| **Adzuna `/jobs/it/histogram`** e `/history` | API già in uso (chiave dell'utente) | Distribuzione delle RAL negli annunci per `what` + `location0/1` → forchetta di mercato senza raccogliere annunci. Il supporto di `it` va provato con la chiave | `jobs/sources/adzuna.py`, `offers` | idea | medio |
| Bundesagentur Jobsuche (DE) | API pubblica non ufficiale ([bundesAPI](https://github.com/bundesAPI/jobsuche-api), push 05/2026) | ✘ Oggi con la chiave pubblica `jobboerse-jobsuche` non risponde in JSON. Gli annunci tedeschi arrivano comunque da EURES | — | no (per ora) | basso |
| RSS di portali italiani, open data regionali | — | **Non esistono** (cercato: CPI, regioni, InfoJobs, Indeed, agenzie). Unico open data trovato: elenco dei CPI della Puglia (CSV, CC0), senza annunci | — | — | — |

## 2. Pendolarismo e geodati

| Pezzo | Licenza / stato | Cosa riusare | Modulo | Classe | Voto |
|---|---|---|---|---|---|
| **[Transitous](https://transitous.org/api/)** (motore [MOTIS 2](https://github.com/motis-project/motis), MIT, push 30/11/2026) | servizio comunitario; [regole](https://transitous.org/api/): progetti open source e non commerciali, `User-Agent` con nome e contatto, link a `transitous.org/sources` + attribuzione OSM, oltre **720 `/plan` al giorno** va concordato | **Mezzi pubblici veri** al posto della stima di `commute/routing.py`. ✔ `GET https://api.transitous.org/api/v5/plan?fromPlace=lat,lon&toPlace=lat,lon&time=…` Milano→Monza: 42 min, M1 + S8. Italia: **83 feed** (Trenitalia, Trenord, ATM, Roma, Cotral, GTT, TPER, ANM, AMAT…). Cache per coppia comune→sede, come per OSRM. Privacy: mandare il centroide del comune o coordinate arrotondate, mai l'indirizzo | `commute/routing.py` (modo «mezzi») | esterno (API) | **alto** |
| MOTIS in locale + [Mobility Database catalogs](https://github.com/MobilityData/mobility-database-catalogs) (Apache-2.0) | MIT; richiede dati OSM + GTFS (GB) | Solo se i limiti di Transitous non bastano | — | esterno | basso |
| Photon (komoot) | Apache-2.0; server pubblico «solo demo», 1 req/s | Non serve: i comuni ISTAT con coordinate ci sono già | — | no | basso |

## 3. Qualità dei dati, doppioni, truffe

| Pezzo | Licenza / stato | Cosa riusare | Modulo | Classe | Voto |
|---|---|---|---|---|---|
| **VIES REST** (Commissione UE) | servizio pubblico gratuito, senza chiave ✔ | `POST https://ec.europa.eu/taxation_customs/vies/rest-api/check-vat-number` `{"countryCode":"IT","vatNumber":"…"}` → `valid`, `name`, `address` ✔. Segnale anti-truffa: P.IVA nell'annuncio non valida o con ragione sociale diversa. Prima il controllo offline della cifra di controllo (algoritmo pubblico, 10 righe). Solo la P.IVA dell'azienda, nessun dato dell'utente | `jobs` (anti-truffa), `companies` | idea | **alto** |
| **Età del dominio** | RDAP via [rdap.org](https://rdap.org) ✔ (gTLD); **.it non ha RDAP** nel bootstrap IANA ✔ | Evento `registration` per .com/.online/…; per .it `whois.nic.it` porta 43 (stdlib `socket`, campo `Created:`). Segnale «sito dell'azienda registrato da meno di 60 giorni» | `jobs` (anti-truffa) | idea | medio |
| **Sfida Eurostat sulla deduplica OJA** ([lezioni](https://cros.ec.europa.eu/book-page/lessons-learned-eurostats-deduplication-challenge)) | documenti pubblici | Due idee per `jobs/dedup.py`: (1) doppioni «semantici» (stesso posto, testo o lingua diversi) con embedding multilingue, che abbiamo già (model2vec); (2) i doppioni come grafo: componenti connesse per la transitività (A=B, B=C ⇒ un gruppo solo). Dato utile: azienda assente nel 25% degli annunci, sede nel 50% | `jobs/dedup.py` | idea | medio |
| Eurostat SES 2022 via API (`earn_ses22_49`) | CC-BY 4.0 ✔ | Già nel repo come idea; verificato: per l'Italia solo ISCO a **1 cifra** (manager, professioni, tecnici…), troppo grossolano da solo | `offers` | idea | basso |
| INPS Osservatorio lavoratori dipendenti | banca dati online 2008–2024; nessun CSV verificato | RAL media per qualifica × settore × provincia; utile come confronto, non come forchetta per mansione | `offers` | idea | basso |
| Stack Overflow Developer Survey 2025 | **ODbL 1.0** (share-alike sul database derivato) | RAL dei profili tech in Italia (filtro `Country`); solo per ruoli informatici, campione piccolo | `offers` | dati | basso |
| JobPricing, Excelsior (Unioncamere), Cedefop Skills-OVATE / WIH OJA | report PDF, cruscotti; nessuna API | Solo statistiche aggregate (domanda per professione e provincia); niente annunci | — | no | basso |
| ESCO ↔ CP2021 | nessuna tabella ufficiale ✔ (la pagina ESCO ha solo O*NET e NACE) | Resta il ponte via ISCO-08 già nel repo; il progetto di mappatura NLP (INAPP) non è scaricabile | `jobs/esco.py` | — | — |
| Dataset di truffe | Kaggle/HF derivati di EMSCAD (es. Internship-Job-Scam) | Niente di nuovo in italiano o recente: le regole italiane restano le nostre | — | no | basso |

## 4. Estrazione robusta

L'area è già coperta (ricetta con selettori registrati, NuExtract3, Scrapling, Crawl4AI). Pezzi nuovi trovati:

| Pezzo | Licenza / stato | Valutazione | Classe | Voto |
|---|---|---|---|---|
| [AutoScraper](https://github.com/alirezamika/autoscraper) | MIT, push 07/2026 | Impara i selettori da **valori d'esempio** (es. titolo già estratto dall'AI) → idea per riparare una ricetta senza nuova chiamata AI. Il codice è vecchio stile; si prende solo l'algoritmo | idea | basso-medio |
| [ReaderLM-v2](https://huggingface.co/jinaai/ReaderLM-v2) (Jina, 1,5B) | **CC-BY-NC-4.0** | HTML→JSON con schema; NuExtract3 (Apache-2.0) fa già lo stesso | no | basso |
| [JobBERT-v3](https://huggingface.co/TechWolf/JobBERT-v3) | MIT, richiede torch | Normalizza titoli, ma **niente italiano** (EN, DE, ES, ZH) | no | basso |
| [Splink](https://github.com/moj-analytical-services/splink) | MIT, attivo | Collegamento probabilistico dei record: eccessivo per migliaia di annunci | no | basso |
| [ojd_daps_skills](https://github.com/nestauk/ojd_daps_skills) (Nesta) | MIT, fermo da 06/2025 | Competenze → ESCO, solo inglese, spaCy | no | basso |

## 5. Ordine consigliato (rapporto beneficio/costo)

1. Transitous per il modo «mezzi» (oggi solo stima): ~1 giorno, 0 dipendenze, cache già esistente.
2. Adattatore SuccessFactors `sitemal.xml` + impronta in `detect.py`: ~0,5–1 giorno; grandi aziende italiane.
3. Catalogo «aziende italiane per ATS» dal dataset stapply (CC0) + CDX di Common Crawl per gli ATS italiani.
4. VIES + cifra di controllo P.IVA + età del dominio nelle regole anti-truffa: ~0,5 giorni.
5. Oracle CX, istogramma Adzuna, doppioni come grafo: dopo, se il catalogo o i dati lo giustificano.

Dipendenze nuove necessarie: **nessuna** (httpx + stdlib). Da chiedere all'utente: l'uso di Transitous (servizio
esterno con regole d'uso, coordinate approssimate inviate) e il download mensile del dataset stapply (GB).
