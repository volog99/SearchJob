# Ricerca riuso — Fase 5 (estensioni)

Verifiche del 2026-11-09, fatte da 4 ricerche parallele su PyPI, npm, siti ufficiali e richieste curl
dirette. Questo documento collega ogni task del piano `docs/superpowers/plans/2026-11-09-fase-5-estensioni.md`
ai pezzi da riusare.

Regole:
- **Licenze permissive** (MIT, BSD, Apache, ISC): si copiano i file in `third_party/` e nel file di
  destinazione si scrive `# Adattato da <progetto>/<percorso>`.
- **GPL e AGPL:** solo idee, mai codice.
- **Nuove dipendenze:** solo dove indicato.

## Dipendenze nuove (backend)
| Pacchetto | Licenza | Versione | Per |
|---|---|---|---|
| `parsel` | BSD-3 | 1.12.1 | motore delle ricette (CSS `::text`/`::attr`, XPath, jmespath per il JSON) — T9, T11 |
| `phonenumbers` | Apache-2.0 | 9.0.43 | telefoni italiani in E.164 — T12, T24 |
| `XlsxWriter` | BSD-2 | 3.3.1 | export xlsx (solo scrittura, nessuna dipendenza) — T15 |
| `simplemma` | MIT | 2.0.0 | lemmi italiani e lingua IT/EN — T20, T22 |
| `flufl.bounce` | Apache-2.0 | 6.0.0 | riconoscimento delle email rimbalzate — T27 |
| `rapidfuzz` | MIT | 3.14.6 | deduplica delle aziende — T24 |
| `dateparser` | BSD-3 | 1.5.0 | date in italiano negli annunci — T2, T16 |
| `trafilatura` (+ `courlan`, `htmldate`) | Apache-2.0 | 2.3.1 | testo principale, ricerca delle pagine «Contatti», data di pubblicazione — T2, T10, T12, T13, T24 |

**Frontend:** `npx shadcn@latest add chart` (Recharts 3, compatibile con React 19) — T35.

**Da non installare:**
- `crawl4ai`: 34 dipendenze;
- `overpy`: fermo a Python 3.9;
- `praw`: per Reddit basta `httpx`;
- `openpyxl`: non serve leggere file Excel;
- spaCy italiano: licenza **non commerciale**;
- `lingua`: 166 MB;
- `Crawlee`: pesante.

## Da copiare e adattare (`third_party/` + «Adattato da»)
| Da | Cosa | Per |
|---|---|---|
| **ats-scrapers** (MIT, 0.3.0) | `resolve.py` (ATS da URL, offline); `scrapers/_slug.py` (slug sicuro contro SSRF); endpoint e mappature di Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Recruitee, Personio, Teamtailor, BambooHR, join, softgarden, **EURES**; `parse_salary_range`. **Esclusi:** `_cloakbrowser`, `_browserbase`, `_throne` (mascherano il browser per evitare blocchi) e `infojobs_es`. | T7 (`api_catalog.yaml`), T8, T11, T4 |
| **crawl4ai** (Apache-2.0, 0.9.5) | `utils.preprocess_html_for_schema`, **tenendo** `href`, `datetime`, `rel`, `itemprop` e tagliando i fratelli ripetuti oltre 3; prompt `JSON_SCHEMA_BUILDER` tradotto in `roles/cacciatore/skills/recipe.md`; ciclo «convalida e un nuovo tentativo» | T10 |
| **Scrapling** (BSD-3, 0.5.1) | `parser.relocate()` e il punteggio di somiglianza; l'impronta dell'elemento salvata in SQLite (tag, attributi, testo, percorso, fratelli) | T9: **riparazione locale del selettore prima di richiamare l'AI** |
| **anansi** (Apache-2.0) | idee: fiducia di ogni selettore (×1,05 a ogni successo, ×0,85 a ogni fallimento, calo nel tempo) e 4 strategie di riparazione | T9 |
| **Crawlee** (Apache-2.0) | idea `RenderingTypePredictor`: durante l'apprendimento si provano lettura statica e browser e si sceglie `render` | T10 |
| **email-scraper** (MIT, 0.6) | indirizzi email offuscati («[at]», «(dot)») | T12 |
| **cleanco** (MIT) | `termdata` con le forme societarie italiane (s.r.l., s.p.a., s.n.c., s.a.s.) | T24 dedup |
| **name-suggestion-index** (BSD-3), **id-tagging-schema** (ISC) | nomi delle catene (esclusione dei franchising); 1.636 tipi di attività OSM con nome italiano | T24 `sectors.yaml` |
| **career-ops** (MIT, già in `third_party/`) | `modes/it/interview/debrief.md`, `plan.md`, `practice.md` (STAR+R già in italiano; **righe 68 e 76 da riscrivere**); `cv-voice.mjs` `BANNED_PHRASES`; `modes/cover.md`, `modes/it/candidarsi.md`, `modes/followup.md` | T21, T23, T26 |
| **growthbook-python** (MIT, 4.0.0) | `gbhash` (FNV-1a) e `chooseVariation` | T30 |
| **django-post-office** (MIT) | modello della coda: stati queued/sent/failed/requeued, `scheduled_time`, `max_retries`, log | T27 |
| **JobSync** (MIT), **Atomic CRM** (MIT) | idee: modello dei dati (azienda, contatto, attività, promemoria), Kanban, dashboard «obiettivi del giorno»; elenchi di aziende su Greenhouse, Lever e Ashby come punto di partenza | T27, T28, T34, T35 |
| **OWASP CSV Injection** | celle che iniziano con `= + - @ \t \r \n` → apostrofo davanti; `;` e `utf-8-sig` per l'Excel italiano | T15 |

