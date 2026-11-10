# Piano di miglioramento — Fase 2 (libreria dei connettori e dei plugin), 9/11/2026

## Consumo per task
| Task | Chi | Token subagente | Chiamate | Tentativi ripetuti |
|------|-----|-----------------|----------|--------------------|
| Libreria dei connettori (Verifica e Salva, cassaforte, MCP), proposte di «Cerca con il sistema», libreria dei plugin, fonte JobSpy, E2E | agente | 157k + 67k | 230 + 103 | heredoc respinto dalla guardia, selettori E2E ambigui, test JobSpy |
| Revisione indipendente del diff | revisore | 118k | 33 | — |
| Correzioni della revisione (7 difetti) | stesso agente | (compresi sopra) | (comprese sopra) | — |
| Rebase su main (conflitti negli import e nel client), catena delle migrazioni, regole, suite, PR | integratore | — | ~25 | — |

## Sprechi trovati e ottimizzazioni applicate
- La guardia del worktree respinge gli heredoc combinati con altri comandi: per i file si usano Edit o
  Write, i comandi restano semplici e separati.
- Selettori E2E ambigui (più elementi con lo stesso testo): si usano ruoli e nomi esatti, limitati al
  contenitore giusto.
- La revisione ha trovato 7 difetti, tra cui una chiave globale salvabile da chiunque, una chiave
  «pubblica» nel codice, il modulo chiuso anche dopo un errore e server MCP senza versione: tutti
  corretti con test (regole 101–106).
- Conflitti nel client generato: si prende una versione qualsiasi e si rigenera con i passi di
  `scripts/client.sh`, invece di risolverli a mano.
