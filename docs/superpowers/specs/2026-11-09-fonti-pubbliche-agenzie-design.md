# Fonti pubbliche e agenzie — Specifica di design

Miglioramento delle fonti (7.1 di `2026-11-08-searchjob-design.md`), da integrare dopo lo
sviluppo iniziale. Nasce dalla ricerca del 2026-11-09 (concorrenti e mercato italiano).
I punti marcati **(da verificare)** vanno confermati in implementazione prima di abilitare la fonte.

## 1. Obiettivo

Aggiungere fonti italiane lecite e gratuite oggi non coperte: concorsi pubblici, agenzie per il
lavoro, SIISL; gestire le categorie protette (L. 68/99) e gli obblighi del Supporto Formazione e
Lavoro.

## 2. Concorsi pubblici

### 2.1 inPA (adattatore `inpa`)
- inPA non ha API né RSS pubblici. Il `robots.txt` indica la sitemap pubblica
  `https://www.inpa.gov.it/sitemap-bandi.xml` (circa 1.800 URL di bandi, verificata il 2026-11-09).
- Una volta al giorno si scarica la sitemap e si individuano i nuovi `concorso_id`.
- Il dettaglio del bando è caricato via JavaScript da `portale.inpa.gov.it`. Si legge il dettaglio
  con Playwright (render della pagina pubblica), non chiamando direttamente API interne non
  documentate. Se il render fallisce, l'annuncio entra con titolo e link e il testo
  "dettagli sul sito inPA".
- Campi: ente, profilo, numero posti, sede, titolo di studio richiesto, scadenza, link.
- Il punteggio usa il titolo di studio come **requisito bloccante** (vedi spec "Annunci affidabili").

### 2.2 Gazzetta Ufficiale, 4ª Serie Speciale (adattatore `gu_concorsi`)
- Uscite martedì e venerdì; feed RSS per serie dichiarato nelle FAQ ufficiali
  **(da verificare: URL esatto del feed)**.
- Uso: controllo incrociato con inPA e bandi locali non presenti su inPA. Deduplica con inPA
  tramite ente + titolo + scadenza.
- Se il feed non esiste, la fonte non si abilita (nessuno scraping della Gazzetta).

## 3. Agenzie per il lavoro (adattatore `agency_jsonld`)

- Un solo adattatore generico: sitemap dell'agenzia → pagine di dettaglio → `JobPosting` JSON-LD
  (riusa `sources/jsonld.py`).
- Configurazione per agenzia in `jobs/data/agencies.yaml`: nome, URL della sitemap, filtri sui
  percorsi, percorsi vietati da `robots.txt`.
- Verificati il 2026-11-09: **Randstad** (sitemap index, JSON-LD con `baseSalary`; `robots.txt`
  vieta `/job-redirect/` e gli URL dei filtri) e **Gi Group** (`offerte-sitemap.xml`, JSON-LD).
- **Adecco, Manpower, Umana, Openjobmetis (da verificare):** senza JSON-LD nei controlli fatti;
  si aggiungono solo se una verifica lo trova, altrimenti restano coperte dagli avvisi email.
- Si filtrano le pagine per zona e ruolo **prima** di scaricarle quando l'URL lo consente;
  ritmo moderato e interruttori della spec "Fonti intelligenti" § 8.
- `baseSalary` alimenta i controlli di stipendio della spec "Annunci affidabili".

## 4. SIISL

- SIISL è aperta a tutti dal 18/12/2024 (accesso SPID/CIE/CNS), è un'app JavaScript senza API.
  **Non si legge in automatico.**
- **Annunci:** guida per attivare le notifiche email di SIISL verso la cartella IMAP; l'adattatore
  `email_alert` riceve un parser per il formato SIISL. Collegamento diretto alla pagina SIISL.
- **Promemoria SFL:** nel Profilo, campo facoltativo "Ricevo il Supporto Formazione e Lavoro"
  (sì/no) con la data dell'ultima conferma. Se attivo, un promemoria nella sezione Candidature
  avvisa 7 giorni prima della scadenza dei 90 giorni per la conferma su SIISL
  **(da verificare: regole aggiornate su periodicità e rinnovo del patto di attivazione)**.

## 5. Categorie protette (L. 68/99)

- **Profilo:** campo facoltativo "Iscritto alle categorie protette" (art. 1 / art. 18 /
  non indicato). È un **dato sensibile**: cifrato come i documenti d'identità, mai inviato al
  cloud, mai inserito nel CV o nelle lettere senza conferma esplicita per singola candidatura.
- **Annunci:** riconoscimento locale (regole, senza AI) delle diciture "riservato L. 68/99",
  "art. 1", "art. 18", "categorie protette"; etichetta sull'annuncio.
- **Punteggio:** se il campo è vuoto o "non indicato", gli annunci riservati restano visibili senza
  bonus né malus; se indicato, ricevono un bonus configurabile (default +10) e quelli riservati a
  un articolo diverso sono segnalati come non compatibili.
- **Guida:** pagina di aiuto sull'iscrizione al collocamento mirato presso il CPI (serve la DID),
  con link al portale regionale.

## 6. Componenti

| File (`backend/searchjob/jobs/`) | Responsabilità |
|---|---|
| `sources/inpa.py` | sitemap, nuovi id, render del dettaglio |
| `sources/gu_concorsi.py` | feed RSS 4ª serie, deduplica con inPA |
| `sources/agency_jsonld.py` | sitemap + JSON-LD per agenzia |
| `data/agencies.yaml` | configurazione delle agenzie |
| `sources/email_alert.py` | nuovo parser per le email SIISL |
| `protected.py` | riconoscimento diciture L. 68/99 |

Altri moduli: `profiles` (campi SFL e categorie protette, con cifratura del secondo),
`applications` (promemoria SFL).

## 7. Errori

| Caso | Comportamento |
|---|---|
| Sitemap inPA o agenzia non disponibile | fonte in errore con messaggio; si riprova alla ricerca successiva |
| Render del bando fallito | annuncio con titolo e link, "dettagli sul sito inPA" |
| Feed GU inesistente | fonte non abilitata |
| `robots.txt` cambia e vieta | fonte disattivata con avviso (salvo interruttore spento) |
| Campi SFL o L. 68/99 vuoti | nessun promemoria, nessun bonus; nulla si rompe |

## 8. Test

Fixture salvate (sitemap, pagine di dettaglio, JSON-LD, email SIISL, feed RSS), nessuna rete.
- inPA: nuovi id, render fallito, deduplica con GU.
- Agenzie: JSON-LD con e senza `baseSalary`, percorsi vietati esclusi.
- SIISL: parser email; promemoria a 83 giorni; campo vuoto.
- L. 68/99: diciture riconosciute, falsi positivi (es. "articolo 18" in altri contesti),
  dato mai presente nei testi verso il provider finto, bonus con campo vuoto/indicato.
- Prova manuale documentata su inPA e su una agenzia prima di abilitare.
