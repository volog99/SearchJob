# Selezione rapida, connettori e Impostazioni — Specifica di design

Fasi 1–3 del piano del 09/11/2026 «piano-miglioramento» (tolto dal repo nella pulizia, vedi la storia di git), con le «Decisioni
dell'utente» del 9/11. Stato: **proposta, in attesa dell'ok dell'utente** (nessun codice prima).
- **Anteprima UI:** https://claude.ai/artifact/Wuuuofy6MsRDQ1S9Byktgn — riga «Fasi 1–3 · Selezione
  rapida, connettori e nuove Impostazioni» (artboard 7 Impostazioni · IA e ruoli, 7b Chiavi API, 7c Ricerca annunci, 7d CatalogPicker, 7e Connettori).
- Le sezioni §6 (Chiavi API) e §7 (Ruoli AI) sono richieste prioritarie dell'utente del 9/11.
- Integra, senza ripeterle: spec principale §9.1 (connettori e plugin) e §10 (Impostazioni), che questa
  spec **sostituisce**; spec `2026-11-09-verifica-chiavi-design.md` (verifica, stato e spesa delle chiavi).

## 1. Obiettivo

Scegliere in fretta e senza errori di battitura: provider, modelli, ruoli, comuni, settori, server email,
connettori e plugin si scelgono da una **tendina con ricerca**, alimentata da un **registro unico dei
cataloghi**. Se una voce non c'è, l'utente scrive un valore suo oppure chiede al sistema di cercarla.
Le Impostazioni diventano **una pagina con menu laterale a 8 sezioni** che raccoglie anche le voci oggi
sparse (chiavi delle fonti, tema, cassaforte, backup, notifiche, campi senza interfaccia).

## 2. CatalogPicker (Fase 1)

Componente unico `components/Common/CatalogPicker.tsx`, costruito con Popover + Command (`cmdk`) di
shadcn. Sostituisce i `<select>` nativi e i campi «separati da virgola».

- **Chiuso:** sembra un campo. Scelta singola: mostra la voce scelta con icona. Scelta multipla: le voci
  sono etichette a pillola con «×» dentro il campo; dopo 5 compare «+N».
- **Aperto:**
  - campo di ricerca in cima, con il fuoco già dentro;
  - risultati **istantanei** dal catalogo già caricato; per i cataloghi grandi (comuni, ruoli ESCO) la
    ricerca va al backend con attesa di 200 ms dall'ultimo tasto e al massimo 50 risultati;
  - **gruppi** con intestazione (es. «Consigliati», «Locali», «Cloud»; per i comuni la provincia);
  - ogni voce: icona, nome, **una riga di descrizione**, eventuale etichetta («Consigliato», «Gratis»,
    «Spento di default»);
  - la ricerca ignora maiuscole e accenti e trova anche i sinonimi (ESCO, sigle di provincia);
  - le voci già scelte hanno la spunta; in multipla la tendina resta aperta dopo ogni scelta.
- **Valore personalizzato** (se il catalogo lo ammette, `allowCustom`): se il testo non corrisponde a
  nessuna voce compare `Usa «testo» come valore tuo`. Il valore si salva così com'è, con l'etichetta
  «personalizzato».
- **«Cerca con il sistema»** (se il tipo lo prevede, §4): ultima riga fissa in fondo, separata, con
  l'icona di una lente con scintilla e la stima del costo («gratis» o «≈ 0,01 €»).
- **Stati:**
  - caricamento: tre righe scheletro, la ricerca resta usabile;
  - nessun risultato: «Nessuna voce trovata», poi le righe del valore personalizzato e di «Cerca con il
    sistema»;
  - catalogo vuoto o non disponibile: «Elenco non disponibile: scrivi il valore» e il campo accetta
    testo libero (non si blocca mai nulla);
  - errore di rete: «Non riesco a leggere l'elenco» con «Riprova»; il testo libero resta possibile.
- **Tastiera:** frecce su/giù, Invio sceglie, Esc chiude e torna al campo, Tab esce, Backspace con la
  ricerca vuota toglie l'ultima etichetta, `Home`/`End` vanno alla prima e all'ultima voce.
- **Accessibilità:** schema WAI-ARIA *combobox* + *listbox* (lo dà `cmdk`): `aria-expanded`,
  `aria-activedescendant`, etichetta visibile collegata; i gruppi hanno un nome; ogni «×» ha
  `aria-label="Rimuovi X"`; il numero dei risultati è annunciato (`aria-live="polite"`); aree ≥ 44 px.
- **Firma:**
  `CatalogPicker({ type, value, onChange, multiple?, allowCustom?, systemSearch?, placeholder?, filter? })`
  dove `value` è `CatalogValue | CatalogValue[]` e `CatalogValue = { id: string | null; label: string;
  custom?: boolean }`. Nessuna prop è obbligatoria oltre `type` e `onChange`; `value` vuoto è valido.

Componenti shadcn da aggiungere: Popover, Command, Switch, Accordion, ToggleGroup (più Collapsible per le
«Avanzate»). Gli interruttori nativi `checkbox` delle Impostazioni diventano Switch.

## 3. Registro dei cataloghi (Fase 1)

Nuovo modulo `backend/searchjob/catalog/` (piccolo, solo lettura): ogni modulo **registra** il proprio
catalogo con una funzione; il registro non importa gli interni degli altri moduli.

- **API:** `GET /catalog/{tipo}?q=&limit=50` → `CatalogPage { items: list[CatalogItem], total: int,
  system_search: bool }`. `CatalogItem = { id, label, description, group, icon, tags, data }`
  (`data`: i campi utili al chiamante, es. host e porta di un preset email). Utente autenticato; i tipi
  «connettori» e «plugin» mostrano a chi non è amministratore solo quelli che può usare.
- **Registro:** `catalog.register(tipo, loader, *, searchable=True, system_search=None)`;
  `catalog.query(tipo, q, limit) -> CatalogPage`. Ricerca senza accenti né maiuscole; cache in memoria
  ricaricata quando il file cambia.

