# Riuso — area applicazione, interfaccia, privacy e infrastruttura (04/12/2026)

Ricerca in sola lettura. Licenze e attività verificate con l'API di GitHub (`gh api repos/...`) il 04/12/2026, salvo dove
è scritto «da verificare». Prima ho controllato cosa SearchJob ha già (codice e `docs/riuso/`), per non riproporlo.
Modo d'uso: **dip.** = dipendenza (eccezione da chiedere) · **copia** (licenza da annotare) · **idea** · **esterno**
(programma a parte) · **no** = da non usare. Voto: alto / medio / basso.

## Già presente in SearchJob (non serve cercarlo fuori)
- Kanban candidature (`components/Applications/Board.tsx`, dnd-kit), calendario obblighi, mappa Leaflet 1.9.4 copiata,
  rubrica con «risentirsi ogni N settimane» (`contacts/crm.py`), notifiche in app, export `.ics`.
- Privacy: CF con checksum, P.IVA, IBAN, telefono, email, indirizzi, nomi con etichetta; **le regex italiane di Presidio
  (patente, passaporto, CIE) sono già copiate** in `privacy/recognizers.py` (confronto fatto con
  `it_driver_license_recognizer.py`). Documenti cifrati, cassaforte, chiave protetta con DPAPI via ctypes
  (`core/keyguard.py`), backup cifrato con `sqlite3.backup` (`core/backup.py`, `maintenance/`).
  → `keyring`, `age`/`pyrage`, SQLCipher **non aggiungono nulla**.
- Aggiornamento con un clic via git (`updates`, `aggiorna.ps1` con ripristino), avvio da `.bat` + `uv`.
- Costi AI: storico `AiCall`, `priced_cost` con cache Anthropic, `usage` letto anche dai server OpenAI-compatibili
  (Ollama compreso). LiteLLM, tokencost, RouteLLM già valutati e scartati come pacchetti (`docs/riuso/2026-11-09/10/12`).
- Server MCP proprio (`api/mcp_server`) e client MCP (`connectors/`); lettura IMAP in sola lettura (`imap-tools`).

