# Riuso — area «AI per candidature e carriera» (ricerca del 04/12/2026)

Repo in sola lettura. Escluso ciò che è già in `docs/riuso/` o `third_party/` (career-ops, job-ops, Resume-Matcher,
ai-job-search, AIHawk v2, JobSpy, rendercv, Reactive Resume, OpenResume, autoply, ESCO, model2vec, InterviewOps,
esco-skill-extractor, NuExtract, promptfoo, voce con whisper/Piper). Già presenti in SearchJob: `cv/fidelity.py`,
template Europass, import LinkedIn/Europass, ruoli `redattore_cv`, `copywriter`, `revisore_linkedin`, `intervistatore`,
`coach_colloquio`, `valutatore(_lotto)`. Licenze e date controllate con l'API di GitHub e di Hugging Face il 04/12/2026.
Modi d'uso GPL/AGPL: (a) programma esterno, (b) idea o dati riscritti, (c) copia (SearchJob diventa GPL).

## Tabella

| # | Pezzo | Licenza (verificata) | Stato | Cosa riusare | Dove in SearchJob | Classe | Voto |
|---|---|---|---|---|---|---|---|
| 1 | **AIHawk, versione attuale** github.com/feder-cr/Jobs_Applier_AI_Agent | MIT | attivo, push 02/12/2026, 32,7k★ | `src/aihawk/liveness.py` (183 righe): capisce con **una sola richiesta HTTP** se un annuncio è chiuso, con il segnale misurato per ogni ATS (Lever 404, Greenhouse `error=true` o API 404, Workable → `/oops`, Ashby 404 con titolo «Jobs», BambooHR, Paylocity, Workday 403 S22); «dubbio» = si va avanti. Idee: `readiness.py` (cause note prima di aprire il browser), `scoring.py` (una domanda chiusa sì/no, la certezza diventa il voto 1–5) | `jobs/` (pulizia annunci scaduti, prima della candidatura veloce), `applications/forms` | copiare (liveness), idea (scoring) | **alto** |
| 2 | **career-ops, modi nuovi** github.com/career-ops-hq/career-ops | MIT | attivo, push 04/12/2026, 86k★ | In `third_party/` mancano: `modes/calibrate.md` (il punteggio predice gli esiti reali? numeri deterministici, «n troppo piccolo» invece di percentuali), `offer-prep.md` (lettura dell'offerta/contratto, clausole e differenze col promesso; concetto da `claude-for-legal` Apache-2.0), `upskill.md` (mappa aggregata delle lacune), `titles.md` (titoli affini da cercare, con conferma), `master-profile.md` (profilo con fonte per ogni fatto), `interview-redflag.md` (segnali d'allarme sull'azienda dai resoconti dei colloqui), `gambit.md` (candidatura spontanea con annuncio «sintetico») | `insights`, `consigliere`, `coach_colloquio`, `copywriter/skills/spontanea.md`, `offers` (+ CCNL) | copiare (aggiornare `third_party/career-ops`) | **alto** |
| 3 | **JobResQA** github.com/Avature/jobresqa-benchmark | CC BY-SA 2.0 (file LICENSE; GitHub dice NOASSERTION) | 02/2026, articolo arXiv 2601.23183 | `data/jobresqa.it.tsv` (4,4 MB): **CV e annunci sintetici in italiano** con domande e risposte di comprensione (581 coppie QA × 5 lingue) | dati finti per i test; valutazione dei modelli locali su estrazione e valutazione (`estrattore`, `valutatore`, `analista_documenti`) | copiare i dati (con attribuzione, share-alike solo sui dati) | **alto** |
| 4 | **grounded-optimization** github.com/shashank-indukuri/grounded-optimization + arXiv 2607.01457 | MIT (codice), CC BY 4.0 (articolo) | 07/2026, 0★ | 5 livelli anti-invenzione nella riscrittura del CV: controllo **temporale** (tecnologia anacronistica rispetto alle date dell'esperienza), contaminazione da altri settori (tassonomia a parole chiave), invarianti di struttura, vincoli nel prompt, valutatore separato. Risultato utile: col solo prompt e temperatura bassa zero invenzioni rilevate su modelli capaci; con temperatura alta o modelli piccoli (llama-3.1-8b) servono i controlli deterministici. `evaluation/eval_comprehensive.py` + risultati JSON | `cv/fidelity.py` (controllo temporale e «termini nuovi rispetto alla scheda»), `redattore_cv` (temperatura bassa fissa) | idea + copia di piccole parti | **medio-alto** |
| 5 | **linkedin-skills** github.com/sergebulaev/linkedin-skills | MIT | attivo, push 01/12/2026, 6,4k★ | `skills/linkedin-profile-optimizer/references/*` (formule del titolo, «Informazioni» in 7 passi, gancio nei primi 265–275 caratteri, regole su esperienze e competenze, scheda a 9 voci pass/fail). `skills/linkedin-humanizer/references/audit-ai-tells.md`, `scrub-rules.md`, `detector-list.md`: elenco delle **frasi che suonano «scritte da AI»** + regole di pulizia; `evals/` con rubrica | `revisore_linkedin` (checklist), `copywriter`/`correttore` (lettere che non sembrano generate), da tradurre e adattare all'italiano | copiare (MIT) i riferimenti, **non** i client Apify/Publora (scraping e cloud) | **medio-alto** |
| 6 | **Evalita-LLM leaderboard** huggingface.co/spaces/evalitahf/evalita_llm_leaderboard (+ CALAMITA, ITA-Bench) | consultazione | aggiornata | Classifica di modelli aperti su 10 compiti nativi italiani, anche generativi. Nessun dato su CV/lettere: serve come primo filtro, poi prova propria con JobResQA (#3) e promptfoo | §4.3 scelta del modello, elenco dei modelli Ollama consigliati | programma esterno (solo consultazione) | medio |
| 7 | **JSON Resume schema** github.com/jsonresume/resume-schema → ora `jsonresume/jsonresume.org` (packages/schema) | MIT | repo vecchio archiviato, npm `@jsonresume/schema` invariato | Esportare la scheda anche in JSON Resume: contratto aperto verso RenderCV, Reactive Resume e centinaia di temi | `cv/` export, `profiles` | copiare lo schema (JSON) | medio |
| 8 | **TechWolf JobBERT-v3 / v2, Skill-XL** huggingface.co/TechWolf | JobBERT MIT; Skill-XL e Synthetic-ESCO-skill-sentences CC BY 4.0; ConTeXT-Skill-Extraction licenza **non dichiarata** | v3 07/2025 | Embedding di titoli di lavoro (v3: en/de/es/zh, **non italiano**). Idea: distillarlo una volta in un modello statico model2vec (che lo prevede) e misurarlo sui titoli italiani contro `potion-multilingual-128M`; Skill-XL (111 annunci annotati su ESCO) come banco di prova | `affinity/`, `jobs/esco` | solo idea / dati per prova (torch serve solo per distillare) | medio-basso |
| 9 | **OpenApply** github.com/SergeyKhval/OpenApply | MIT | attivo, 34★ | `spa/src/components/ai/TailoredChangeReport.vue`: elenco di cosa è cambiato tra CV base e CV adattato | interfaccia CV studio (se il confronto manca) | idea | basso-medio |
| 10 | **ApplyPilot** github.com/Pickle-Pixel/ApplyPilot (+ fork ibarrajo) | AGPL-3.0 | fermo dal 08/03/2026, 1,9k★; fork 06/2026 | Idee (b): `--dry-run` (compila senza inviare), pausa con persona sul login/CAPTCHA (fork). Il resto è contrario allo spirito di SearchJob (un blog dichiara 1.000 candidature in 2 giorni) e usa Claude Code come browser | `applications/forms` (solo idee) | solo idea / da non usare come programma | basso |
| 11 | **GrillMe** github.com/Vandool/grillme | MIT | fermo 04/2026, 4★ | Domande ancorate a CV + annuncio, server MCP | già fatto da `intervistatore` | solo idea | basso |
| 12 | **GrillKit** github.com/Forkfield/grillkit | Apache-2.0 (LICENSE; GitHub NOASSERTION) | attivo 11/2026 | Banche YAML di domande **solo tecniche** (Python, Kafka, Airflow), voce con Piper | `intervistatore` per profili IT, se mai | idea | basso |
| 13 | **Parser CV con LLM locale**: OmkarPathak/ResumeParser (MIT, Qwen2.5-1.5B q4 con llama-cpp), cvxtract (PyPI/crate) | MIT | 02/2026 | Conferma che un modello da 1,5B basta per estrarre i campi del CV in JSON | già coperto da NuExtract + `analista_documenti` | solo idea | basso |
| 14 | **Europass extra**: europasscv2025 (CTAN, LaTeX, licenza da verificare), europassxml-to-reactiveresumejson (PyPI), europass-unofficial/europass-schema-docs (nessuna licenza) | varie | — | Riferimento grafico del modello «classic» 2025; conversione XML → JSON | già coperto (template `europass.html.j2`, import Europass) | da non usare | basso |
| 15 | **ResumeLM** github.com/olyaiy/resume-lm | AGPL-3.0 | **archiviato** 20/10/2026 | — | — | da non usare | — |
| 16 | **ESCOXLM-R** huggingface.co/jjzha/esco-xlm-roberta-large | Apache-2.0 | 02/2025 | Encoder da 560M da addestrare ancora: troppo pesante | — | da non usare | basso |
| 17 | Dataset di domande di colloquio su HF (anuj6316, juasdexter, eddcv) | assente o solo inglese | — | Sintetici, piccoli, senza licenza chiara; **nessun dataset italiano** (conferma della ricerca dell'08/11) | — | da non usare | — |
| 18 | Altri piccoli (mponagandla/Python-Resume-Generator GPL-3.0, Interview Coach MIT 8★, IliaLarchenko/Interviewer Apache fermo 03/2025, linkedin-profile-mcp MIT 0★) | — | — | Nulla che SearchJob non abbia già | — | da non usare | — |

## Termini d'uso (onestà)

- **LinkedIn:** il contratto d'uso (§8.2) vieta bot e automazioni; LinkedIn lo dice esplicitamente anche per le
  estensioni che cliccano «Candidatura semplice». Niente invio automatico su LinkedIn, nemmeno «assistito» con il
  browser: rischio di blocco dell'account. Va bene solo preparare testi che l'utente incolla.
- **ATS aziendali** (Greenhouse, Lever, Personio, Teamtailor…): l'invio con il browser è meno rischioso ma i termini
  variano; la regola di SearchJob (conferma per ogni invio, nessun invio in massa) resta la scelta giusta.
  `liveness.py` (#1) fa una sola richiesta GET alla pagina pubblica dell'annuncio: è a basso impatto.
- **AIHawk attuale** dipende da OrcaRouter (servizio a pagamento) e ha telemetria PostHog: si copia solo il file,
  mai il programma.

## Ordine consigliato

1. `liveness.py` (#1) → annunci chiusi segnati prima di aprirli o candidarsi. Piccolo, testabile con `respx`.
2. Aggiornare `third_party/career-ops` e portare `calibrate`, `offer-prep`, `upskill`, `titles` (#2).
3. Sottoinsieme di `jobresqa.it.tsv` (#3) come dati finti per test ed eval dei modelli locali.
4. Controllo temporale e «termini nuovi» in `cv/fidelity.py` (#4).
5. Riferimenti LinkedIn e «frasi da AI» tradotti per `revisore_linkedin` e `copywriter` (#5).

## Fonti principali

- https://github.com/feder-cr/Jobs_Applier_AI_Agent (src/aihawk/liveness.py, scoring.py, readiness.py)
- https://github.com/career-ops-hq/career-ops/tree/main/modes
- https://github.com/Avature/jobresqa-benchmark · https://arxiv.org/abs/2601.23183
- https://github.com/shashank-indukuri/grounded-optimization · https://arxiv.org/abs/2607.01457
- https://github.com/sergebulaev/linkedin-skills
- https://huggingface.co/spaces/evalitahf/evalita_llm_leaderboard · https://arxiv.org/abs/2502.02289
- https://huggingface.co/TechWolf/JobBERT-v3 · https://arxiv.org/abs/2507.21609 · https://huggingface.co/datasets/TechWolf/Skill-XL
- https://github.com/Pickle-Pixel/ApplyPilot · https://github.com/SergeyKhval/OpenApply
- https://www.linkedin.com/help/linkedin/answer/a1341387 (software vietati da LinkedIn)

Da verificare prima di usare: licenza di europasscv2025 su CTAN; se Ollama restituisce i logprob necessari all'idea
di `scoring.py` (#1); prestazioni di JobBERT-v3 sui titoli italiani (non addestrato in italiano).
