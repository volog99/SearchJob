# Estrazione locale con NuExtract ed elenco fonti dell'utente — design

**Stato:** approvato dall'utente (03/12/2026). Ricerca di riuso: `docs/riuso/2026-12-03-ricerca-estrazione-locale.md`.
Elenco delle fonti: `2026-12-03-estrazione-locale-elenco.md` (accanto a questo file).
Si appoggia a [Fonti intelligenti](2026-11-09-fonti-intelligenti-design.md): metodi, ricette e portali vietati non cambiano.

## 1. Obiettivo
L'utente ha dato un elenco di circa 150 siti di lavoro. SearchJob deve:
1. conoscere tutti i siti leggibili dell'elenco e, per ciascuno, il metodo di lettura che funziona;
2. estrarre gli annunci dalle pagine senza dati strutturati con un modello **locale specializzato** (NuExtract), non con
   l'estrattore nel cloud.

## 2. Scelte dell'utente (03/12/2026)
| Domanda | Scelta |
|---|---|
| Cosa costruire | Importare e classificare l'elenco con il motore che esiste già, più un modello locale specializzato |
| Modello | NuExtract (NuMind), via Ollama; non qwen3 generico |
| Siti non leggibili | Tolti dall'elenco: gruppi Facebook, Telegram, Discord, Upwork, Fiverr, TaskRabbit, GitHub Jobs, Stack Overflow Jobs, doppioni |

## 3. Parte A — Elenco e classificazione
- **Dati:** l'elenco ripulito diventa `backend/searchjob/catalog/user_sites.yaml` (nome, indirizzo, categoria). I siti
  senza indirizzo restano con `indirizzo: null` e il motivo; non si indovinano domini.
- **Classificazione:** uno script `scripts/classifica_fonti.py` chiama per ogni indirizzo `find_sources._classify` (la
  stessa funzione di «Trova fonti»), con `limiter` (1 richiesta ogni 2 s per dominio) e robots.txt. Per i domini
  generici (`subito.it`, `repubblica.it`, `europa.eu`…) prova prima la pagina della sezione lavoro trovata da
  `discovery`. Esito per sito, uno solo: `adattatore_esistente` (adzuna, jooble, eures, inpa, gu_concorsi, remotive,
  weworkremotely, agency…), `api`, `endpoint_pubblico`, `jsonld`, `ricetta`, `avviso_email` (in `blocked_portals.yaml`),
  `non_leggibile` (con motivo: login, captcha, nessun annuncio, sito chiuso, reindirizza a un altro sito dell'elenco).
- **Rapporto:** `docs/fonti/2026-12-03-classificazione.md`, una riga per sito, con il numero di annunci letti nella prova.
- **Attivazione:** nessuna in automatico. Nella pagina Fonti l'utente vede l'elenco classificato e attiva quelli che vuole
  con «Attiva selezionati» (rotta `sources/activate` esistente). Nessuna pagina nuova: solo un filtro «Dal tuo elenco».

## 4. Parte B — Provider NuExtract
- **Modello:** `numind/nuextract3:q4_k_m` (Apache-2.0, 3,4 GB, base Qwen3.5-4B) dalla libreria ufficiale di Ollama. Un
  Modelfile derivato in `roles/estrattore/nuextract.Modelfile` fissa `num_ctx` 16384 e temperature 0.2 (l'originale ha
  131072, troppo per gli 8 GB della GPU). Il download lo fa l'utente con un pulsante e la stima della dimensione.
- **Adattatore:** `backend/searchjob/ai/providers/nuextract.py`, stessa interfaccia `complete()`, riusa
  `OpenAICompatProvider`. Converte l'`output_schema` del ruolo in template NuExtract (stringhe → `verbatim-string`,
  liste → `[{…}]`), manda i messaggi `template`, `instructions` (brevi, da `roles/estrattore/skills/nuextract.md`),
  `user` (solo il testo), con `reasoning_effort: "none"` e senza `response_format`.
- **Instradamento:** il catalogo (`catalog/models.yaml`) ha la voce `nuextract3` con `tipo: locale`; nelle impostazioni
  AI il ruolo Estrattore si assegna a quel modello. Se Ollama non risponde, l'estrattore torna al provider di prima e lo dice.
- **Pagine lunghe:** oltre ~12.000 token il testo si spezza in finestre con sovrapposizione; ogni finestra riceve
  `previous_output` e alla fine si tolgono i doppioni con `jobs.dedup`. Logica di spezzatura adattata da Crawl4AI
  (Apache-2.0), riscritta: nessuna dipendenza nuova.
- **Cosa non cambia:** `run_role`, `extract_ai.py`, `strip_people` prima dell'AI, verifica di fedeltà (si tiene solo ciò
  che compare nella pagina). Con il modello locale `pseudonymize` non è obbligatorio, ma il testo esce già ripulito.
- **Differenze dal ruolo attuale:** NuExtract copia, non riassume: `description` diventa un estratto copiato; il limite
  di 20 annunci per pagina si applica nel codice; `MAX_TEXT` sale per il solo modello locale.

## 5. Accettazione (misura, non scelta)
Prova reale su 20 pagine dell'elenco classificate `ricetta`: annunci trovati, annunci scartati dalla verifica di
fedeltà, secondi per pagina. Confronto con l'estrattore attuale sulle stesse pagine. I numeri vanno nel rapporto; se
NuExtract trova meno della metà degli annunci, lo si dice all'utente prima di renderlo predefinito.

## 6. Test
- Provider finto con risposte nel formato NuExtract: conversione schema → template, ruoli dei messaggi, niente
  `response_format`, spezzatura e unione, Ollama spento → ritorno al provider di prima.
- Test di contratto: `nuextract.py` rispetta l'interfaccia dei provider come gli altri.
- Classificazione con fixture HTML e `respx`: un esito per ogni tipo, nessuna rete vera.
- Elenco vuoto, sito senza indirizzo, sito che reindirizza: niente errori.

## 7. Fuori ambito
Lettura di gruppi social, chat o siti con accesso; registrazioni automatiche; sostituire le ricette con l'AI a ogni
lettura; modelli locali diversi da NuExtract.

## 8. Tappe proposte (dettaglio nel piano)
1. **E1** Elenco in `user_sites.yaml` + script di classificazione + rapporto (nessuna AI).
2. **E2** Provider NuExtract + Modelfile + voce di catalogo + test con provider finto.
3. **E3** Spezzatura delle pagine lunghe + filtro «Dal tuo elenco» nella pagina Fonti.
4. **E4** Prova reale (§5), documenti, roadmap, retrospettiva.
E1 ed E2 toccano file disgiunti: possono andare in parallelo.
