# Ricerca riuso — Fase 7 (errori, chiavi, obblighi, offerte, tragitto, bacheca, corsi)

Verifiche del 2026-11-09, fatte da 3 ricerche parallele su PyPI, npm, GitHub, siti ufficiali e chiamate curl
reali. Collega le 7 specifiche approvate (`docs/superpowers/specs/2026-11-09-*`) ai pezzi da riusare.

Regole:
- **Licenze permissive** (MIT, BSD, Apache, ISC): si copia il file in `third_party/` e nel file di
  destinazione si scrive `# Adattato da <progetto>/<percorso>`.
- **GPL, AGPL, Commons Clause:** solo idee, mai codice.
- **Valori normativi:** solo da fonti ufficiali (normattiva, GU, INPS, Ministero). I siti divulgativi
  servono solo da indizio; i valori **incerti** vanno nello YAML con `incerto: true`.

## Dipendenze nuove
| Pacchetto | Licenza | Versione | Per cosa |
|---|---|---|---|
| `@dnd-kit/core` | MIT | 6.3.1 (React ≥16.8, va con React 19), ~14 KB gzip | Bacheca: trascinamento, `KeyboardSensor`, `announcements` |
| `@dnd-kit/utilities` | MIT | 3.2.2 | `CSS.Translate` della scheda trascinata |

Il backend non ha dipendenze nuove: `httpx`, `respx`, `rapidfuzz` e `xlsxwriter` ci sono già.
`@dnd-kit/sortable` serve solo se un giorno si vuole l'ordine dentro la colonna.

## Già nel repo (riuso interno)
| Pezzo | File | Per cosa |
|---|---|---|
| Pattern di prompt injection | `privacy/sanitize.py` (`_INSTRUCTIONS`) | protezioni della regola del Correttore |
| Regex di email e telefono | `privacy/recognizers.py` | rifiuto di regole con email o telefono |
| Adattatori delle fonti | `jobs/sources/*`, `companies/finders/places.py`, `jobs/websearch.py` | verifica delle chiavi delle fonti |
| Ricerca web con `never_read` e `host()` | `companies/finders/websearch.py` | corsi gratuiti |
| PDF da HTML (Playwright) | `cv/render.py:85` `html_to_pdf()`, test con `pdf_has_text()` | registro delle attività in PDF: esporlo nell'interfaccia di `cv` o spostarlo in `core` |
| CSV per Excel italiano | `jobs/export.py:47` (`;`, CRLF) | registro in CSV |
| Date in italiano | `mail/replies.py:72` `_dates()`, `profiles/dates.py` `parse_it_date` | scadenze delle iscrizioni ai corsi: spostarle in `core` e aggiungere «entro il», «scadenza», «iscrizioni fino al» |
| Promemoria a 90 giorni | `applications/sfl.py` (avviso al giorno 83) | obblighi ADI ogni 90 giorni |
| YAML con fonte | `jobs/data/minimi.yaml` (`fonte`), `docs/riuso/dati/fisco_2026_bozza.yaml` («verificata il») | `jobs/data/obblighi.yaml`, welfare |
| Netto e minimi | `salary.py`, `fisco_2026_bozza.yaml`, `jobs/ccnl.py` | confronto offerte; il welfare si aggiunge come voci esenti mensili |
| Comuni con coordinate | `data-static/comuni.json` (7.859 comuni, lat/lon, codice catastale `cc` univoco, **niente ISTAT**) | tragitto: chiave della cache = coppia di `cc` |

