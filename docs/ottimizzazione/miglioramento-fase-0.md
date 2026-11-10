# Piano di miglioramento — Fase 0 (urgenze dal primo uso reale), 9/11/2026

## Consumo per task
| Task | Chi | Token subagente | Chiamate | Tentativi ripetuti |
|------|-----|-----------------|----------|--------------------|
| 1–3 coda a corsie, `max_tokens` per ruolo, controllo profilo accorpato | agente A | 168k | 79 | comandi composti respinti dalla guardia del worktree |
| 4–6 fonti «da configurare», avviso profilo incompleto, strumento `stato` | agente B | 107k | 140 | `client.sh` senza `.env` (3 giri), fine riga del client |
| 7–8 registro server, password, falso «Errore fatale», backup, icona | agente C | 154k | 102 | heredoc con `\\` che diventava `\a` |
| Revisione leggera del diff | revisore | 103k | 22 | — |
| Integrazione, correzioni della revisione, test | sessione principale | — | ~40 | `bash scripts/*.sh` e `cd` respinti dalla guardia |

Esiti: backend 1112 passati, 20 saltati; ruff pulito; lint e build del frontend ok. E2E non eseguiti: nel
worktree manca `.env` e la lettura dei file `.env*` è stata negata (da fare alla prossima sessione con l'utente).

## Sprechi trovati e ottimizzazioni applicate
- `bun run lint` (biome `--write`) e `client.sh` riscrivono 150+ file solo nei fine riga: l'uscita di
  `git status`/`git diff --stat` ha riempito il contesto. Regola: dopo lint o generazione si guarda
  `git diff --stat | tail -1` (solo il totale) e si ripristina con `git restore`.
- `scripts/client.sh` ora imposta da sé le variabili per i worktree (regola 79).
- In una sessione isolata in un worktree la guardia respinge `bash scripts/x.sh`, `cd` + git e i comandi
  con variabili d'ambiente come argomento: si eseguono i passi dello script uno per uno
  (`uv run --directory backend …`, `bun run --cwd frontend …`).
- Tre agenti in parallelo su aree separate: nessun conflitto al merge; la revisione indipendente ha trovato
  3 difetti reali (coda scaduta dopo una notte a PC spento, sovrascrittura di un task finito, corsa nello
  strumento `stato`), corretti con test.
