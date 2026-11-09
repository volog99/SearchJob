# Fonti intelligenti — Specifica di design

Estensione della sezione 7.1–7.2 di `2026-11-08-searchjob-design.md` (modulo `jobs`).
Da integrare dopo lo sviluppo iniziale; dove questo documento e lo spec principale divergono,
vale questo documento per le parti che descrive.

## 1. Obiettivo

Premendo **"Trova fonti"** nella sezione Annunci, SearchJob:
1. cerca sul web i siti di annunci adatti al profilo e alle preferenze;
2. per ogni sito sceglie il modo migliore e lecito di leggerlo;
3. valuta la reputazione di ogni fonte dalle recensioni online (voto 1–10);
4. impara a leggere i siti senza API con una **ricetta** riusabile, così le letture successive non
   consumano token;
5. estrae da ogni annuncio i dati standard e soprattutto i **contatti**;
6. permette di esportare gli annunci proposti in Excel/CSV.

Criteri di successo:
- una ricerca mostra fino a 20 fonti con tipo di lettura, voto, pertinenza e costo stimato;
- nessun token speso senza conferma dell'utente (salvo interruttore spento, § 8);
- una fonte con ricetta valida si legge ogni giorno senza AI;
- la maggior parte degli annunci proposti ha almeno un canale di contatto o il link al form.

## 2. Metodi di lettura (in ordine di preferenza)

| # | Metodo | Costo AI | Note |
|---|---|---|---|
| 1 | **API ufficiale** con chiave | 0 | l'utente ottiene la chiave seguendo la guida; chiave nella Cassaforte |
| 2 | **Endpoint pubblico** usato dal sito stesso | 0 | JSON caricato dalla pagina, anche con chiave pubblica di sola ricerca pensata per il browser (es. Algolia). Mai chiavi segrete, mai login aggirati |
| 3 | **JSON-LD / ATS noti** | 0 | già esistenti (`sources/jsonld.py`, `sources/ats/`) |
| 4 | **Ricetta dal layout** | una tantum | § 4 |
| 5 | **Avviso email** | 0 | per i portali che vietano la lettura (§ 3.4); usa l'adattatore `email_alert` esistente |

L'estrazione con AI a ogni lettura (`sources/extract_ai.py`) resta solo come ripiego temporaneo
quando una ricetta è "Da aggiornare" e l'utente non ha ancora confermato la riscrittura; con la
conferma del costo accesa, anche questo ripiego richiede conferma.

Vietato in ogni caso: usare chiavi API private o esposte per errore, aggirare login o captcha,
compilare in automatico registrazioni ai servizi.

## 3. Flusso

### 3.1 Fase 1 — Ricerca ("Trova fonti")
1. Query dal profilo e dalle preferenze come oggi (ruoli, sinonimi ESCO, zona). Con profilo vuoto
   le query sono generiche e la pertinenza è "n.d.".
2. Ricerca web (backend esistente in `websearch.py`).
3. **Classificazione senza AI** di ogni sito:
   - `robots.txt`, termini e lista dei portali che vietano la lettura → eventualmente "solo avviso email";
   - catalogo delle API ufficiali e link "API"/"developers" nel sito → "API ufficiale";
   - JSON-LD, ATS noti, endpoint JSON osservati nella pagina → "endpoint pubblico" / "JSON-LD/ATS";
   - altrimenti → "layout da imparare".
4. **Pertinenza** stimata in locale: annunci di prova (dove leggibili senza AI) o testo della pagina
   confrontati con ruoli e zona dell'utente.
5. **Conferma costo**: il software mostra la stima dei token per la valutazione delle recensioni
   e chiede conferma.
6. **Recensioni** per le prime 20 fonti per pertinenza (§ 5).
7. Tabella **"Siti trovati"** (§ 6).

### 3.2 Fase 2 — Attivazione ("Attiva selezionati")
- **API ufficiale:** scheda con i passi e il link di registrazione; l'utente incolla la chiave.
- **Endpoint pubblico / JSON-LD / ATS:** attivazione immediata.
- **Layout da imparare:** l'AI scrive la ricetta (§ 4), la prova su 2–3 annunci, l'utente vede
  l'anteprima dei campi (contatti compresi) e conferma.