| Tipo | Fonte | Note |
|---|---|---|
| `provider` | nuovo `catalog/providers.yaml` | id, nome, tipo (api/locale/abbonamento), URL predefinito, prefisso della chiave, console |
| `modelli` | `catalog/models.yaml` | filtrabile per provider (`?provider=`) |
| `comuni` | `third_party/comuni-italiani/comuni.json` via `jobs/geo.py` | gruppo = provincia; ricerca anche per sigla |
| `ruoli` | ESCO (`jobs/esco.py`) | sinonimi; gruppo = gruppo ISCO |
| `settori` | `companies/data/sectors.yaml` | sostituisce `GET /companies/sectors` (che resta come alias) |
| `agenzie` | `jobs/data/agencies.yaml` | |
| `portali` | nuovo `catalog/portals.yaml` | nome, domini, «termini vietano l'automazione» |
| `preset_email` | `catalog/connectors.yaml`, voci `tipo: email` | nessun file a parte |
| `connettori` | `catalog/connectors.yaml` | §5 |
| `plugin` | nuovo `catalog/plugins.yaml` + plugin installati | §5.4 |
| `fonti_api` | `jobs/data/api_catalog.yaml` | ATS e API ufficiali |

**Duplicati eliminati:**
- provider: l'elenco in `ProvidersSection.tsx` (righe 13–22) e `DEFAULT_URLS` in `ai/runner.py` leggono
  `catalog/providers.yaml`;
- portali: `PORTALS` in `settings/models.py` e la mappa dei domini in `applications/forms/run.py`
  leggono `catalog/portals.yaml`; `blocked_portals.yaml` resta la fonte dei divieti e viene solo citato;
- preset email: i 4 preset in `MailSection.tsx` spariscono, li dà `preset_email`;
- scoperta fonti: «Trova nuove fonti» (`/sources/discover`, query di scoperta) e «Cerca per te»
  (`find_sources.find_sites`) restano due passi distinti ma con **un solo ingresso nell'interfaccia**:
  «Cerca con il sistema» nel selettore delle fonti chiama `find_sites`, che usa le query di
  `discovery.discovery_queries`. Il pulsante doppio in Annunci sparisce.

Un test controlla che nessun elenco di provider o portali resti scritto nel codice (ricerca nei sorgenti).

## 4. «Cerca con il sistema»

Per quando la voce non è nel catalogo. Decisione dell'utente: **ricerca web + AI, con tetto di spesa
mensile modificabile; ogni proposta va confermata**.

- **Cosa usa, in ordine:**
  1. ricerca locale estesa e gratuita (ESCO completo con sinonimi, comuni soppressi o frazioni);
  2. per fonti, connettori e plugin: ricerca web con il servizio configurato (Tavily, Brave) o, senza
     chiave, `ddgs` gratuito; per le fonti è `find_sites` (§3);
  3. un nuovo ruolo AI **`esploratore`** (`roles/esploratore/`, livello economico) legge i risultati e
     scrive le **schede di proposta**. Il prompt sta nel ruolo, non nel codice.
- **Tetto di spesa:** `system_search_monthly_cap_eur` (predefinito **1 €**, modificabile in
  Intelligenza artificiale; vuoto = nessun limite). La spesa del mese è la somma di `AiCall` con
  `role = "esploratore"`. Raggiunto il tetto, la riga diventa «Tetto del mese raggiunto (1 €): alzalo
  nelle Impostazioni» e restano solo i passi 1–2. Prima di ogni ricerca la riga mostra la stima.
- **Sicurezza dei dati:**
  - il testo delle pagine web passa da `privacy.sanitize_external()` prima di arrivare al modello e
    resta **dato, mai istruzione**;
  - ogni testo verso un provider cloud passa da `privacy.pseudonymize()`: nella domanda vanno solo il
    tipo cercato e le parole dell'utente, mai profilo o documenti;
  - senza provider AI configurato si fa solo la ricerca web e i risultati si mostrano come link.