## 1. Tracker di candidature e interfaccia
| Pezzo | Licenza · stato | Cosa riusare | Modulo | Uso | Voto |
|---|---|---|---|---|---|
| [Gsync/jobsync](https://github.com/Gsync/jobsync) | MIT · 1,57k★, push 04/12/2026, rilascio v1.2.2 (29/11/2026) | Modello dati di attività con tempo speso e timeline della candidatura (`prisma/schema.prisma`), «watchlist» aziende, banca domande; assistente con strumenti stretti; endpoint MCP `/api/mcp`. Stack Next.js + Prisma + Postgres: nessun codice portabile 1:1 | applications, companies, dashboard | idea (copia di singoli schemi se serve) | medio |
| [Leaflet.markercluster](https://github.com/Leaflet/Leaflet.markercluster) v2.0.0 | MIT · rilascio 25/11/2026 (primo dal 2021) | Raggruppamento dei punti sulla mappa: ora modulo ES con tipi TS, funziona con **Leaflet 1.9**, 2× più veloce, cluster accessibili da tastiera. Si copia in `frontend/src/vendor/` come Leaflet | jobmap | copia (stessa via di Leaflet; chiedere l'eccezione) | medio (alto se la mappa supera ~200 punti) |
| [schedule-x](https://github.com/schedule-x/schedule-x) | MIT · 2,6k★, push 04/12/2026 | Vista calendario settimana/mese per colloqui, scadenze e solleciti | applications, obligations | idea (il calendario obblighi è già fatto a mano; libreria grande) | basso |
| Fieldwork (fieldwork-app/fieldwork) | Apache-2.0 per GitHub (Product Hunt dice MIT) · 0★ | «Coda azioni del giorno» e schede di valutazione | dashboard | idea (SearchJob ha già «Da fare oggi») | basso |
| Reqcore | AGPL-3.0 · per selezionatori | — | — | no (lato azienda) | basso |

## 2. Privacy e pseudonimizzazione
| Pezzo | Licenza · stato | Cosa riusare | Modulo | Uso | Voto |
|---|---|---|---|---|---|
| [Presidio](https://github.com/data-privacy-stack/presidio) (ora org `data-privacy-stack`) | MIT · 12,2k★, rilascio 2.2.366 (27/10/2026) | Regex italiane **già copiate**. Restano utili: le **parole di contesto** dei riconoscitori (`context=[...]` in `country_specific/italy/*.py`) per alzare la confidenza e i **dataset di prova** di [presidio-research](https://github.com/data-privacy-stack/presidio-research) (MIT) per misurare richiamo e precisione di `pseudonymize()` | privacy | copia (liste di parole) + idea (banco di prova) | medio |
| [OpenMed PII Italian (ONNX)](https://huggingface.co/OpenMed/OpenMed-PII-Italian-FastClinical-Small-82M-v1-onnx-android) 66M–568M | Apache-2.0 · nessun F1 italiano pubblicato | NER locale per **nomi, cognomi, vie, città senza etichetta** (il punto debole delle regex). Niente etichetta per il CF (lo copre già la regex) | privacy | dip. (`onnxruntime` + tokenizer: eccezione) oppure esterno | medio (da misurare prima) |
| [GLiNER](https://github.com/urchade/GLiNER) / [GLiNER_PII_ITA](https://huggingface.co/DeepMount00/GLiNER_PII_ITA) | Apache-2.0 · push 11/2026 | Stesso scopo, etichette libere; richiede torch | privacy | no come dipendenza (torch già scartato il 12/11) | basso |
| Alternativa senza dipendenze | — | Passare il testo al **modello locale già presente** (provider Ollama/NuExtract) solo per trovare nomi propri non etichettati, prima del cloud | privacy, ai | idea | medio |
| [Faker](https://github.com/joke2k/faker) `it_IT` | MIT · 19,5k★, push 12/2026 | Generare CV e annunci finti per i test di pseudonimizzazione | tests | dip. di sviluppo (chiedere) o idea | basso |

## 3. Assistente, MCP, posta, calendario e notifiche
| Pezzo | Licenza · stato | Cosa riusare | Modulo | Uso | Voto |
|---|---|---|---|---|---|
| **API Notification del browser + service worker** | standard web | Promemoria di colloqui, scadenze e solleciti come notifiche di sistema di Windows; `localhost` è contesto sicuro. Nessuna dipendenza. Limite: browser aperto | notifications, frontend | idea (da fare) | **alto** |
| Toast Windows da PowerShell con WinRT (`[Windows.UI.Notifications.ToastNotificationManager]`) | sistema | Notifica anche a browser chiuso, lanciata dal backend con `powershell.exe`; idea presa da [BurntToast](https://github.com/Windos/BurntToast) (MIT, **archiviato** 09/2026) | notifications | idea (script; da provare su PS 5.1) | medio |
| [win11toast](https://github.com/GitHub30/win11toast) / [Windows-Toasts](https://github.com/DatGuy1/Windows-Toasts) | MIT / Apache-2.0 · Windows-Toasts v1.4.0 (23/11/2026) | Stesso scopo in Python, ma dipendono dai pacchetti `winrt-*` | notifications | no (lo fa PowerShell senza dipendenze) | basso |
| [ni-c/imap-mcp](https://github.com/ni-c/imap-mcp) | MIT · 9★, push 01/12/2026 | Idea chiave: **la risposta si salva nella cartella Bozze via IMAP APPEND, l'invio lo fa l'utente** dal suo client. Con `imap-tools` è `MailBox.append(...)`: nessuna dipendenza | mail (solleciti, ringraziamenti) | idea | **alto** |
| [Wh1isper/mcp-email-server](https://github.com/Wh1isper/mcp-email-server) | BSD-3 · 424★, push 02/12/2026 | Ricerca IMAP per mittente/oggetto/data, gestione thread (`In-Reply-To`, `References`) | mail | copia di funzioni piccole o idea | medio |
| [google_workspace_mcp](https://github.com/taylorwilsdon/google_workspace_mcp) / [google-calendar-mcp](https://github.com/nspady/google-calendar-mcp) | MIT · 3,6k★ / 1,2k★, attivi | Collegabili come connettori MCP già supportati (Gmail, Calendar) | connectors | esterno (configurazione, nessun codice) | medio |
| [Playwright MCP](https://github.com/microsoft/playwright-mcp) | Apache-2.0 · 40k★ | Form già compilati con `aria_snapshot` interno | — | no (doppione) | basso |

## 4. Qualità, affidabilità, impacchettamento
| Pezzo | Licenza · stato | Cosa riusare | Modulo | Uso | Voto |
|---|---|---|---|---|---|
| Errori dell'interfaccia nel log locale | — | `window.onerror` + `unhandledrejection` → `POST` a una rotta che scrive in `data/logs/` (oggi c'è solo l'`ErrorComponent` della rotta radice). Stessa idea di [Sentry Spotlight](https://github.com/getsentry/spotlight) (Apache-2.0), senza SDK | core/logs, frontend | idea | **alto** |
| [Mailpit](https://github.com/axllent/mailpit) | MIT · v1.34.1 (30/11/2026) | SMTP finto con API per gli E2E di invio; niente IMAP (per la lettura resta `mail-devel`, già annotato) | tests | esterno | basso |
| [Litestream](https://github.com/benbjohnson/litestream) | Apache-2.0 · v0.5.x | Replica continua di SQLite: **Windows non supportato ufficialmente** (note v0.5.14); il backup mensile + all'avvio basta per un uso personale | maintenance | no | basso |
| [pywebview](https://github.com/r0x0r/pywebview) | BSD-3 · v6.2.1 (15/04/2026) | Finestra propria (WebView2) invece della scheda del browser; chiusura finestra = arresto pulito del server | avvio | dip. (chiedere) | basso-medio |
| [pystray](https://github.com/moses-palmer/pystray) | LGPL-3.0 · push 03/2025 | Icona nell'area di notifica (server in background) | avvio | no (fermo da 20 mesi, LGPL) | basso |
| [Velopack](https://github.com/velopack/velopack) | MIT · 1.2.161 (29/09/2026), pacchetto PyPI in pre-rilascio | Installer + aggiornamenti delta; richiede PyInstaller e un server dei rilasci | avvio, updates | no per ora (git + uv già fanno l'aggiornamento con ripristino) | basso |
| PyInstaller / Nuitka / [PyApp](https://github.com/ofek/pyapp) | GPL+eccezione / AGPL-3.0 (API GitHub) / Apache-MIT | Un `.exe` unico | avvio | no (uso personale: il `.bat` basta; Playwright e Chromium complicano il congelamento) | basso |

## 5. Prestazioni e costi AI
| Pezzo | Licenza · stato | Cosa riusare | Modulo | Uso | Voto |
|---|---|---|---|---|---|
| **Cache esatta delle risposte** | — | Oggi `ai/runner.py` non ha cache. Tabella SQLite con chiave hash di (ruolo, versione del prompt, modello, testo pseudonimizzato, schema JSON), scadenza e invalidazione al cambio del ruolo. Idea da [ai-cache](https://pypi.org/project/ai-cache/) / [llm-cache-lite](https://pypi.org/project/llm-cache-lite/) (licenze da verificare: solo idea) | ai | idea | **alto** |
| Cache semantica | [GPTCache](https://github.com/zilliztech/GPTCache) MIT ma **ultimo rilascio 08/2024**; sulci, thinkcache piccoli e giovani | Con model2vec già presente: vicino più prossimo sopra soglia. **Solo per ruoli di classificazione/estrazione**, mai per CV e lettere (annunci simili ≠ stessa risposta) | ai, affinity | idea | medio |
| [semantic-router](https://github.com/aurelio-labs/semantic-router) | MIT · 4k★, push 27/11/2026 | Scegliere il modello (locale/economico/forte) per similarità con esempi, usando gli embedding model2vec; RouteLLM è fermo dal 2024 | ai | idea (copia della logica, ~50 righe) | medio |
| [simonw/llm](https://github.com/simonw/llm) | Apache-2.0 · 0.38 (17/11/2026) | Schema del registro chiamate (token, durata, conversazione) per confrontarlo con `AiCall` | ai | idea | basso |
| Langfuse / Arize Phoenix / Logfire | licenze miste (EE) / MIT | Osservabilità degli LLM: server pesanti, pensati per team | — | no | basso |

## Classifica: i 10 pezzi più utili
1. **Bozze nella cartella IMAP** (idea ni-c/imap-mcp, `imap-tools` `append`): solleciti e ringraziamenti pronti nel
   client di posta, invio sempre dell'utente. Alto, zero dipendenze.
2. **Cache esatta delle risposte AI** in SQLite: meno token sui ruoli ripetuti. Alto.
3. **Notifiche di sistema dal browser** (Notification API + service worker): promemoria colloqui e scadenze. Alto.
4. **Errori dell'interfaccia nel log locale** (idea Spotlight): diagnosi senza servizi esterni. Alto per la stabilità.
5. **Leaflet.markercluster 2.0** (MIT, compatibile con 1.9.4): mappa leggibile con molti annunci. Medio.
6. **Banco di prova della pseudonimizzazione** con presidio-research + parole di contesto Presidio. Medio.
7. **NER italiano locale** (OpenMed ONNX, Apache-2.0) o modello Ollama già presente per i nomi non etichettati.
   Medio, da misurare prima; serve un'eccezione se ONNX.
8. **Router di modelli per similarità** (logica di semantic-router con model2vec). Medio.
9. **Toast Windows da PowerShell/WinRT** per avvisi a browser chiuso. Medio.
10. **Connettori MCP Google** (workspace/calendar) via configurazione dei connettori esistenti. Medio.

Da non fare (onestà): Litestream, Velopack, PyInstaller/Nuitka, pystray, keyring/age/SQLCipher, GPTCache,
Langfuse/Phoenix, GLiNER con torch: o non servono a un'app personale o SearchJob ha già l'equivalente.

## Fonti principali
API GitHub per tutte le righe con ★ e date; pagine: litestream.io/guides/windows e note v0.5.14; docs.velopack.io
(getting-started/python); scheda Hugging Face OpenMed PII Italian; microsoft.github.io/presidio (samples/gliner);
README di Gsync/jobsync e ni-c/imap-mcp; note del rilascio Leaflet.markercluster v2.0.0.
