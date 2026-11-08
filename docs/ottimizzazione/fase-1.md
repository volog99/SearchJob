# Retrospettiva token — Fase 1

**Misura:** il consumo esatto di token è visibile solo per i subagenti. Per il lavoro diretto si usano
indicatori indiretti:
- chiamate agli strumenti;
- tentativi ripetuti;
- esecuzioni complete dei test;
- output lunghi finiti nel contesto.

## Consumo per blocco

| Blocco | Task | Indicatori | Costo relativo | Sprechi principali |
|---|---|---|---|---|
| Analisi riuso (4 subagenti) | — | 100k + 127k + 114k + 122k token dei subagenti | alto | Prompt ampi; due agenti hanno letto parti poi non usate |
| A — Base | 1–4 | circa 45 chiamate | medio | Adattamento dello scheletro: rinomina via `sed` che ha rotto `import app`; versione di Python scoperta tardi |
| B — AI | 5–9 | circa 40 chiamate | medio | E2E del template da adattare (3 giri); lint scoperto solo alla build |
| C — Profilo | 10–17 | circa 70 chiamate | **alto** | `ruff --fix` sul codice vendorizzato (circa 300 righe di output); E2E del template legati ai testi; registro con codice di uscita mascherato da `tail`; task del wizard rifatto due volte |
| D — CV e candidatura | 18–24 | circa 55 chiamate | medio | Lint scoperto da `check.sh` (3 esecuzioni E2E complete da circa 1,2 minuti l'una); conflitto di etichette negli E2E |

## Chiusura della fase

| Attività | Indicatori | Note |
|---|---|---|
| Revisione finale (subagente Opus) | 164k token, 35 chiamate | Ha trovato 1 problema critico e 7 importanti: costo giustificato, nessun doppione |
| Ricerca Fasi 2–4 (1 subagente) | 217k token, 82 chiamate | Report scritto su file e riassunto breve in chat: si applica l'ottimizzazione n. 7 |
| Correzioni della revisione | circa 25 chiamate | Spreco: migrazione SQLite applicata a metà (DDL non transazionale) e test DB con schema vecchio. Corretto con `drop_all` a ogni sessione |

## Ottimizzazioni applicate (valgono dalla Fase 2)

1. **`scripts/quick.sh`** (lint, test unitari, build) dopo ogni modifica. `scripts/check.sh` con E2E
   **una sola volta** a fine task: elimina le esecuzioni E2E ripetute.
2. **Output sempre ridotti**: `| tail -n 3` per i test e `grep` sugli errori. Mai log completi nel contesto.
3. **Codice di terze parti escluso da subito** da lint e formattazione (`extend-exclude`), prima del primo
   `ruff --fix`.
4. **Patch su file appena formattati**: prima `ruff`/`biome`, poi le modifiche puntuali (Edit) sul testo
   attuale. Le sostituzioni "alla cieca" falliscono dopo la riformattazione.
5. **Comando di test del registro senza pipe**: altrimenti il codice di uscita viene mascherato.
6. **Test robusti**: `data-testid` e etichette `exact` negli E2E; fixture che isolano i task in coda e
   bloccano l'AI reale.
7. **Subagenti di ricerca**: un solo agente con perimetro chiaro e un report scritto su file, invece di
   più agenti con report lunghi in chat.
8. **Piano**: i task con molta interfaccia (16, 17, 23) sono stati i più costosi. Nelle prossime fasi
   conviene completare prima l'API e poi tutta l'interfaccia del blocco in un unico passaggio, con un
   solo giro di E2E.
9. **Migrazioni:** dopo ogni `alembic revision` provarle subito su un database vuoto
   (`DATABASE_URL=sqlite:////tmp/x.db uv run alembic upgrade head`) prima di applicarle al database di
   sviluppo. Con SQLite un errore lascia la migrazione applicata a metà.
10. **Revisione per milestone:** una revisione indipendente leggera a fine milestone costa meno di
    correggere tutto alla fine della fase. Nella Fase 1 le correzioni hanno toccato file di 3 milestone
    diverse.