**Formule scritte da noi:**
- **Test A/B:** «B batte A» di Evan Miller, con `lgamma` e circa 10 righe.
  - Ciclo `range(alpha_B)`: il gist diffuso perde l'ultimo termine.
  - Test di simmetria: P(A, A) = 0,5.
- **Leggibilità:** indice Gulpease per l'italiano, `89 + (300·frasi − 10·lettere)/parole` — T20.

**Solo idee (GPL/AGPL):**
- stipendio.top (GPL-3, calcolo del netto 2026): usato **per incrociare i risultati dei test** di T5;
- listmonk (AGPL): gestione dei rimbalzi;
- Firecrawl e Skyvern (AGPL);
- OSMPythonTools (GPL-3).

## Verifiche delle fonti (cambiano il piano)
- **inPA:** `sitemap-bandi.xml` funziona (circa 430 KB, con `lastmod`).
  - La pagina del bando è **già completa in HTML**: **niente Playwright**. Etichette fisse: «Area
    geografica», «Numero di posti», «Ente di riferimento», «Data apertura/chiusura candidature».
  - Il **titolo di studio sta nel PDF allegato**: senza PDF il requisito resta «? da verificare».
  - `robots.txt` vieta `/wp-json/`: non si usa.
- **Gazzetta Ufficiale, 4ª serie:** il feed **esiste**, `https://www.gazzettaufficiale.it/rss/S4`.
  - Verificato con curl, ma contiene **solo l'ultimo numero**: va letto almeno ogni martedì e venerdì.
  - Il server a volte chiude la connessione, quindi servono nuovi tentativi.
  - Una seconda ricerca non l'ha trovato: vale la verifica diretta.
- **Agenzie:** lo spec FP va corretto, perché ne coprono di più di quanto previsto.

  | Agenzia | Sitemap | JSON-LD |
  |---|---|---|
  | Randstad | `sitemaps/jobs/it/sitemap-jobdetails-*.xml` | sì |
  | Gi Group | `offerte-sitemap.xml` | sì |
  | **Manpower** | `/sitemap/italy/it-manpower/sitemap_job-offer.xml` (8.000) | **sì, con `baseSalary`**; robots vieta `/it-it`, `/en`, `/candidate` |
  | **Adecco** | `adecco.com/sitemap-jobs-italy-it.xml` (6.425) | **sì, con `baseSalary`** |
  | **Umana** | `jobs-sitemap.xml` (1.212) | sì, ma **JSON con commenti `//`**: serve un parser tollerante |
  | Openjobmetis | — | pagine bloccate da Imperva: **solo avvisi email** |
- **SIISL:** il formato delle email di notifica non è pubblico. Il parser va scritto su un'email reale
  dell'utente, resa anonima come fixture; nel frattempo vale il parser generico.
- **Reddit:** da novembre 2025 le app nuove vanno approvate e ci sono segnalazioni di rifiuti per gli
  script personali (fonti secondarie). **Facoltativo e spento di default.** Limite: 100 richieste al
  minuto.
- **Google Places (New):**
  - Text/Nearby Pro: 5.000 richieste gratis al mese.
  - Se si chiedono telefono o sito scatta Enterprise: 1.000 gratis.
  - **I termini vietano di salvare i contenuti:** si conserva solo il `place_id` e poi si legge il sito
    ufficiale.
  - Serve una carta di credito: va impostato un tetto di quota.
- **Overpass:** `httpx.post` verso `overpass-api.de/api/interpreter`, circa 10.000 richieste al giorno,
  attribuzione «© OpenStreetMap contributors» (ODbL).
