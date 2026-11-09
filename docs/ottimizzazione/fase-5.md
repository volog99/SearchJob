# Fase 5 — Estensioni: consumo e ottimizzazioni

Esecuzione «Diretta» (executing-plans) del piano `2026-11-09-fase-5-estensioni.md`, una PR per milestone.

## Milestone A — Annunci affidabili (Task 1–6, PR #35)
Consumo nella finestra precedente alla compattazione (non separabile per task). Tentativi ripetuti:
- soglia di esenzione dell'addizionale comunale scambiata per franchigia (regola n. 48);
- la tabella dei minimi è arrivata da un subagente di ricerca, l'unico della milestone.

**Spreco grave trovato prima dell'unione:** `.gitignore` con `data/` escludeva `backend/searchjob/jobs/data/`,
quindi le regole YAML non erano mai entrate in git e i test passavano solo in locale (regola n. 49).
- **Ottimizzazione:** `scripts/check.sh` ora fallisce se un file del codice è ignorato.
- **Verifica:** test su un clone pulito; i 7 test devmode falliti lì erano dovuti solo al clone sotto `/tmp`,
  nascosta da bubblewrap.

## Milestone B — Fonti intelligenti (Task 7–15, PR #37)
Finestra misurata con `scripts/token_audit.py`: circa 134k token, 227 chiamate, nessun subagente.

| Voce | Token | Note |
|---|---|---|
| Codice nuovo (input Write e heredoc) | circa 73k | 9 task: circa 2.600 righe tra backend, frontend e test |
| Lettura codice (uscite Bash) | circa 39k | 95 letture, circa 410 token l'una (outline, `sed -n` mirati, `grep`) |
| Test, lint, mutazioni | circa 6,5k | 61 esecuzioni, circa 106 token l'una (`tail -1`, `grep` sugli esiti) |
| PR (crea, pronta, unisci) | circa 1k | nessuna iscrizione agli eventi: la PR si unisce subito |

Riuso: ats-scrapers (catalogo API, slug sicuro), crawl4ai (riduzione HTML, prompt delle ricette),
email-scraper (simboli offuscati), più le idee di Scrapling `relocate` e anansi. Le nuove dipendenze sono
parsel, phonenumbers e xlsxwriter.

### Tentativi ripetuti e sprechi
- **`mutate.sh` senza `--`:** due mutazioni risultavano «non rilevate» per errore di sintassi; rilanciate.
- **Due mutazioni davvero non rilevate:**
  - selettore con `<` senza `>`;
  - lista di link scambiata per lista annunci nella riparazione.

  Hanno portato a due test nuovi: la mutazione trova buchi veri, va tenuta.
- **Dati di test troppo simili** per la deduplica (soglia 0,9): un tentativo. I dati finti devono
  somigliare ai dati veri (stessa lezione della regola n. 48).
- **E2E con `uncheck()` su un interruttore che chiede conferma** (regola n. 50).
- **Schema di un ruolo AI unico:** la skill del Cacciatore che produce un altro tipo di risposta richiede un
  campo facoltativo nello schema. Da sapere prima di scrivere nuove skill (ricette, recensioni).

### Ottimizzazioni applicate
- Le fixture HTML si scrivono con una funzione bash in un solo comando: niente file scritti uno per uno.
- Si legge solo la parte del pacchetto da riusare (`grep` delle URL e delle chiavi), mai il pacchetto intero.
- Si legge la guida di stile arrivata su `main` prima della PR: ha evitato una PR di sole correzioni
  grafiche.

## Milestone C — Fonti pubbliche e agenzie (Task 16–19, PR #38)
Circa 56k token e 105 chiamate (differenza della finestra rispetto alla fine della milestone B),
nessun subagente.
- **Verifica su dati reali prima del codice:**
  - sitemap e pagina inPA, feed GU, robots e JSON-LD di 5 agenzie, con `curl` e uscita ridotta;
  - fixture ricavate dai file reali e ridotte ai campi utili (regola n. 48);
  - ha evitato due errori: Playwright per inPA non serviva e i PDF sono chiusi da robots.
- **Tentativi ripetuti:**
  - due test vecchi elencavano le fonti predefinite: aggiornati a ogni nuova fonte (3 volte);
  - una mutazione non rilevata perché i percorsi vietati erano già esclusi dal pattern degli annunci;
  - un'altra non rilevata perché il caso «non indicato» controllava solo il malus.
- **Spreco evitato:** l'E2E «doppio click», fallito in due milestone, era un difetto vero dell'interfaccia
  (due richieste). Rilanciarlo avrebbe nascosto il problema (regola n. 51).
- **Ottimizzazione:** `fetch_response` separato da `fetch_page`, per riusare robots e ritmo anche per i
  file binari (PDF).

## Milestone D — CV e colloqui (Task 20–23, PR #39)
Circa 62k token e 109 chiamate, nessun subagente.
- **Tentativi ripetuti:**
  - simplemma sbaglia alcuni singolari («inventario» → «inventariare»): si confrontano parola e lemma;
  - associazione domanda → storia: due correzioni (verbi generici e radici di 6 lettere);
  - un test «browser», escluso da `quick.sh`, rotto dalla lettura delle impostazioni: trovato solo da
    `check.sh` (regola n. 52);
  - un ordine di importazioni: un controllo completo in più.