- **Solo avviso email:** guida passo passo: link al portale già compilato con i criteri
  dell'utente, indirizzo IMAP da usare, cartella in cui arriveranno gli avvisi.

### 3.3 Fase 3 — Uso quotidiano
La ricerca giornaliera (7.3 dello spec principale) usa le fonti attive. La validazione della
ricetta avviene a ogni lettura (§ 4.3). Una fonte "Da aggiornare" resta in pausa e l'utente riceve
un avviso con il costo stimato della riscrittura; la riscrittura parte solo dopo la conferma.

### 3.4 Portali che vietano la lettura
Lista in `jobs/data/blocked_portals.yaml` (Indeed, LinkedIn, InfoJobs, Monster, Glassdoor…).
Vengono proposti come fonte "via avviso email" con la guida della Fase 2.

## 4. Ricetta di lettura

### 4.1 Formato (JSON, validato con Pydantic)
```json
{
  "version": 1,
  "start_url": "https://esempio.it/lavora-con-noi?q={query}&loc={location}",
  "render": "http",            // "http" | "browser" (Playwright, per pagine costruite in JS)
  "list_item": "article.job-card",
  "fields": {
    "title":    {"css": "h2 a", "attr": "text"},
    "company":  {"css": ".company", "attr": "text"},
    "location": {"css": ".place", "attr": "text"},
    "url":      {"css": "h2 a", "attr": "href"},
    "date":     {"css": "time", "attr": "datetime"}
  },
  "detail": {                  // facoltativo: pagina del singolo annuncio
    "fields": {
      "description": {"css": ".job-body", "attr": "html"},
      "email":       {"css": "a[href^='mailto:']", "attr": "href"},
      "phone":       {"css": "a[href^='tel:']", "attr": "href"},
      "contact_name":{"css": ".recruiter-name", "attr": "text"},
      "apply_url":   {"css": "a.apply", "attr": "href"}
    }
  },
  "pagination": {"next": "a[rel=next]", "max_pages": 3}
}
```
Solo selettori CSS e attributi: la ricetta **non contiene codice eseguibile**. Ogni campo è
facoltativo tranne `title` e `url`.

### 4.2 Apprendimento (`recipe_learn.py`)
1. Si scarica la pagina (HTTP; se vuota, Playwright) e si riduce l'HTML (rimozione script, stili,
   attributi inutili) per contenere i token.
2. Il Cacciatore, con la skill `roles/cacciatore/skills/recipe.md`, produce la ricetta.
3. Validazione su schema; prova su 2–3 annunci; se fallisce, un solo nuovo tentativo con l'errore
   come feedback. Se fallisce ancora: fonte proposta come "solo avviso email" o scartata, con motivo.
4. Anteprima all'utente e conferma.

Il testo inviato al provider è HTML pubblico del sito, non dati dell'utente; passa comunque da
`privacy.pseudonymize()` come ogni testo diretto a un provider cloud.

### 4.3 Validazione continua
A ogni lettura: la ricetta è valida se almeno l'80% degli elementi estratti ha `title` e `url`
e se la lista non è vuota per due letture consecutive. Altrimenti stato "Da aggiornare".

## 5. Recensioni e reputazione

### 5.1 Raccolta (`reviews.py`)
- **Ricerca web:** query "<sito> recensioni", "<sito> opinioni", "<sito> truffa"; si salvano gli
  estratti dei risultati.
- **Reddit:** API ufficiale (chiave nella Cassaforte), ricerca del nome del sito.
- **Pagine di forum e blog** trovate dalla ricerca, lette solo se `robots.txt` e termini lo
  consentono. Trustpilot e Google Recensioni non si leggono (termini).

Le recensioni si deduplicano (testo simile) e si tengono le **ultime 50** per dominio.
Se una fonte di recensioni non è disponibile si continua con le altre.

### 5.2 Voto (`reputation.py`)
Il Cacciatore, con la skill `roles/cacciatore/skills/reviews.md`, legge le recensioni di una fonte
e restituisce:
- **voto 1–10** sui criteri: annunci veri / truffe, annunci aggiornati, risposte delle aziende,
  facilità d'uso;