- **Algolia:** la chiave di sola ricerca è pensata per stare nel frontend (documentazione ufficiale):
  usarla è legittimo.

## Dati fiscali e normativi (T4, T5, T6, T18, T19)
- **Bozza delle tabelle 2026 già pronta** in `docs/riuso/dati/fisco_2026_bozza.yaml`: IRPEF
  23/33/43%, contributi 9,19% (apprendisti 5,84%), +1% oltre 56.224 €, detrazioni art. 13, trattamento
  integrativo, cuneo 2025+ (somma esentasse e ulteriore detrazione), 21 addizionali regionali, forfettario.
  - **Da verificare in T5:** il secondo scaglione (33% o 35%: le fonti non concordano) sul testo della
    L. 199/2025, e il 9,19% e il 5,84% su una tabella INPS.
- **Addizionali comunali:** il MEF pubblica un CSV ufficiale per ogni anno
  (`…/nuova_addcomirpef/download/download.php?anno=2026`).
  - Circa 900 KB, separatore `;`, virgola decimale, 7.897 comuni, chiave **codice catastale**: per
    collegarlo al codice ISTAT serve l'elenco dei comuni ISTAT, che ha anche il catastale.
  - «0\*» vuol dire che la delibera dell'anno manca: si usa l'anno precedente.
  - Licenza non dichiarata: **si scarica con uno script** (`scripts/fisco_download.py`, come per ESCO) e
    non si mette nel repository.
  - Così **il netto copre tutti i comuni**, non solo i capoluoghi (rivedere il Ruling del piano).
- **D.Lgs. 96/2026** (GU n. 125 del 01/06/2026, in vigore dal 07/06/2026):
  - art. 5 c. 1: la retribuzione o la fascia va indicata **negli avvisi e nei bandi**, quindi
    «Retribuzione non indicata» segnala un'informazione dovuta che manca;
  - art. 5 c. 2: è vietato chiedere la retribuzione attuale o passata, anche in modo indiretto e anche da
    chi seleziona per conto dell'azienda;
  - esclusi il lavoro domestico e quello intermittente.
  - **Da verificare:** il testo dell'articolo in GU o su normattiva.
- **CNEL:** l'elenco dei contratti è un **XLSX**, non un CSV (`documento-riepilogativo-testi-depositati.xlsx`,
  aggiornato al 30/09/2026, 1.649 codici).
  - Il foglio delle confluenze e le colonne «CGIL CISL UIL» aiutano a riconoscere i contratti «pirata».
  - Licenza «Open Data v2.0» da verificare.
  - Codici utili: C011, C018, H011, H012, H052, H05Y, I100, K511, K512, K411.
- **Minimi:** non esiste un dataset aperto. Le tabelle ministeriali 2025–2026 coprono metalmeccanici
  (DD 94/2026), pulizie (DD 25/2026), call center (DD 16/2026) e logistica (DD 135/2025). Per terziario,
  turismo e telecomunicazioni servono le tabelle dei CCNL. I minimi per livello si ricavano a mano dai PDF.
- **Truffe:**
  - Polizia Postale («task scam»: esordio «Salve, posso parlarle un attimo?», prefisso estero, wallet in
    criptovalute; falso reparto HR di TikTok);
  - INPS vademecum (indirizzi solo `*.inps.it`, niente link negli SMS dal 2025, mai dati bancari o
    documenti via email);
  - domini ufficiali: `inps.it`, `lavoro.gov.it`, `siisl.lavoro.gov.it`, `cliclavoro.gov.it`; ANPAL è
    stata soppressa nel 2024.
- **SFL:** la conferma ogni 90 giorni è confermata (DL 48/2023 art. 12), con un promemoria al giorno 83.
  Importo di 500 € al mese per 12 mesi, prorogabili di altri 12 con un corso.
- **L. 68/99:**
  - «art. 1» o «art. 18» contano solo se a meno di circa 40 caratteri c'è «68/99» o «categorie protette»;
  - falsi positivi: art. 18 dello Statuto (L. 300/70), art. 18 del D.Lgs. 81/08, GDPR, L. 903/77;
  - «aperta anche a categorie protette» è `generic`, non riservata.

## Rischi da riportare negli spec
1. Reddit potrebbe non approvare l'app: la reputazione deve funzionare anche senza (ricerca web e forum).
2. Google Places: niente salvataggio dei dati delle aziende, solo il `place_id`.
3. Openjobmetis resta coperta dagli avvisi email.
4. Le tabelle fiscali e i minimi cambiano ogni anno: va aggiornato ogni anno il YAML, con fonte e data.