## Da copiare e adattare
| Progetto | Licenza | File | Per cosa |
|---|---|---|---|
| sst/models.dev | MIT | `https://models.dev/api.json` (dati) | fonte principale di `catalog/models.yaml`: `modalities.input`, `tool_call`, `reasoning`, `limit.context`, `cost.input/output`. Script `scripts/update_models.py` con copia offline filtrata (~350 KB) |
| BerriAI/litellm | MIT | `model_prices_and_context_window.json` (solo dati, non il pacchetto) | `supports_web_search`, `supports_pdf_input`, `deprecation_date` |
| gitleaks / trufflehog | MIT / AGPL (solo pattern) | regole dei prefissi | riconoscimento della chiave, in quest'ordine: `sk-ant-api03-`/`sk-ant-admin01-` → `sk-or-v1-[0-9a-f]{64}` → OpenAI `sk-(proj\|svcacct\|admin)-…T3BlbkFJ…` o legacy `sk-`; `AIza[\w-]{35}`; `tvly-`; Adzuna key `[a-z0-9]{32}` con app_id `[a-z0-9]{8}` |
| praw-dev/prawcore | BSD-2 | `rate_limit.py` | intestazioni `x-ratelimit-*` di Reddit |
| protectai/rebuff | Apache-2.0 | `detect_pi_heuristics.py` (solo l'elenco) | frasi di injection, tradotte in italiano dentro `_INSTRUCTIONS` |
| deadbits/vigil | Apache-2.0 | `instruction_bypass.yar` (solo l'elenco) | come sopra |
| Georgegriff/react-dnd-kit-tailwind-shadcn-ui | MIT | `KanbanBoard.tsx` (annunci, `DragOverlay`), `multipleContainersKeyboardPreset.ts` (frecce tra colonne), `BoardColumn.tsx`, `TaskCard.tsx` | base accessibile della Bacheca; annunci tradotti |
| Kibo UI kanban | MIT | `https://www.kibo-ui.com/r/kanban.json` → `index.tsx` | struttura shadcn compatta (`Card` + `ScrollArea`); togliere `tunnel-rat` e usare `createPortal` |
| career-ops (in `third_party/`) | MIT | `modes/oferta.md`, blocchi C «Level and Strategy» e D «Comp and Demand» | regole della skill `trattativa`: contro-proposta, revisione a 6 mesi |

## Verifiche dei servizi (cambiano il piano)

### Verifica delle chiavi
- **Elenco modelli, gratuito:**
  - Anthropic e OpenAI: `GET /v1/models`;
  - Gemini: `v1/models` con `x-goog-api-key`;
  - Ollama: `/api/tags` e `/api/show` (capabilities);
  - LM Studio: `/api/v0/models`;
  - OpenRouter: `GET /api/v1/models`.

  La «richiesta minima» della spec serve solo a leggere le intestazioni dei limiti.
- **Intestazioni dei limiti:**
  - Anthropic: `anthropic-ratelimit-*`, azzeramento in RFC 3339;
  - OpenAI: `x-ratelimit-*`, azzeramento come durata (`6m0s`).
- **Credito:**
  - OpenRouter: `GET /api/v1/key` → `limit_remaining`, `usage_*`, `is_free_tier`;
  - Tavily: `GET /usage` → `key.usage/limit`, `account.plan_*`. Se la chiamata consumi crediti non è verificato:
    va escluso dal controllo giornaliero finché non lo si verifica.

### Tragitto (chiamate reali Milano→Bergamo)
- `router.project-osrm.org` **ignora il profilo**: bici e a piedi danno il percorso in auto. Va usato solo
  per l'auto, o non usato affatto.
- **FOSSGIS** (`routing.openstreetmap.de`, OSRM 5.27.1) ha tre profili veri. Cambia solo il prefisso, il
  segmento resta `driving`:
  - `/routed-car/route/v1/driving/{lon,lat;lon,lat}?overview=false` → 53,9 km, 48 min;
  - `/routed-bike/…` → 61,2 km, 212 min;
  - `/routed-foot/…` → 52,6 km, 704 min.

  Si leggono `routes[0].distance` (metri) e `routes[0].duration` (secondi).
- **In blocco:** `/table/v1/driving/{coords}?sources=0&annotations=duration,distance` calcola 1 origine verso N
  destinazioni in una sola richiesta. Il limite di destinazioni per chiamata non è verificato: si usano blocchi
  da 50.
- **Policy FOSSGIS:**
  - al massimo 1 richiesta al secondo, niente uso pesante;
  - User-Agent valido;
  - attribuzione «© OpenStreetMap» con il link «fix the map»;
  - nessuna garanzia di servizio.

  Le condizioni complete (fossgis.de, in tedesco) vanno lette a mano prima del rilascio.
- **Mezzi pubblici:** Valhalla FOSSGIS `multimodal` dà errore (non ha GTFS), quindi resta la stima della spec.
- **Comuni:** i dati sono del 2018–2020, quindi i comuni nati da fusioni recenti → «Comune sconosciuto».

## Dati ufficiali

### Obblighi NASpI e ADI (`jobs/data/obblighi.yaml`)
| Obbligo | Termine | Da quando | Fonte | Stato |
|---|---|---|---|---|
| NASpI: DID | subito | domanda NASpI (vale come DID) | D.Lgs 150/2015 art. 21 c. 1 | certo |
| NASpI: contatto con il CPI per il Patto di servizio | 15 gg | domanda | art. 21 c. 2 | certo |
| NASpI: convocazione del CPI se manca il Patto | 90 gg | domanda | DM 174/2024 (testo non letto) | **incerto** |
| NASpI: SIISL, CV e PAD | 15 gg | inizio della prestazione | INPS mess. 4011 del 28/11/2024; DL 60/2024 artt. 25-26 | termine certo, sanzione **incerta** |
| NASpI: assenza alla convocazione | 1ª −¼ mensilità, 2ª −1 mensilità, 3ª decadenza; formazione −1 mensilità, poi decadenza | ogni assenza | art. 21 c. 7 | certo |
| NASpI: GOL | prese in carico fino al 31/08/2026 | – | solo fonti regionali | **incerto** |
| ADI: PAD del nucleo | condizione per il pagamento | domanda | lavoro.gov.it ADI/SIISL | certo |
| ADI: PAD individuale (PADI) | 30 gg | dichiarazione di «attivabile» | lavoro.gov.it «tempistiche-obblighi-sanzioni» | certo (sito del Ministero) |
| ADI: firma del Patto di servizio | 60 gg | avvio al CPI | DL 48/2023 art. 4 c. 5 | certo |
| ADI: aggiornamento al CPI | ogni 90 gg | firma o aggiornamento | art. 4 c. 5 (senza: sospensione; assenza: decadenza) | certo |
| ADI: primo incontro con i servizi sociali | 120 gg | firma del PAD | art. 4 c. 4; INPS mess. 2132/2024 | certo |
| ADI: conferma per PaIS o non attivabili | ogni 90 gg | incontro precedente | art. 4 c. 4 | certo |
| ADI: rinnovo | 18 mesi + rinnovi di 12; niente mese di stop dall'1/1/2026; 1ª mensilità del rinnovo al 50% | – | L. 199/2025 art. 1 c. 158; notizia INPS 2026.03 | certo (n. del messaggio INPS **incerto**) |
| ADI: variazioni / nuova DSU | 15 gg / 1 mese | evento | «tempistiche» | certo |

Il dubbio della spec, 30 o 60 giorni, si scioglie così: sono due obblighi diversi. Il PADI va firmato su SIISL
entro 30 giorni, il Patto di servizio al CPI entro 60.

**Registro:** non esiste un modello ufficiale.
- Colonne: data, tipo, azienda/ente, canale, esito, link/prova.
- In testa al registro: «Formato non ufficiale».

### Corsi gratuiti
Nessun catalogo nazionale ha un'API: esistono solo elenchi di **enti accreditati** in CSV, che servono a dare un
punteggio ai risultati della ricerca web. Il nome dell'ente si confronta con `rapidfuzz`.

| Fonte | Formato | Licenza |
|---|---|---|
| dati.gov.it, ricerca CKAN `package_search?q=organismi formativi accreditati` | JSON | varie |
| Piemonte (sedi della formazione, operatori al lavoro), Puglia, Lazio (S.AC.), Umbria, Basilicata, Calabria, Marche, Sicilia | CSV | CC BY |
| Comune di Milano | CSV/JSON | CC BY / CC0 |
| Lombardia | solo PDF | – |

- **Domini preferiti:** `*.gov.it`, `regione.*.it`, `siisl.lavoro.gov.it`.
- **Emilia-Romagna e Toscana:** nessun open data.
- Gli elenchi si scaricano con uno script e non si mettono nel repo.

### Confronto offerte
| Dato | Fonte | Note |
|---|---|---|
| Prezzo medio del carburante (predefinito) | MASE settimanale `sisen.mase.gov.it/dgsaie/api/v1/weekly-prices/report/export?format=CSV&lang=it` | ISO-8859-1, separatore `,`, numeri «2.000,59» in **€ per 1000 litri**. Il 2026-11-02: benzina 2,001, gasolio 2,238, GPL 0,790 €/l; metano 1,880 €/kg. Licenza non dichiarata: lo scarica uno script, non va nel repo |
| Prezzi per impianto | MIMIT `prezzo_alle_8.csv` (IODL 2.0) | non raggiungibile dal proxy; non serve per la spec |
| Buoni pasto | TUIR art. 51 c. 2 lett. c, mod. L. 199/2025 | elettronici fino a 10 €/giorno dal 2026, cartacei 4 €. **Verificare in GU** |
| Fringe benefit | TUIR art. 51 c. 3 + L. 207/2024 c. 390 | 2025–2027: 1.000 €, 2.000 € con figli a carico. **Verificare in GU** |
| Auto aziendale | L. 207/2024 c. 48 + tabelle ACI in GU | 50% del costo ACI × 15.000 km (elettriche 10%, plug-in 20%) |

## Solo idee
- job-ops `InProgressBoardPage.tsx` (AGPL-3.0 + Commons Clause): colonna compressa salvata in `localStorage`;
  aggiornamento ottimistico con ritorno indietro se l'API fallisce.
- Dice UI kanban (MIT, ma richiede `@base-ui/react`): solo i testi di `screenReaderInstructions` e
  `announcements`.
- ez-job-compare (MIT): evidenzia il valore migliore in ogni riga del confronto.

## Da non usare
- **Pacchetti e librerie:**
  - litellm, llm-guard, rebuff, dspy e tokencost come pacchetti;
  - detect-secrets come dipendenza; il codice di trufflehog;
  - `routingpy`, `osrm-py`, `osrm` (vecchi o inutili per una sola chiamata HTTP);
  - `@dnd-kit/react` 0.5 (non ancora alla 1.0), `@hello-pangea/dnd`, `pragmatic-drag-and-drop`, `tunnel-rat`;
  - `dateparser` (non installato, porta 4 dipendenze), `fpdf2`, `reportlab`, `weasyprint`;
  - Odoo `l10n_it_busta_paga`.
- **Servizi:**
  - `router.project-osrm.org` per bici e a piedi;
  - OpenRouteService e GraphHopper (chiedono una chiave);
  - Valhalla `multimodal`.
- **Fonti di dati:**
  - Puglia «Vetrina dei corsi» (corsi a pagamento);
  - Lazio «Offerta formativa» (ferma al 2021) e corsi FSE già finanziati;
  - Atlante INAPP;
  - API SIISL (riservate alle agenzie);
  - domini ANPAL;
  - siti divulgativi usati come `fonte`.

## Rischi da riportare nel piano
- **Tavily `/usage`:** se costa crediti, va escluso dal controllo giornaliero.
- **FOSSGIS:** può essere irraggiungibile. Con cache e 1 richiesta/s il tragitto mostra «non disponibile», mai
  un numero inventato.
- **Valori incerti dello YAML:** etichetta «da verificare con il CPI» nell'interfaccia.
- **Buoni pasto e fringe benefit:** valori da confermare in GU prima di fissarli nello YAML.
