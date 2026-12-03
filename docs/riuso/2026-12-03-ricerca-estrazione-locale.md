# Ricerca di riuso: estrazione annunci in locale con NuExtract (03/12/2026)

Sola lettura del repo; fonti web consultate il 03/12/2026. Classi: **dipendenza** / **file da copiare** /
**solo idea** / **da non usare**.

## PC verificato (comandi eseguiti)
- RAM 14,1 GB (`systeminfo`); GPU **RTX 5060 Laptop 8 GB VRAM** (`nvidia-smi`); Ollama **0.40.15**.
- Modelli presenti: qwen3:8b/14b, qwen3.5:2b/4b/9b, gemma4:12b… Nessun NuExtract installato.
- qwen3.5 gira già: l'architettura `qwen35` su cui è costruito NuExtract3 è supportata da questa versione.

## 1. Versioni di NuExtract
| Versione | Base / taglia | Licenza | Note | Classe |
|---|---|---|---|---|
| **NuExtract3** (2026, la più recente) | Qwen3.5-4B, ~4B, VLM | **Apache-2.0** | multilingue (italiano non elencato esplicitamente), contesto 128K nel Modelfile (256K sulla pagina Ollama), modalità thinking e non-thinking. | **consigliata** |
| NuExtract-2.0-2B / 8B | Qwen2-VL-2B / Qwen2.5-VL-7B | MIT | superata dalla v3 | solo idea |
| NuExtract-2.0-4B | Qwen2.5-VL-3B | **Qwen Research License** (non commerciale) | | da non usare |
| NuExtract-1.5 | Phi-3.5-mini, ~4B | MIT | lingue: EN, FR, ES, DE, PT, **IT**; prompt `<|input|>### Template:…` | solo idea (superata) |
| NuExtract-tiny-1.5 | Qwen2.5-0.5B | non indicata sulla pagina 1.5 | troppo piccola per 20 annunci | da non usare |

Uso personale: con Apache-2.0 (v3) o MIT (1.5, 2.0-2B/8B) va bene, anche a scopo commerciale.
RAM/VRAM in q4: `nuextract3:q4_k_m` pesa 3,4 GB su Ollama (GGUF HF Q4_K_M 2,78 GB). Sta nella VRAM da 8 GB
solo se `num_ctx` si abbassa: il Modelfile ufficiale imposta 131.072 token, e una KV cache così grande non ci sta.
Stima mia, non misurata: con `num_ctx` 16–24K sta tutto in GPU.
Benchmark del produttore, interno, ~600 documenti: NuExtract3 0,651 · gemma-4-E4B 0,538 · Qwen3.5-9B 0,479 ·
Qwen3.5-4B 0,417. ExtractBench 82/88/77 (long/short/medium). Non ci sono confronti indipendenti né con modelli cloud.
Fonti: https://huggingface.co/numind/NuExtract3 · https://huggingface.co/numind/NuExtract-2.0-2B ·
https://huggingface.co/numind/NuExtract-1.5 · https://huggingface.co/numind/NuExtract3-GGUF

## 2. Ollama e formato del prompt
- **Libreria ufficiale:** `ollama pull numind/nuextract3` (tag `q4_k_m` 3,4 GB, `q6_k` 4,1 GB, `bf16` 9,3 GB).
  In alternativa `ollama run hf.co/numind/NuExtract3-GGUF:Q4_K_M`. Fonte: https://ollama.com/numind/nuextract3
- **Formato:** il template va **in un messaggio con ruolo `template`**, non nel system. Gli altri ruoli:
  - `instructions` (facoltativo);
  - `mode`: `content`/`markdown`, `template-generation`, `document-detection`;
  - `previous_output`;
  - `examples.input` / `examples.output`;
  - `user`, con il testo del documento.
- **Template:** il JSON non è uno JSON Schema, ma un oggetto campo→tipo.
  - Tipi: `verbatim-string`, `string`, `integer`, `number`, `date`, `date-time`, `currency`, `email`, enum
    `["a","b"]`.
  - Una lista di oggetti si scrive `"postings": [{…}]`.
  - Un dato mancante esce come `null` o `[]`.
- **Endpoint:** funziona anche con `/v1/chat/completions` di Ollama, secondo la pagina Ollama che mostra il client
  OpenAI su `localhost:11434/v1`. Per l'estrazione bisogna:
  - mandare `reasoning_effort: "none"`, perché il thinking è attivo di default;
  - usare `temperature` 0,2. La scheda 2.0 avverte che il default di Ollama è sbagliato per questo modello: un
    utente della 1.5 con temperatura 0,7 vedeva ripetere l'input.
