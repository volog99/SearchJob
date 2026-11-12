# Costi AI, fonti nuove, server MCP, carriera e servizi pubblici — spec (12/11/2026)

Nasce dalla ricerca `docs/riuso/2026-11-12-ricerca-funzioni-connettori.md` (le sezioni citate qui sotto rimandano lì).
Pacchetti scelti dall'utente il 12/11/2026: A (costi AI), B (più annunci), D (server MCP), G+H (carriera e servizi).
Non scelti: telefono e Windows, colloqui, offerta e soldi, backup su cloud e strumenti di sviluppo.

## 1. Scelte dell'utente
| Domanda | Scelta |
|---|---|
| Fonti nuove accese di serie | **Italiane accese** (agenzie, EURES); remote accese solo se le preferenze chiedono il remoto; ATS nuovi per le aziende seguite |
| Server MCP | **Tutto, anche inviare**: lettura, scrittura e invio, ogni invio confermato in Claude Desktop |
| Mappa | **Leaflet** approvato (eccezione) |
| Carriera | Profilo dall'archivio LinkedIn, revisione di LinkedIn, ruoli vicini (ESCO), servizi pubblici e avvisi, contatti come CRM, mappa degli annunci, Europass |

## 2. Comportamento
### 2.1 Costi dell'AI (ricerca §A)
- Provider Anthropic: `cache_control` sul system e sulle parti fisse (profilo, ruolo); lettura di
  `cache_creation_input_tokens` e `cache_read_input_tokens` in `Usage`, con costi stimati giusti (moltiplicatori del
  catalogo modelli). Si usa solo se il system supera la soglia minima del modello.
- Structured outputs: `json_schema` passato al provider Anthropic come formato imposto; `jsonutil` resta per gli altri.
- ~~Message Batches~~ (**tolti** il 12/11/2026, scelta dell'utente: l'analisi notturna usa già Haiku 5.5, risparmio
  ~0,20 €/mese contro punteggi in ritardo; da riprendere solo con un modello caro): i lavori in background non urgenti (analisi e affinità degli annunci della ricerca notturna) vanno in
  un lotto con lo sconto; risultati letti dall'attività periodica; se il lotto non finisce in 24 h si ripiega sulle
  chiamate normali. Interruttore «Lavori notturni a metà prezzo» (acceso).
- ~~Citations nella verifica di fedeltà~~: **tolte** (12/11/2026). L'API non le accetta insieme a
  `output_config.format`, che la verifica di fedeltà usa per il suo JSON; restano la verifica di oggi e il JSON imposto.
- Routing: **c'è già** (livelli «economico/bilanciato/qualità» e categoria richiesta da ogni ruolo in `role.yaml`).
- Altri provider: nessun cambiamento di comportamento (le funzioni mancanti si ignorano).

### 2.2 Fonti nuove (ricerca §B)
- **Lettore sitemap + JSON-LD** (`jobs/sources/sitemap_jsonld.py`): elenco di siti in un catalogo YAML (sitemap,
  filtro degli URL, crawl-delay); legge solo gli URL con `lastmod` più recente dell'ultima visita, rispetta robots.txt e
  crawl-delay, usa il lettore JSON-LD che esiste. Di serie: Randstad, Adecco, Gi Group, Helplavoro, Umana, Synergie.
  Openjobmetis con lettore HTML dedicato. Filtro per zona e mansione dalle preferenze, prima di scaricare il dettaglio
  quando l'URL lo permette.
- **EURES**: ricerca per parole chiave, paese (Italia e paesi scelti) e URI ESCO della mansione; una richiesta ogni
  10 s, cache, adattatore che segnala «fonte cambiata» invece di rompersi.
- **ATS nuovi**: Ashby (con RAL), Recruitee, Teamtailor (RSS), Workable, Breezy, BambooHR, Pinpoint, Manatal, nel
  rilevatore degli ATS che esiste (`jobs/sources/ats/detect.py`): si usano per le aziende seguite o trovate.
- **Remoti**: Jobicy (`geo=italy`), Himalayas (`country=IT`), We Work Remotely (RSS), HN «Who is hiring» (testo →
  estrattore AI), accesi da soli quando le preferenze chiedono il lavoro da remoto. Credito alla fonte come chiedono i
  termini.
- Miglioramenti: Lever con host UE, Jobicy endpoint nuovo, nota su robots di SmartRecruiters.
- Ogni fonte nuova appare in Impostazioni → Fonti con stato, ultimo esito e interruttore.

### 2.3 Server MCP (ricerca §D)
- `searchjob mcp` (stdio, `mcp.server.mcpserver.MCPServer` già installato) e una voce pronta da copiare in
  `claude_desktop_config.json`, mostrata in Impostazioni → Connettori con il pulsante «Copia».