- **giudizio** in una riga;
- **tono** di ogni recensione (positivo / neutro / negativo).

Con meno di 5 recensioni il voto è "n.d." (nessuna chiamata AI). Recensioni e voto restano in
cache 30 giorni per dominio. Le recensioni passano da `pseudonymize()` (possono contenere nomi).

## 6. Interfaccia

**Annunci → Fonti → "Trova fonti"**: tabella "Siti trovati", massimo 20 righe.

| Colonna | Contenuto |
|---|---|
| Nome | dominio e nome del sito |
| Tipo di lettura | API ufficiale / Endpoint pubblico / JSON-LD-ATS / Layout da imparare / Solo avviso email |
| Voto | 1–10 o "n.d.", ordinabile; accanto il pulsante **"Recensioni"** |
| Pertinenza | stima 0–100 o "n.d.", ordinabile |
| Giudizio | una riga |
| Costo | token stimati per attivarla (0 per i metodi senza AI) |
| ☐ | selezione per "Attiva selezionati" |

**Pulsante "Recensioni"**: finestra con le ultime 50 recensioni dalla più recente: data, sito di
provenienza, estratto, tono, link all'originale.

**Stati di una fonte** (aggiunti a quelli esistenti): "Proposta", "Da aggiornare", "In attesa di
chiave", "Solo avviso email".

**Annunci proposti → "Scarica Excel/CSV"**: campi dello schema annuncio, contatti con origine e
link della fonte, link di ricerca LinkedIn, punteggio. Formati: `.xlsx` e `.csv`.

## 7. Contatti (`contacts.py`)

Per ogni annuncio:
1. **Dall'annuncio:** email (anche offuscate: "nome [at] dominio"), telefono (formati italiani),
   nome del referente, link al form di candidatura.
2. **Se manca l'email:** ricerca sul sito ufficiale dell'azienda (pagine "Lavora con noi",
   "Contatti", "Team") dell'indirizzo per le candidature e dei referenti HR pubblicati dall'azienda.
3. **LinkedIn:** non si legge. Si genera un link di ricerca già compilato
   ("HR Recruiter <azienda> <città>") che l'utente apre a mano.
4. Senza contatti: annuncio marcato "candidatura solo dal portale" con il link al form.

Ogni contatto registra tipo, valore, origine (annuncio / sito azienda), URL della fonte e data.
I dati dei referenti sono dati personali di terzi: restano solo in locale, servono solo alla
candidatura e si cancellano quando l'annuncio viene archiviato. Il filtro anti-truffa (7.4 dello
spec principale) usa anche questi dati (es. dominio email incoerente).

## 8. Impostazioni → Fonti annunci → Limiti

| Interruttore | Predefinito | Spegnimento |
|---|---|---|
| Ritmo moderato (una richiesta ogni pochi secondi per sito) | acceso | libero |
| Conferma del costo AI (ricette, recensioni, ripiego AI) | acceso | libero |
| Rispetto di `robots.txt` e dei termini | acceso | conferma con avviso + audit |
| Lista dei portali che vietano la lettura | acceso | conferma con avviso + audit |

Avviso per gli ultimi due: la lettura viola i termini del sito, con rischio di blocco dell'IP o
dell'account. La scelta (data, utente, interruttore) va nel registro di audit.

**Sempre attivi, senza interruttore:**
- blocco degli indirizzi di rete privata (`webpolicy.safe_get`): protegge i dispositivi locali;
- limiti delle API (Reddit, API ufficiali): superarli porta alla revoca della chiave.

## 9. Componenti

Tutto nel modulo `backend/searchjob/jobs/`; gli altri moduli usano solo la sua interfaccia pubblica.