- **`num_ctx`:** non si passa da `/v1`. Serve un Modelfile derivato (`FROM numind/nuextract3:q4_k_m` +
  `PARAMETER num_ctx 16384` + `PARAMETER temperature 0.2`) oppure `/api/chat` con `options`.
- **Da verificare con una prova reale:** che `response_format: json_object` (oggi mandato da `openai_compat.py`)
  non disturbi il template del modello. Su GGUF e llama.cpp la doc HF non spiega come si passa il template.

## 3. Testi lunghi e liste
- Contesto ampio (128K), quindi una pagina con 20+ annunci ci sta. Oggi però `extract_ai.py` taglia a
  `MAX_TEXT = 12_000` caratteri, e il limite vero diventa la KV cache sulla GPU da 8 GB.
- Estrae **liste di oggetti** in modo nativo, con un template ad array di oggetti.
- Per le pagine più lunghe del `num_ctx` scelto: pezzi con **`previous_output`**, cioè ogni pezzo riceve il JSON
  già estratto e lo completa. È lo stesso schema della "sliding window" di NuExtract-1.5: finestre da 4000 token,
  128 di sovrapposizione, si tiene l'output precedente se il JSON è rotto (codice d'esempio sulla scheda 1.5,
  MIT). **Classe: file da copiare / idea** (l'algoritmo è corto, va riscritto e annotato).
- Limite dell'output: 20 annunci con descrizione ≈ 3–5K token. Il `max_tokens: 8192` del ruolo basta.

## 4. Alternative e pezzi di riuso
| Progetto | Licenza | Cosa offre | Classe |
|---|---|---|---|
| Crawl4AI `LLMExtractionStrategy` | Apache-2.0 (già usato in fase 5: `docs/riuso/2026-11-09-ricerca-fase-5.md`) | chunking con `chunk_token_threshold` + `overlap_rate` (es. 0,1), `word_token_rate` 0,75, merge dei risultati dei pezzi, input `fit_markdown` | **file da copiare** (solo la logica di chunk+merge, ~40 righe; mai il pacchetto: 34 dipendenze) |
| ScrapeGraphAI (VinciGit00) | MIT | grafi LLM, SmartScraper(Multi)Graph con Ollama | solo idea (pesante, LangChain) |
| Firecrawl extract | AGPL-3.0 (già escluso nel repo) | | da non usare |
| Qwen3.5-4B/9B generici (già sul PC) | Apache-2.0 | piano B; nel benchmark NuMind stanno sotto NuExtract3 | solo idea / confronto in prova reale |
Fonti: https://docs.crawl4ai.com/extraction/llm-strategies/ · https://github.com/VinciGit00/Scrapegraph-ai ·
https://pypi.org/project/scrapegraphai/
**Dipendenze nuove proposte: nessuna.** Il modello si scarica con Ollama: è un asset, non un pacchetto Python.

## 5. Nel repo: cosa cambiare per instradare l'estrattore su NuExtract
Stato attuale:
- `runner.run_role` manda come `system` il contenuto di `system.md` + regole + «Rispondi SOLO con JSON…» + lo
  JSON Schema, e come `user` il payload in `json.dumps({"url","testo"})`.
- `openai_compat.complete()` aggiunge `response_format: json_object`.
- Non c'è `temperature` né `reasoning_effort`.
- Per NuExtract tutto questo è il formato sbagliato.

Proposta: **un adattatore nuovo, piccolo**, `backend/searchjob/ai/providers/nuextract.py`, con la stessa
interfaccia `complete()`. Compone `OpenAICompatProvider` (stesso URL Ollama) e:
1. converte `json_schema` in un template NuExtract (`title` → `verbatim-string`, gli altri → `string`/`email`);
2. manda il messaggio `template`, `instructions` brevi al posto del system lungo, e come `user` il solo `testo`;
3. mette `reasoning_effort: "none"` e `temperature: 0.2`, senza `response_format`;
4. con un connettore o modello marcato `nuextract`, la factory dei provider sceglie l'adattatore. `run_role`,
   `extract_ai.py` e la verifica di fedeltà non cambiano.
5. Ruolo `estrattore`:
   - `description` diventa testo copiato (`verbatim-string`) o resta un riassunto fatto da un altro ruolo;
     NuExtract estrae, non riassume;
   - `maxItems: 20` si applica nel codice;
   - si alza `MAX_TEXT` e si aggiunge il chunking con `previous_output`.

Test di contratto con un provider finto in `backend/tests/fakes/`.
Il testo resta sul PC (`is_local=True`), quindi `pseudonymize()` non serve.