- Strumenti: cerca e leggi annunci, candidature, aziende, contatti e appunti; aggiungi annuncio da link o testo; salva
  o scarta; prepara lettera, CV su misura e sollecito (bozze); **invia** candidatura e sollecito.
- Regole: tutto ciò che esce passa da `privacy.pseudonymize()` (le bozze tornano in chiaro solo dentro SearchJob);
  mai documenti d'identità; gli strumenti che inviano chiedono `confirm: true` e mostrano prima il riepilogo (Claude
  Desktop chiede conferma all'utente); verifica di fedeltà obbligatoria prima di ogni invio; registro delle azioni
  fatte via MCP nelle Candidature.

### 2.4 Profilo e LinkedIn (ricerca §G)
- **Archivio LinkedIn**: si carica lo ZIP «Scarica i tuoi dati» (Profile, Positions, Education, Skills, Languages,
  Certifications); anteprima delle voci, si sceglie cosa importare, nessun dato sovrascritto senza conferma. Nessuna
  AI e nessun accesso a LinkedIn.
- **Revisione di LinkedIn**: si incollano titolo, «Informazioni» e competenze; l'AI propone versioni per i ruoli
  cercati, con verifica di fedeltà sul profilo; si copiano a mano.
- **Europass**: import del CV Europass (XML/JSON) nel profilo con anteprima; export del profilo in formato Europass;
  credenziali digitali dei corsi (file EDC) conservate nei Documenti. Il formato si verifica sulla documentazione
  Europass prima del codice.

### 2.5 Ruoli vicini (ESCO)
- Dalla mansione del profilo: occupazioni ESCO affini con competenze in comune e mancanti; per le mancanti, i corsi
  già noti a SearchJob. «Aggiungi alla ricerca» mette il ruolo tra le mansioni. Cache locale delle risposte ESCO.

### 2.6 Contatti come CRM
- Ogni contatto: forza del legame (1–3), ultimo contatto (dagli eventi che esistono), «risentirsi ogni N settimane»
  → promemoria in «Da fare oggi». Nella scheda dell'annuncio: «Chi conosco in questa azienda» con bozza di richiesta di
  segnalazione (AI, verifica di fedeltà, invio solo dall'utente).

### 2.7 Mappa degli annunci
- Vista «Mappa» negli Annunci: annunci e aziende come punti colorati per tempo di tragitto (dati che esistono),
  clic → scheda. Mappa OpenStreetMap con attribuzione e rispetto della tile policy (cache del browser, niente download
  in massa). **Libreria: Leaflet (BSD-2) copiata nel progetto, eccezione approvata dall'utente il 12/11/2026.**

### 2.8 Servizi pubblici e avvisi (ricerca §H)
- Negli Obblighi, riquadro «Servizi per te» calcolato su regione ed età (campi facoltativi): SIISL e Fascicolo del
  lavoratore, portale politiche attive, GOL, Garanzia Giovani (sotto i 30 anni), assegno formazione, ITS Academy,
  Excelsior della provincia. Link e date in un catalogo YAML con fonte e data di verifica.
- Avvisi: dimissioni per fatti concludenti (codice FC: NASpI persa), collocamento mirato L. 68/99 (campo facoltativo
  del profilo, mai al cloud; annunci e concorsi riservati in evidenza).
- Raccordi ISTAT CP2021↔ISCO e ATECO 2025 come file di catalogo, per collegare mansioni, aziende e CCNL.

## 3. Riuso
Ricerca `docs/riuso/2026-11-12-ricerca-funzioni-connettori.md` (fonti, licenze, prove). Progetto: lettore JSON-LD,
connettori ATS e rilevatore, `jobs/esco.py`, tragitto, contatti ed eventi, verifica di fedeltà, catalogo YAML,
`mcp` già installato, provider AI e catalogo modelli. Nessuna dipendenza nuova, salvo Leaflet se approvato.

## 4. Fuori ambito
Telefono e Windows, preparazione ai colloqui, offerta e soldi, backup su cloud, strumenti di sviluppo (non scelti);
scraping di LinkedIn e portali che lo vietano; dati personali verso ESCO, EURES o altri servizi (solo parole chiave e
codici).

## 5. Test
- Costi AI: richieste costruite con `cache_control` e schema (provider finto), costi con token di cache, ripiego del lotto.
- Fonti: fixture di sitemap e pagine salvate, robots e crawl-delay, `lastmod`; EURES e ATS con risposte registrate;
  remote accese solo con il remoto nelle preferenze.
- MCP: strumenti chiamati in processo; pseudonimizzazione di ogni uscita; invio rifiutato senza conferma o con verifica
  di fedeltà fallita; documenti d'identità mai restituiti.
- Profilo: ZIP LinkedIn finto (anche con file mancanti o vuoti), Europass finto; nessuna sovrascrittura senza conferma.
- ESCO, CRM, mappa, servizi: risposte finte, campi vuoti, nessun dato personale nelle richieste esterne.