| File | Responsabilità |
|---|---|
| `classify.py` | tipo di lettura di un sito, senza AI (evolve `discovery.classify_url`) |
| `api_catalog.py` + `data/api_catalog.yaml` | API ufficiali note: nome, link di registrazione, passi, adattatore |
| `data/blocked_portals.yaml` | portali che vietano la lettura, con la guida all'avviso email |
| `endpoint_probe.py` | endpoint JSON pubblici osservati nella pagina (Playwright); scarta login e chiavi segrete |
| `recipe.py` | schema della ricetta e motore di esecuzione senza AI |
| `recipe_learn.py` | generazione, prova e validazione della ricetta con l'AI |
| `contacts.py` | estrazione contatti, ricerca sul sito aziendale, link LinkedIn |
| `reviews.py` | raccolta, deduplica, ultime 50 recensioni |
| `reputation.py` | voto, giudizio, tono; cache 30 giorni |
| `export.py` | esportazione `.xlsx` / `.csv` |
| `limits.py` | lettura degli interruttori di § 8 |
| `sources/recipe_page.py` | adattatore `recipe_page` |
| `sources/public_endpoint.py` | adattatore `public_endpoint` |
| `sources/reddit.py` | client API Reddit (solo per le recensioni) |

Ruolo AI: il **Cacciatore** riceve le skill `recipe.md` e `reviews.md`; nessun prompt nel codice.
Prima di scriverle, controllare `docs/riuso/2026-11-08-progetti-open-source.md` (career-ops,
JobSpy `util.py` per le email).

## 10. Modello dati (SQLModel + migrazione Alembic)

- `SourceRecipe`: `source_id`, `recipe` (JSON), `version`, `created_at`, `status`
  (valida / da_aggiornare), `failures`.
- `SourceReputation`: `domain`, `score` (1–10 o null), `summary`, `review_count`, `updated_at`.
- `SourceReview`: `domain`, `origin_site`, `published_at`, `excerpt`, `tone`, `url`.
- `JobContact`: `job_id`, `kind` (email / phone / person / form), `value`, `origin`
  (annuncio / sito_azienda), `source_url`, `found_at`. Cancellazione a cascata con l'archiviazione
  dell'annuncio.
- Impostazioni: i quattro interruttori di § 8 nelle impostazioni dell'utente.

## 11. Errori

| Caso | Comportamento |
|---|---|
| Ricetta che non estrae più (§ 4.3) | stato "Da aggiornare", pausa, avviso con costo stimato |
| Ricetta generata non valida | un nuovo tentativo con feedback; poi "solo avviso email" o scarto con motivo |
| Endpoint che richiede login o chiave | fonte disattivata, nessun aggiramento |
| API ufficiale rifiuta la chiave | stato "errore" con il messaggio del sito |
| Reddit o pagina recensioni non disponibili | si continua con le altre fonti |
| Meno di 5 recensioni | voto "n.d.", nessuna chiamata AI |
| Profilo o preferenze vuoti | query generiche, pertinenza "n.d.", nulla si rompe |

## 12. Test

Tutti con provider finti (`backend/tests/fakes/`) e dati finti, nessun token.
- Pagine HTML e risposte JSON salvate come fixture, una per tipo di lettura.
- `classify.py`: ogni tipo, robots che vieta, portale bloccato, interruttori spenti.
- `recipe.py`: ricetta valida, selettori rotti → "Da aggiornare", paginazione, ricetta con codice
  o campi ignoti rifiutata.
- `recipe_learn.py`: output non valido → un solo nuovo tentativo.
- `contacts.py`: email offuscate, telefoni italiani, nessun contatto, ricerca sul sito aziendale,
  link LinkedIn.
- `reviews.py` / `reputation.py`: deduplica, limite 50, "n.d." sotto 5, cache 30 giorni.
- `export.py`: annuncio senza contatti, caratteri speciali.
- Limiti: blocco della rete privata non disattivabile; interruttori delicati richiedono conferma e
  scrivono l'audit.
- E2E: tabella "Siti trovati", ordinamento per voto e pertinenza, finestra "Recensioni",
  scarico Excel.
- Prova manuale documentata su almeno 3 siti reali prima di abilitare la funzione.

## 13. Fuori ambito
- Registrazione automatica ai servizi API.
- Lettura di LinkedIn, Trustpilot, Google Recensioni.
- Uso di chiavi API private o esposte.
- Ricette con codice eseguibile.