- **Mutazioni non rilevate e corrette:**
  - termine di più parole accettato a metà;
  - storie non confermate (il test non le metteva in concorrenza).
- **Difetto trovato rileggendo:** la sovrapposizione delle date confrontava solo coppie vicine.
- **Regola nuova sulla lingua:** su richiesta dell'utente, anche le descrizioni dei comandi sono in
  italiano.

## Milestone E — Candidature spontanee (Task 24–28, PR #40)
Circa 85k token e 120 chiamate (la milestone più grande), nessun subagente.
- **Tentativi ripetuti:**
  - nomi duplicati dei modelli Pydantic nel client generato (regola n. 53);
  - `routeTree.gen.ts` non rigenerato per la pagina nuova (regola n. 54);
  - un'etichetta senza collegamento trovata solo dal lint completo;
  - la coda condivisa tra i test (regola n. 37, di nuovo: va svuotata nella fixture).
- **Decisioni che hanno risparmiato codice:**
  - annuncio tecnico per ogni candidatura spontanea: abbinamento delle risposte, stati e solleciti
    riusati senza modifiche;
  - tetto giornaliero con un'unica UPDATE con sottoquery, al posto di lock applicativi.
- **E2E scritti con le API simulate:** passati al primo tentativo, nessun dato nel DB di sviluppo.

## Milestone F — Analisi dei risultati (Task 29–32, PR #41)
Circa 60k token e 90 chiamate, nessun subagente.
- **Riuso a costo quasi zero:**
  - GrowthBook (`fnv1a32`, `gbhash`, `chooseVariation`): 20 righe lette con `grep`;
  - formula di Evan Miller: 10 righe, verificate con il caso simmetrico (P = 0,5).
- **Tentativi ripetuti:**
  - nome di tabella già usato (`proposal`), quindi `insight_proposal`;
  - `uuid` passato come stringa a `session.get`;
  - record degli esperimenti rimasti tra un test e l'altro (regola n. 37: pulizia anche dopo il test).
- **Mutazioni non rilevate:** 3, tutte su test che non mettevano in concorrenza il caso giusto
  (proposte sotto le 15 candidature, differenza piccola tra fasce, commento spento senza provider).
  Rimedio fisso: per ogni condizione di uscita anticipata il test crea la situazione in cui, senza quel
  controllo, il risultato cambierebbe.

## Milestone G — Dashboard (Task 33–35, PR #42)
Circa 55k token e 85 chiamate, nessun subagente.
- **Spreco più grande:**
  - il lint del frontend lanciato con l'uscita nascosta, e `quick.sh` che non falliva: l'errore è
    emerso solo nel controllo completo (regola n. 55, `quick.sh` corretto);
  - lo spostamento di `/` ha rotto 10 E2E che controllavano la pagina dopo il login (regola n. 56).
- **CLI interattivo** (`shadcn add chart`): ha chiesto di sovrascrivere `card.tsx` e il comando è
  scaduto. Rimedio: `yes n | bunx shadcn add …`.
- **Riuso:** `check_requirement` (T3) e `outcome` (T29) per il confronto ✓/✗/? e per l'imbuto, senza
  codice nuovo.

## Milestone H — Prove reali, documentazione e revisione finale (Task 36)
- **Revisione finale:** 3 revisori in parallelo su pacchetti separati (A1 fonti e annunci, A2 CV, candidature
  e profilo, B aziende, risultati e dashboard): 548k token di subagenti, 125 chiamate, 4–7 minuti ciascuno.
  Il pacchetto unico (1,2 MB) era troppo grande per un solo revisore; diviso per modulo ha funzionato.
- **Esito:** 1 Critical, 25 Important (uno in comune tra due revisori), 23 Minor.
  - Tutti i Critical e gli Important sono corretti in un solo passaggio, ciascuno con un test rosso → verde.
  - I Minor sono rinviati.
  - Sono serviti 10 commit e circa 110 chiamate.
- **Cause ricorrenti (regole 57–61):**
  - ora UTC al posto dell'ora italiana;
  - regole su testo libero applicate a citazioni e piè di pagina;
  - divieti messi in alcuni percorsi e non nel punto unico di lettura;
  - Annulla che ripristinava un dizionario intero;
  - query N+1.
- **Spreco:** tre test vecchi verificavano proprio il comportamento difettoso (pausa SMTP, prima chiamata
  dell'endpoint, fascia in UTC), quindi è servito un giro in più per aggiornarli. Un test che fissa un
  comportamento discutibile va scritto con un commento sul perché.
- **Ottimizzazioni applicate:**
  - revisione divisa per modulo fin dall'inizio, quando il diff supera circa 300 KB;
  - `scripts/mutate.sh` per verificare i test scritti insieme al codice.

## Totali della Fase 5
36 task in 8 milestone (PR #35, #37–#42 e la PR finale).
- Il lavoro diretto delle milestone B–G è stato di circa 450k token misurati (la A non è stata misurata), più circa 550k di subagenti per la revisione finale.
- Lo spreco ricorrente è stato scoprire tardi gli errori di integrazione: lint nascosto, E2E sulla
  route spostata, test «browser».
- Le contromisure ora sono in `quick.sh` e nelle regole 52–56.
