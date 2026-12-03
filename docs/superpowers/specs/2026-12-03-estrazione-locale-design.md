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
| Revisione dello spec | Approvate 5 correzioni e 4 migliorie (§3, §4, §4b, §5, §8): esiti e funzioni che esistono già, prova rapida in E2, niente download dall'app, NuExtract anche come alternativa alla ricetta, tetto per giro |

## 3. Parte A — Elenco e classificazione
- **Dati:** l'elenco ripulito diventa `backend/searchjob/catalog/user_sites.yaml` (nome, indirizzo, categoria). File a
  parte, non `catalog/portals.yaml`: quello riconosce i portali dal dominio e 150 voci in più cambierebbero comportamenti
  esistenti. I siti senza indirizzo restano con `indirizzo: null`; non si indovinano domini.
- **Classificazione:** uno script `scripts/classifica_fonti.py` scarica la pagina con `fetch_page` (robots.txt e
  `limiter`, 1 richiesta ogni 2 s per dominio) e chiama l'interfaccia pubblica `jobs.classify.classify_site(url, html,
  robots, lim)`, la stessa di «Trova fonti». Per i domini generici (`subito.it`, `repubblica.it`, `europa.eu`…) prova
  prima la pagina della sezione lavoro trovata da `discovery`. Esiti: quelli che esistono già in `classify.Kind`
  (`api_ufficiale`, `endpoint_pubblico`, `jsonld_ats`, `layout`, `solo_email`, `vietato`), più, solo nel rapporto, il
  motivo di chi non si legge (indirizzo mancante, sito chiuso o irraggiungibile, reindirizza a un altro sito dell'elenco)
  e l'adattatore dedicato se c'è già (adzuna, jooble, eures, inpa, gu_concorsi, remotive, weworkremotely, agency…).
  Nessun tipo nuovo di esito nel codice.
- **Rapporto:** `docs/fonti/2026-12-03-classificazione.md`, una riga per sito, con il numero di annunci letti nella prova.
  L'esito si salva anche in `user_sites.yaml` (`esito`, `verificato_il`), che è un dato generico sui siti, non personale.
- **Attivazione:** nessuna in automatico. Nella pagina Fonti un filtro «Dal tuo elenco» mostra i siti classificati;
  l'utente li attiva con «Attiva selezionati» (rotta `sources/activate` esistente). Nessuna pagina nuova.

## 4. Parte B — Provider NuExtract
- **Modello:** `numind/nuextract3:q4_k_m` (Apache-2.0, 3,4 GB, base Qwen3.5-4B) dalla libreria ufficiale di Ollama. Un
  Modelfile derivato in `roles/estrattore/nuextract.Modelfile` fissa `num_ctx` 16384 e temperature 0.2 (l'originale ha
  131072, troppo per gli 8 GB della GPU).
- **Installazione:** nessun download dall'app (sarebbe un endpoint nuovo che scarica GB). Una guida nelle impostazioni AI
  con i due comandi (`ollama pull numind/nuextract3:q4_k_m` e `ollama create … -f nuextract.Modelfile`); la «Verifica»
  del provider Ollama, che esiste già, dice se il modello c'è.
- **Adattatore:** `backend/searchjob/ai/providers/nuextract.py`, stessa interfaccia `complete()`, riusa
  `OpenAICompatProvider`. Converte l'`output_schema` del ruolo in template NuExtract (stringhe → `verbatim-string`,
  liste → `[{…}]`), manda i messaggi `template`, `instructions` (brevi, da `roles/estrattore/skills/nuextract.md`),
  `user` (solo il testo), con `reasoning_effort: "none"` e senza `response_format`. Il template reale si verifica con
  `ollama show` prima di scrivere il convertitore.
- **Instradamento:** voce in `catalog/models.yaml` nello stesso formato dei modelli Ollama già presenti
  (`{id: "numind/nuextract3:q4_k_m", provider: ollama, …}`); il ruolo Estrattore si assegna a quel modello nelle
  impostazioni AI. Se Ollama non risponde vale la catena di riserva del runner che esiste già (`reserve`,
  `_local_link`): nessuna logica di ripiego nuova.
- **Pagine lunghe:** oltre ~8.000 token il testo si spezza in finestre con sovrapposizione (così restano spazio per
  template, istruzioni e risposta: 20 annunci ≈ 3.000 token); ogni finestra riceve `previous_output` e alla fine si
  tolgono i doppioni con `jobs.dedup`. Logica di spezzatura adattata da Crawl4AI (Apache-2.0), riscritta: nessuna
  dipendenza nuova.
- **Cosa non cambia:** `run_role`, `extract_ai.py`, `strip_people` prima dell'AI, verifica di fedeltà (si tiene solo ciò
  che compare nella pagina). Con il modello locale `pseudonymize` non è obbligatorio, ma il testo esce già ripulito.
- **Differenze dal ruolo attuale:** NuExtract copia, non riassume: `description` diventa un estratto copiato, con un
  tetto di lunghezza; il limite di 20 annunci per pagina si applica nel codice; `MAX_TEXT` sale per il solo modello locale.

## 4b. Dove si usa NuExtract
- **Fonti senza dati strutturati** (`non_strutturata`): oggi l'Estrattore legge a ogni giro; con NuExtract lo fa sul PC.
- **Siti `layout`:** oggi il Cacciatore scrive una ricetta una volta e la lettura non usa AI. NuExtract non sa scrivere
  ricette: diventa un'**alternativa scelta per sito** («Leggi con il modello locale»). La ricetta è veloce ma si rompe
  quando il sito cambia; NuExtract regge i cambi ma occupa la GPU. Di serie resta la ricetta.
- **Tetto per giro:** il costo vero è il tempo della GPU, non il denaro (stima non misurata: ~1 min per una pagina con
  20 annunci). Un limite di pagine lette con il modello locale per giro, nei limiti esistenti (`jobs.limits`), regolabile
  in Impostazioni → Fonti annunci → Limiti; superato il tetto, le pagine restanti aspettano il giro dopo.

## 5. Prove
- **Prova rapida all'inizio di E2** (dopo l'ok dell'utente al download): 3 pagine vere di agenzie dall'elenco, NuExtract
  contro l'estrattore attuale. Se NuExtract non estrae annunci corretti in italiano, ci si ferma e si chiede all'utente
  prima di costruire E3.
- **Accettazione in E4:** 20 pagine `layout` o `non_strutturata`: annunci trovati, scartati dalla verifica di fedeltà,
  secondi per pagina, confronto con l'estrattore attuale. Se NuExtract trova meno della metà degli annunci, lo si dice
  all'utente prima di renderlo predefinito.

## 6. Test
- Provider finto con risposte nel formato NuExtract: conversione schema → template, ruoli dei messaggi, niente
  `response_format`, spezzatura e unione, tetto per giro.
- Test di contratto: `nuextract.py` rispetta l'interfaccia dei provider come gli altri (`test_provider_contract.py`).
- Catena di riserva: Ollama spento → il runner passa al modello successivo (test sul runner esistente, caso in più).
- Classificazione con fixture HTML e `respx`: un caso per ogni `Kind`, nessuna rete vera.
- Elenco vuoto, sito senza indirizzo, sito che reindirizza: niente errori.

## 7. Fuori ambito
Lettura di gruppi social, chat o siti con accesso; registrazioni automatiche; download di modelli dall'app; modelli
locali diversi da NuExtract; NuExtract che scrive ricette.

## 8. Tappe proposte (dettaglio nel piano)
1. **E1** Elenco in `user_sites.yaml` + script di classificazione + rapporto (nessuna AI).
2. **E2** Prova rapida (§5) + provider NuExtract + Modelfile + voce di catalogo + guida + test con provider finto.
3. **E3a** Backend: spezzatura delle pagine lunghe, tetto per giro, scelta «Leggi con il modello locale» per i siti `layout`.
4. **E3b** Interfaccia: filtro «Dal tuo elenco», interruttore per sito, guida all'installazione.
5. **E4** Prova di accettazione (§5), documenti, roadmap, retrospettiva.
E1 ed E2 toccano file disgiunti: possono andare in parallelo. E3a ed E3b in sequenza (l'interfaccia usa le API di E3a).