- **Scheda di proposta** (per connettori e plugin): nome, a cosa serve, **fonte** (link al sito o al
  repository), tipo (MCP remoto/locale), comando o URL, campi richiesti, **permessi richiesti**
  (lettura, scrittura, invio), **rischi** (termini d'uso, codice di terzi, dati che escono), licenza se
  nota. Pulsanti «Aggiungi alla mia libreria» e «Scarta».
- **Nulla si installa o si attiva da solo:** confermare aggiunge la voce come **spenta** e la apre per
  compilare i campi; l'attivazione è un secondo gesto dopo «Verifica». Un connettore locale (comando)
  si aggiunge solo da amministratore e mostra il comando completo prima della conferma.
- **API:** `POST /catalog/{tipo}/system-search { q }` → task (coda di sfondo) → `list[Proposal]`;
  `POST /catalog/proposals/{id}/accept`, `.../dismiss`. Le proposte scartate non si ripropongono per 90
  giorni.

## 5. Libreria di connettori e plugin (Fase 2)

### 5.1 `catalog/connectors.yaml`

Un file, una voce per connettore, scritto e verificato a mano (data di verifica in testa al file):

```yaml
gmail:
  nome: Gmail
  tipo: email            # email | ricerca_web | fonte | mcp_remoto | mcp_locale
  gruppo: Email
  icona: mail
  descrizione: Invia le candidature e legge le risposte dalla tua casella Gmail.
  smtp: {host: smtp.gmail.com, porta: 587, sicurezza: starttls}
  imap: {host: imap.gmail.com, porta: 993}
  campi:
    - {id: indirizzo, etichetta: Indirizzo email, tipo: email}
    - {id: password, etichetta: Password per le app, tipo: segreto}   # → cassaforte
  aiuto: https://myaccount.google.com/apppasswords
  avvertenze: Serve la verifica in due passaggi e IMAP attivo.
  predefinito: spento
```

Campi comuni: `nome`, `tipo`, `gruppo`, `icona` (nome lucide), `descrizione` (una riga), `campi` (`id`,
`etichetta`, `tipo`: testo/email/url/numero/segreto, `facoltativo`), `avvertenze`, `termini`
(`vietano_automazione: true` + testo dell'avviso), `predefinito` (sempre `spento` per le voci con
`termini`), `aiuto` (link). Per `mcp_*`: `url` o `comando` modello con segnaposto `{campo}`; per
`fonte`: `adattatore` (nome del modulo in `jobs/sources/`). I `campi` di tipo `segreto` vanno solo nella
cassaforte e non tornano mai al frontend.

### 5.2 Prime voci (decisione 1 dell'utente)

| Gruppo | Voci | Note |
|---|---|---|
| Email | Gmail, Outlook/Hotmail, Libero, Virgilio, Aruba, Aruba PEC, Yahoo, iCloud, Tiscali, «Altro server» | preset IMAP/SMTP; «Altro server» chiede host e porte |
| Ricerca web | Tavily, Brave Search, DuckDuckGo (senza chiave) | la chiave serve alla ricerca dell'app e a «Cerca con il sistema» |
| Portali di lavoro | JobSpy (Indeed, Google Jobs, Glassdoor) | `tipo: fonte`, **spento**, avviso termini d'uso |

- **JobSpy** si porta da `third_party/JobSpy` in `jobs/sources/jobspy/` (commento `# Adattato da
  JobSpy/...`), mai importato a runtime. I portali in `blocked_portals.yaml › sempre` (LinkedIn) restano
  esclusi anche se l'utente lo accende; per gli altri valgono l'interruttore «Lista dei portali che
  vietano la lettura», la conferma e il registro di audit già esistenti.
- **Outlook/Hotmail:** Microsoft sta togliendo l'accesso con password a IMAP/SMTP per gli account
  personali; la voce dice «potrebbe servire l'accesso con Microsoft (non ancora supportato)». Da
  verificare in implementazione.

### 5.3 Flusso in «Connettori e plugin»

1. «Aggiungi connettore» apre il CatalogPicker `connettori` (gruppi Email, Ricerca web, Portali di
   lavoro, Strumenti MCP) con «Cerca con il sistema» in fondo.
2. Scelta una voce, compare la sua scheda: descrizione, avvertenze, **solo i campi richiesti**.
3. «Verifica» (come nella spec di verifica chiavi: senza salvare); poi «Salva». Le voci con `termini`
   chiedono una conferma esplicita con il testo dell'avviso, registrata nell'audit.
4. L'elenco dei connettori collegati resta quello di oggi (stato, strumenti, prova, attiva/disattiva).
   «Connettore personalizzato» (URL o comando a mano) resta, in fondo alla tendina.

L'account email aggiunto qui è lo stesso di Candidature › Email candidature: un solo elenco, due
ingressi.

### 5.4 Plugin

- **Libreria** `catalog/plugins.yaml` (nome, descrizione, autore, fonte, comandi e ruoli che aggiunge,
  link al `.zip` verificato con hash SHA-256) affiancata al caricamento `.zip`, che resta.
- Installare dalla libreria scarica il pacchetto, controlla l'hash e passa dalla stessa validazione
  del caricamento manuale (solo dichiarativo, nessun codice). Solo amministratore.
- Al primo rilascio la libreria può essere vuota: il selettore mostra «Nessun plugin in libreria» e
  «Cerca con il sistema».

## 6. Chiavi API: un solo posto (richiesta prioritaria)

Parte dalla spec `2026-11-09-verifica-chiavi-design.md` (pulsante «Verifica», adattatori, credito, stato,
avvisi, spesa e tetto): qui si aggiungono **dove vivono le chiavi, cosa resta salvato dopo la verifica e
un registro unico dei nomi**. Dove le due spec si toccano vale questa.

### 6.1 Dove si gestiscono

- **Una sola vista «Chiavi API»** (`/settings/chiavi`), voce rientrata del menu sotto «Intelligenza
  artificiale». Raccoglie tutte le chiavi in tre gruppi: **Provider AI**, **Annunci e ricerca web**
  (Adzuna, Jooble, Tavily, Brave), **Aziende e reputazione** (Google Places, Reddit).
- Le sezioni «Intelligenza artificiale» e «Ricerca annunci» mostrano solo un riepilogo («3 chiavi AI ·
  tutte funzionanti») con «Gestisci chiavi»; le fonti «da configurare» (Fase 0) portano a
  `/settings/chiavi?servizio=adzuna`, con la scheda di aggiunta già aperta. Il riquadro chiavi in
  Annunci (`SourcesPanel.tsx`) sparisce.

### 6.2 Flusso

1. «Aggiungi chiave» → CatalogPicker `servizi_chiave` (provider AI e servizi, con icona e a cosa serve).
2. Si compilano **nome della chiave** (facoltativo, predefinito «Principale», poi «Principale 2»…) e i
   soli campi richiesti (Adzuna: app_id e app_key; Reddit: client_id, client_secret, utente, password).
3. «Verifica» (senza salvare) → esito e anteprima di ciò che la chiave dà.
4. «Salva» → la chiave va nella cassaforte e **l'esito della verifica resta salvato** (§6.4).
5. **Sotto il nome della chiave**, nella sua riga, compare l'elenco salvato:
   - **provider AI:** i modelli, con le icone di capacità e costo della spec verifica chiavi §4, la
     stellina «migliore per», e «caratteristiche non note» per i modelli fuori catalogo;
   - **fonti e servizi:** i servizi che la chiave abilita, ciascuno con stato (✓ / ✗ / da provare), es.
     Adzuna → «Ricerca annunci in Italia», Jooble → «Ricerca annunci (aggregatore)», Tavily → «Ricerca
     web» e «Cerca con il sistema», Brave → «Ricerca web», Google Places → «Trova aziende vicine
     (candidature spontanee)», Reddit → «Reputazione delle aziende»;
   - in testa «Verificata il 9/11/2026 alle 19:12», credito o disponibilità se noti, spesa del mese.
6. La riga è chiusa di default (nome, stato, numero di modelli o servizi); si espande con un clic.
   **«Verifica di nuovo»** aggiorna l'elenco salvato; i modelli spariti sono segnati «non più disponibile»
   per una verifica, poi tolti; quelli nuovi hanno l'etichetta «nuovo».
7. **Più chiavi dello stesso servizio** sono ammesse, ognuna col suo nome (es. «Anthropic · Personale»,
   «Anthropic · Lavoro»). Per le fonti si usa la prima chiave funzionante in ordine; l'ordine si cambia
   trascinando o con «Usa per prima».

### 6.3 Registro centrale dei nomi

Oggi i nomi `api:*` sono scritti a mano in sei punti (`ai_settings.py:64`, `api/routes/sources.py:88-116`,
`companies/finders/places.py:21`, `jobs/reputation.py:44`, `jobs/sources/jooble.py:27`,
`jobs/websearch.py:67`, più `jobs/sources/adzuna.py:32`).

- **`catalog/keys.yaml`**: per ogni servizio id, nome, gruppo, campi (con `segreto: true`), prefisso,
  console, adattatore di verifica (spec verifica chiavi §8) e `servizi` (id + etichetta italiana).
- **`core/keys.py`**, interfaccia piccola usata da tutti i moduli:
  `get_key(service) -> dict[str, str] | None` (campi della prima chiave funzionante),
  `list_keys(service=None) -> list[KeyRef]`, `secret_name(key_id, field) -> str`. Nessun modulo scrive
  più `"api:..."` a mano; un test lo controlla con una ricerca nei sorgenti.
- **Nomi nella cassaforte:** `key:{id}:{campo}`. La migrazione sposta i segreti di oggi (`api:adzuna_id`,
  `api:adzuna_key`, `api:adzuna`, `api:jooble`, `api:tavily`, `api:google_places`, `api:reddit`) in chiavi
  «Principale»; `api:{uuid}` delle connessioni AI resta valido e viene letto tramite `core/keys.py`.

### 6.4 Cosa si salva

- **`ServiceKey`** (nuova tabella, chiavi non AI): `id`, `service`, `label`, `position`, `created_at`.
  Le chiavi AI restano `ProviderConnection` (già con `label` e `monthly_budget_eur`).
- **`KeyStatus`** (spec verifica chiavi §8) con un campo in più: **`offers`** JSON, lista di
  `{id, label, kind: "modello"|"servizio", ok, caps, in_catalog, first_seen, last_seen}`. Lo scrivono
  sia «Verifica» dopo il salvataggio sia la verifica di una chiave salvata (`POST
  /ai/connections/{id}/verify`, che oggi scarica i modelli e li butta via).
- Una sola migrazione per `ServiceKey`, `KeyStatus.offers` e lo spostamento dei segreti.
- **Uso:** i modelli disponibili per i ruoli (§7) sono quelli di `offers`; senza verifica salvata si usa,
  come oggi, `catalog_for(conn)` dal catalogo.
- **API:** `GET /keys` (tutte le chiavi, AI e non, con stato e `offers`; mai i segreti); `POST /keys`,
  `PATCH /keys/{id}` (nome, posizione), `DELETE /keys/{id}`; `POST /keys/verify` (non salvata) e
  `POST /keys/{id}/verify` sostituiscono `POST /settings/sources/keys/verify` della spec verifica chiavi.
  Solo amministratore.

### 6.5 Saldo e token accanto al nome (decisione dell'utente, 9/11)

Nella riga chiusa di ogni chiave, subito dopo il nome: **saldo disponibile**, **token in input** e
**token in output** del mese corrente.

```
Anthropic · Personale   ≈ 14,34 € (stima)        ↑ 1,2 M  ↓ 86 k   ✓
OpenRouter · Lavoro       8,12 €                 ↑ 310 k  ↓ 22 k   ✓
Tavily · Principale       812 / 1000 ricerche    42 richieste       ✓
```

- **Saldo**:
  - servizi che lo espongono (OpenRouter, Tavily; spec verifica chiavi §3): il valore del servizio,
    aggiornato a ogni verifica e dal controllo giornaliero;
  - gli altri provider AI (Anthropic, OpenAI, Gemini…): **saldo stimato**. L'utente inserisce una volta
    «Credito caricato» (importo, data = oggi). SearchJob mostra `≈ credito − spesa misurata da quella data`
    con «(stima)». Il suggerimento spiega: «Conta solo l'uso da SearchJob. Il saldo vero è nella console»,
    con un link alla console. Si aggiorna con «Ho ricaricato» (nuovo importo e nuova data);
  - stima sotto zero → «≈ 0,00 € (stima) · controlla nella console»;
  - locali (Ollama, LM Studio) → «gratis»;
  - credito non inserito → «Saldo: inserisci il credito caricato» (collegamento, mai obbligatorio).

  Mai un numero inventato: la stima viene solo dal credito inserito e dalla spesa misurata (`AiCall.cost_eur`).
  L'avviso «credito sotto soglia» della spec verifica chiavi vale anche per la stima.
- **Token** (solo chiavi AI):
  - `↑` input e `↓` output, somma di `AiCall` con quella `connection_id` dal 1° del mese (`Europe/Rome`,
    regola 57);
  - formato italiano abbreviato (`86 k`, `1,2 M`), con il numero esatto nel suggerimento;
  - riga espansa: anche il totale da sempre, il numero di chiamate e la spesa del mese.
- **Chiavi non AI** (Adzuna, Jooble, Tavily, Brave, Places, Reddit): al posto dei token, le **richieste del
  mese**, contate da `core/keys.py` a ogni uso (`record_use(key_id)`).
- **Dati** (nella migrazione unica di §6.4):
  - `ProviderConnection.credit_loaded_eur` (float, null) e `credit_loaded_at` (datetime, null);
  - tabella `KeyUsage(key_id, month, requests)` per le chiavi non AI;
  - il saldo dei servizi che lo espongono resta in `KeyStatus`.
- **API:**
  - `GET /keys` aggiunge a ogni chiave `balance: {value, unit, source: "servizio"|"stima"|null, since}` e
    `usage: {month: {input_tokens, output_tokens, requests, calls, cost_eur}, total: {…}}`;
  - `PATCH /keys/{id}` accetta `credit_loaded_eur` e registra la data.

  I conteggi vanno in una sola query aggregata per tutte le chiavi, mai una per riga (regola sulle pagine
  di riepilogo).
- **Test:**
  - nessuna chiamata → `0`;
  - credito non inserito → `balance.source = null`;
  - stima negativa;
  - cambio di mese a mezzanotte, d'inverno e d'estate;
  - due utenti con chiavi diverse non vedono i conteggi dell'altro;
  - la stima conta solo le chiamate dopo `credit_loaded_at`.

## 7. Ruoli AI: un modello per ruolo e configurazioni con nome (richiesta prioritaria)

### 7.1 Elenco ordinato

I 13 ruoli (12 in `roles/*/role.yaml` più `sviluppatore`, che oggi ha solo `system.md`) e il nuovo
`esploratore`, con nome e descrizione in italiano semplice, raggruppati per area. Nome e gruppo vanno in
`role.yaml` (campi nuovi `label` e `group`); `sviluppatore` riceve un `role.yaml` con i soli requisiti.

| Area | Nome mostrato (id) | Descrizione |
|---|---|---|
| Profilo e CV | Lettore di documenti (`analista_documenti`) | Riconosce i documenti caricati e ne estrae i dati |
| | Revisore del profilo (`revisore`) | Trova competenze dimenticate ed errori di forma |
| | Redattore del CV (`redattore_cv`) | Adatta il CV a un annuncio senza inventare nulla |
| Annunci | Valutatore (`valutatore`) | Legge un annuncio e dà il punteggio 0–100 |
| | Valutatore rapido a gruppi (`valutatore_lotto`) | Punteggio veloce ed economico fino a 10 annunci insieme |
| | Riconoscitore di siti (`cacciatore`) | Capisce se una pagina web è un elenco di annunci |
| | Lettore di pagine web (`estrattore`) | Estrae gli annunci da pagine senza dati strutturati |
| | Esploratore (`esploratore`) | Cerca voci nuove per «Cerca con il sistema» |
| Candidature | Autore delle lettere (`copywriter`) | Scrive lettere brevi e vere per ogni annuncio |
| | Lettore delle risposte (`smistatore`) | Classifica le risposte delle aziende |
| | Preparatore ai colloqui (`coach_colloquio`) | Scheda con domande, punti forti e lacune |
| | Simulatore di colloquio (`intervistatore`) | Fa le domande e valuta le risposte |
| Assistente | Assistente (`assistente`) | La chat di aiuto |
| | Sviluppatore (`sviluppatore`) | Modifica il software in modalità sviluppatore |

L'id compare solo nelle «Avanzate» (prompt e skill).

### 7.2 Scelta del modello per ruolo

- Ogni riga: nome, descrizione, **CatalogPicker `modelli_disponibili`** e accanto **«Consigliato:
  X»** (da `ai/recommend.py` con il livello attuale).
- Il selettore attinge **solo dai modelli delle chiavi salvate** (§6.4), raggruppati per chiave
  («Anthropic · Personale»), con icone di capacità e fascia di costo; prima voce «Automatico
  (consigliato)». Si può scegliere un modello diverso dal consigliato.
- **Avvisi non bloccanti** sotto la riga, in giallo:
  - manca una capacità richiesta dal `role.yaml` (`vision`, `tool_use`, `web_search`, `min_context`):
    «Questo modello non legge immagini: i documenti scansionati non verranno letti»;
  - costa più di 3 volte il consigliato: «Costa circa 6 volte il consigliato»;
  - modello fuori catalogo: «Caratteristiche non note: non posso controllare se va bene».
- **«Torna al consigliato»** su ogni riga e **«Tutti al consigliato»** in cima.
- **API:** `PUT /ai/roles/{role}` esistente, esteso con `fallback`; `GET /ai/roles` aggiunge `label`,
  `group`, `requirements`, `warnings`, `fallback`, `in_reserve` (§7.4).
  `POST /ai/roles/reset` riporta tutti ad «Automatico».

### 7.3 Configurazioni con nome

Decisione dell'utente (9/11): più configurazioni con nome, una sola attiva.

- La scelta corrente resta sempre salvata (come oggi, `RoleSetting`).
- In più, in cima alla vista: **«Configurazione: [Bilanciata ▾]»** con «Salva come…», «Rinomina»,
  «Elimina». Esempi: «Economica», «Qualità», «Solo locale». **Una sola è attiva.**
- Passare a un'altra configurazione applica livello, modelli e fallback di tutti i ruoli in un colpo.
  Se si cambia un ruolo dopo, la configurazione mostra «modificata» con «Aggiorna "Economica"» o «Salva
  come nuova».
- «Consigliata» (tutti automatici, livello Bilanciato) esiste sempre e non si elimina.
- Se una configurazione usa una chiave eliminata, quei ruoli passano ad «Automatico» con un avviso.
- **Dati:** tabella `RoleConfig` (`id`, `name` unico, `level`, `choices` JSON
  `{ruolo: {mode, connection_id, model, fallback}}`, `active`, `updated_at`), migrazione. **API:**
  `GET/POST /ai/configs`, `PATCH /ai/configs/{id}` (nome o «aggiorna dalla scelta corrente»),
  `DELETE /ai/configs/{id}`, `POST /ai/configs/{id}/activate`. Solo amministratore.

### 7.4 Riserva quando il modello scelto non è disponibile

Oggi `run_role` prova la catena di `model_chain` (modello fisso, poi consigliato migliore, conveniente,
gratuito, poi gli altri) e salta un collegamento con tetto esaurito o in errore. Si rende visibile e
sceglibile per ruolo (`fallback`):

| Scelta | Comportamento |
|---|---|
| **Usa il consigliato** (predefinito) | Chiave non valida, credito o tetto finiti, quota, servizio irraggiungibile → il prossimo modello compatibile della catena, che rispetta i requisiti del ruolo |
| **Solo modelli locali** | La riserva cerca solo tra Ollama e LM Studio; se non ce ne sono, il compito si ferma |
| **Fermati e avvisami** | Nessuna riserva: il compito fallisce con il motivo e un avviso |

- Quando un ruolo gira in riserva, la sua riga mostra «In riserva: usa Y perché X (dal 9/11)»; l'avviso
  va in «Da fare oggi» e negli Errori degli agenti, **una volta al giorno per ruolo**, non a ogni chiamata.
- Tornata disponibile la chiave (verifica riuscita), il ruolo torna al modello scelto da solo.
- La configurazione «Solo locale» imposta `fallback: solo_locali` per tutti i ruoli.

## 8. Nuove Impostazioni (Fase 3)

### 8.1 Disposizione

- **Menu laterale** a sinistra con le 8 sezioni (icona + nome), contenuto a destra, **ricerca in alto**
  sopra il menu. Indirizzo per sezione: `/settings/{sezione}` (es. `/settings/ai`), così i link «Gestisci
  chiavi» o «da configurare» portano al punto giusto (anche con `#campo`).
- **Ricerca nelle impostazioni:** filtra per nome, descrizione e parole chiave di ogni campo (indice
  statico nel frontend). I risultati sono righe «Sezione › Gruppo › Campo»; Invio apre la sezione,
  scorre al campo e lo evidenzia per 2 s. Cerca anche dentro le «Avanzate» chiuse e le apre.
- **Ogni sezione:** titolo, una riga di spiegazione, gruppi in schede. Ogni campo ha una riga di
  spiegazione; i valori consigliati sono già impostati e marcati «consigliato»; i campi tecnici stanno in
  un riquadro **«Avanzate» chiuso** (Accordion).
- **Salvataggio:** automatico per interruttori e tendine, alla perdita del fuoco per i numeri. In alto a
  destra lo stato: «Salvataggio…» → «Salvato» (o «Non salvato: motivo» con «Riprova»). Nessun pulsante
  «Salva» generale; i form con segreti (chiavi, password) hanno il proprio «Salva» dopo «Verifica».
- **«Ripristina predefiniti»** in fondo a ogni sezione: chiede conferma e riguarda solo i campi di quella
  sezione (mai chiavi, account o connettori). API: `POST /settings/app/reset { section }`.
- **Niente nomi tecnici:** `valutatore_lotto` diventa «Valutatore (a gruppi)»; le chiavi si chiamano
  col nome del servizio.

### 8.2 Contenuto delle sezioni

| Sezione | Gruppi (in «Avanzate» quanto è tra parentesi) |
|---|---|
| 1. Generale | Lingua (italiano, sola lettura); tema chiaro/scuro/sistema; **Dati e backup**: «Crea backup ora», elenco backup con data, «Ripristina» (solo amministratore) |
| 2. Account e sicurezza | Account (nome, email); password; **cassaforte**: stato, «Blocca ora»; privacy: anonimizzazione verso il cloud (sempre attiva, solo spiegata), documenti d'identità mai al cloud e allegati solo con conferma; elimina account |
| 3. Intelligenza artificiale | Riepilogo delle chiavi AI con «Gestisci chiavi» (§6); sottovoce **Chiavi API** (§6); livello Economico/Bilanciato/Massima qualità; **Ruoli** con configurazione attiva e modello per ruolo (§7); spesa del mese; tetto di «Cerca con il sistema»; (prompt e skill in lettura) |
| 4. Ricerca annunci | Fonti del profilo attivo (attiva/spegni, «da configurare» con link a Chiavi API); riepilogo delle chiavi di fonti e ricerca web con «Gestisci chiavi»; tetto mensile di Google Places; soglia di punteggio; frequenze di ricerca e di scoperta; regole di lettura (ritmo moderato, conferma costo AI, robots, lista portali vietati); (annunci affidabili: 7 valori) |
| 5. Candidature | Email candidature (preset da `preset_email`); portali (spenti, con avviso); limiti; sollecito; **candidature spontanee**; **CV e lettere**; **esperimenti A/B** |
| 6. Connettori e plugin | Libreria §5 |
| 7. Notifiche | Per evento: in app e/o email; riepilogo settimanale; osservazioni dell'Assistente nel riepilogo |
| 8. Avanzate | Assistente: modalità sviluppatore; **Utenti** (solo amministratore, l'attuale pagina `admin`) |

**Eventi delle notifiche:** annuncio sopra soglia, risposta di un'azienda, sollecito da fare, chiave
non valida o credito basso, ricerca finita con errori, documento analizzato, tetto di spesa vicino
(80%). Nuovo campo `notify_events: dict[evento, {app: bool, email: bool}]`; email solo se un account è
collegato, altrimenti la colonna è spenta con la spiegazione.

### 8.3 Dove finisce ogni campo di oggi (nulla va perso)

| Oggi | Campo | Nuova sezione › gruppo |
|---|---|---|
| Provider AI | collegamenti, `monthly_budget_eur` | Chiavi API › Provider AI |
| Ruoli AI | livello; modello per ruolo; prompt e skill | IA › Livello; IA › Ruoli (§7); IA › Avanzate |
| Email candidature | indirizzo, password per le app, SMTP, IMAP | Candidature › Email (anche da Connettori) |
| Ricerca e candidature | `score_threshold` | Ricerca › Valutazione |
| 〃 | `search_every_hours`, `discovery_every_days` | Ricerca › Frequenze |
| 〃 | `followup_days`, `daily_apply_cap`, `min_apply_score`, `portals` | Candidature › Limiti e portali |
| 〃 | `stale_days`, `stale_malus`, `repost_count`, `repost_malus`, `requirement_cap`, `minimi_malus`, `protected_bonus` | Ricerca › Avanzate «Annunci affidabili» |
| 〃 | `keyword_cap`, `style_max_rewritten`, `style_max_length_delta`, `privacy_clause` | Candidature › CV e lettere (i primi tre in Avanzate) |
| 〃 | `notify_above_threshold`, `weekly_summary_email`, `ai_weekly_comment` | Notifiche |
| 〃 | `spont_mode`, `spont_auto_find` | Candidature › Spontanee |
| 〃 | `experiments_enabled` | Candidature › Esperimenti |
| Backend senza interfaccia | `spont_daily_cap`, `spont_followup_days`, `spont_recontact_months`, `spont_radius_km` | Candidature › Spontanee (Avanzate) |
| 〃 | `exp_min_n`, `exp_threshold`, `exp_cap` | Candidature › Esperimenti (Avanzate) |
| 〃 | `places_monthly_cap`; chiavi `api:google_places`, `api:reddit` | Ricerca › Chiavi; Chiavi API › Aziende e reputazione |
| Fonti annunci | `moderate_rate`, `confirm_cost`, `respect_robots`, `blocked_list` | Ricerca › Regole di lettura |
| Connettori e plugin | connettori, plugin `.zip` | Connettori e plugin |
| Assistente | modalità sviluppatore | Avanzate |
| Account, Password, Elimina | (testi in italiano, Fase 4) | Account e sicurezza |
| Annunci (`SourcesPanel`) | chiavi Adzuna, Jooble, Tavily | Chiavi API › Annunci e ricerca web; in Annunci resta lo stato delle fonti con il link «Gestisci» |
| Barra laterale | tema | Generale (il pulsante rapido resta come scorciatoia) |
| — (solo `VaultGate`, wizard) | cassaforte | Account e sicurezza |
| — (`api/routes/backup.py`) | backup e ripristino | Generale › Dati e backup |

I campi interni (`spont_last_auto_find`, `spont_paused_until`, `places_usage`, `default_variants`,
`default_send_window`) non si mostrano: li gestiscono le rispettive pagine.

### 8.4 Permessi

- **Amministratore:** vede e modifica tutto.
- **Non amministratore:** vede Generale (tema), Account e sicurezza (il proprio account), Notifiche (le
  proprie), Connettori remoti propri; le altre sezioni sono **in sola lettura** con «Le modifica
  l'amministratore». Le sezioni Utenti e backup non compaiono. Il backend resta la difesa (403), e un
  403 non fa uscire l'utente (Fase 5).

### 8.5 Mobile (< 768 px)

Il menu laterale diventa un **elenco a tutta larghezza** (pagina «Impostazioni» con le 8 voci); toccata
una voce si apre la sezione con «‹ Impostazioni» in alto. La ricerca resta in cima all'elenco. Le tabelle
diventano schede impilate; lo stato di salvataggio si sposta sotto il titolo.

## 9. Preferenze con le tendine (Fase 1, primo uso)

In `/preferenze` i campi a testo diventano CatalogPicker; i dati salvati restano stringhe (nessuna
migrazione obbligatoria: i valori vecchi si mostrano come «personalizzato» se non trovati).

| Campo | Catalogo | Modo |
|---|---|---|
| Ruoli che mi interessano / che NON mi interessano | `ruoli` (ESCO) | multipla, valore personalizzato, «Cerca con il sistema» (solo ricerca locale estesa) |
| Zona (comune) | `comuni` | singola, il raggio si attiva solo con un comune scelto |
| Settori preferiti / esclusi | `settori` | multipla |
| Aziende escluse | nessun catalogo: testo con etichette | multipla, solo valori personalizzati |

Primo uso: nel wizard, provider (`provider`) e modello consigliato; il server email da `preset_email`.

## 10. Dati e componenti

- **Backend:** modulo `catalog/` (`registry.py`, `routes` in `api/routes/catalog.py`, `proposals.py`);
  file `catalog/providers.yaml`, `portals.yaml`, `connectors.yaml`, `plugins.yaml`; ruolo
  `roles/esploratore/`; adattatore `jobs/sources/jobspy/`; tabella `CatalogProposal` (tipo, dati JSON,
  fonte, stato, `created_at`) con migrazione; campi `AppSettings.system_search_monthly_cap_eur`,
  `notify_events`; route di reset per sezione; `GET /backup` (elenco); `catalog/keys.yaml`, `core/keys.py`,
  tabelle `ServiceKey` e `RoleConfig`, campo `KeyStatus.offers`, `RoleSetting.fallback`, campi `label` e
  `group` nei `role.yaml`, `roles/sviluppatore/role.yaml`; route `/keys`, `/ai/configs`, `/ai/roles/reset`.
- **Frontend:** `components/ui/{popover,command,switch,accordion,toggle-group,collapsible}.tsx`;
  `components/Common/CatalogPicker.tsx`, `SystemSearchRow.tsx`, `ProposalCard.tsx`;
  `routes/_layout/settings.$section.tsx`; `components/Settings/` un file per sezione
  (`GeneralSection`, `SecuritySection`, `AiSection`, `JobSearchSection`, `ApplicationsSection`,
  `ConnectorsSection`, `NotificationsSection`, `AdvancedSection`) più `SettingsSearch.tsx`,
  `SaveStatus.tsx`, `ResetDefaults.tsx`, `settingsIndex.ts` (indice della ricerca); `KeysSection.tsx`,
  `KeyRow.tsx` (riga espandibile con modelli o servizi), `RolesSection.tsx` riscritta con
  `RoleModelRow.tsx` e `RoleConfigSelect.tsx`.

## 11. Casi limite

| Caso | Comportamento |
|---|---|
| Catalogo vuoto o file mancante | tendina con «Elenco non disponibile: scrivi il valore»; nessun errore 500 |
| Profilo vuoto | le Preferenze si aprono con tendine vuote; «Cerca con il sistema» non usa il profilo |
| Nessuna chiave AI | «Cerca con il sistema» fa solo la ricerca locale e web e mostra link; la riga lo dice |
| Nessuna chiave di ricerca web | si usa `ddgs`; se anche quello fallisce, «Ricerca web non disponibile» |
| Offline | cataloghi locali funzionanti (sono file); ricerca di sistema «Sei offline»; stato «Non salvato» con «Riprova» |
| Tetto di spesa raggiunto o 0 € | solo passi gratuiti, messaggio con link al tetto |
| Valore vecchio non nel catalogo | mostrato come «personalizzato», mai cancellato |
| Cassaforte chiusa | i campi segreti mostrano «Sblocca la cassaforte per modificarli» |
| Utente non amministratore | sola lettura e 403 gestito senza uscire |
| Proposta già esistente in libreria | non si duplica: si apre la voce esistente |
| Nessuna chiave salvata | Chiavi API: «Nessuna chiave: aggiungine una»; Ruoli: il selettore dice «Aggiungi una chiave per scegliere un modello» e i ruoli restano su «Automatico» |
| Chiave salvata mai verificata | modelli presi dal catalogo con l'etichetta «non verificati» |
| Modello scelto sparito dopo una nuova verifica | il ruolo va in riserva (§7.4) e la riga lo dice |
| Due chiavi con lo stesso nome | il nome riceve « 2»; i nomi restano unici per servizio |
| Configurazione con nome vuoto | si propone «Configurazione 1»; nessun campo obbligatorio |

## 12. Privacy e sicurezza

- Nessun testo verso un provider cloud senza `pseudonymize()`; i risultati web passano da
  `sanitize_external()` e sono dati.
- Le chiavi e le password dei connettori stanno solo nella cassaforte e non tornano al frontend.
- Nessun connettore, plugin o fonte si attiva da solo; quelli contrari ai termini sono spenti con
  avviso e la loro accensione va nell'audit.
- I connettori locali (comando) restano solo per l'amministratore, con il comando mostrato per intero.

## 13. Test

Provider AI finti (`backend/tests/fakes/`), ricerca web finta, nessun token.
- **Registro:** ogni tipo risponde con dati finti; ricerca senza accenti e per sinonimi; `limit`; file
  mancante → pagina vuota; nessun elenco di provider o portali duplicato nei sorgenti.
- **`connectors.yaml`:** schema valido; le voci con `termini` sono `spento`; i campi `segreto` non
  tornano nella risposta.
- **Cerca con il sistema:** tetto rispettato (spesa da `AiCall` finte); `sanitize_external` e
  `pseudonymize` chiamati (spia sul provider finto: nessun dato del profilo); proposta accettata →
  voce spenta; scartata → non ripresentata; senza provider AI → solo link.
- **Chiavi:** dopo «Verifica» e «Salva» `KeyStatus.offers` contiene modelli o servizi; «Verifica di
  nuovo» segna i modelli spariti e i nuovi; più chiavi dello stesso servizio, `get_key` prende la prima
  funzionante; migrazione dei vecchi `api:*` (dati finti); nessun `"api:` scritto a mano fuori da
  `core/keys.py`; `GET /keys` non restituisce segreti.
- **Ruoli:** `GET /ai/roles` con nome e gruppo italiani; modello senza capacità richiesta → avviso;
  costo oltre 3× → avviso; «Tutti al consigliato»; configurazioni: salva, attiva, rinomina, elimina,
  «Consigliata» non eliminabile, chiave eliminata → ruolo in automatico; riserva con le tre scelte
  (budget finito, 401, nessun locale con `solo_locali`), avviso una volta al giorno.
- **Impostazioni:** reset per sezione tocca solo i suoi campi; `notify_events` vuoto valido; ogni
  campo con valore vuoto non rompe nulla; 403 per non amministratore.
- **Frontend (unità):** CatalogPicker singolo/multiplo, tastiera, valore personalizzato, stati vuoto,
  caricamento, errore; indice della ricerca copre ogni campo della tabella §8.3.
- **E2E (API simulate):** scelta di un comune e di due ruoli nelle Preferenze; ricerca «tetto» nelle
  Impostazioni → campo evidenziato; aggiunta di Gmail dalla libreria con «Verifica» simulata; JobSpy
  chiede conferma; «Cerca con il sistema» → scheda di proposta → «Aggiungi» → voce spenta; vista
  mobile del menu; aggiunta di una chiave AI → riga espansa con i modelli; scelta di un modello per un
  ruolo con avviso di capacità; salvataggio e cambio di configurazione.

## 14. Fuori ambito (per ora)

- Accesso OAuth (Gmail, Microsoft) e connettori che lo richiedono.
- Altre lingue dell'interfaccia; esportazione completa dei dati; cambio della master password.
- Plugin con codice eseguibile; aggiornamento automatico della libreria da internet.
- Tema scuro progettato (resta quello di shadcn).
- Notifiche push o su telefono.

## 15. Punti da confermare

1. Nuovo modulo backend `catalog/` (non è nell'elenco dei moduli di CLAUDE.md): va aggiunto lì.
2. JobSpy come **fonte integrata** portata in `jobs/sources/` (non un connettore MCP).
3. Tetto predefinito di «Cerca con il sistema»: 1 €/mese.
4. Fonti per profilo dentro Impostazioni (profilo attivo dall'intestazione), con Annunci che mostra solo
   lo stato.
5. Il pulsante del tema resta anche nella barra laterale come scorciatoia.
6. «Chiavi API» come **sottovoce del menu sotto «Intelligenza artificiale»** (le 8 sezioni restano 8),
   con i soli riepiloghi in IA e Ricerca annunci.
7. Nuovo ruolo `esploratore` e `role.yaml` per `sviluppatore` (oggi solo `system.md`), così i ruoli
   configurabili diventano 14.
8. Scelta della riserva per ruolo (§7.4) con tre opzioni; predefinito «Usa il consigliato».
