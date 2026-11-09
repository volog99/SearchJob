# Piano di miglioramento — Fase 3, 9/11/2026

## Ruoli e configurazioni

### Consumo per task
| Task | Chi | Token subagente | Chiamate | Tentativi ripetuti |
|------|-----|-----------------|----------|--------------------|
| Ruoli AI: nomi e gruppi, modello per ruolo, configurazioni con nome, riserva per ruolo (backend e interfaccia) | agente | 104k + 165k | 111 + 88 | — |
| Revisione indipendente del diff | revisore | 95k | 16 | — |
| Correzioni della revisione (8 difetti, di cui uno di privacy) | stesso agente | (compresi sopra) | (comprese sopra) | — |
| Rebase su main (conflitti in runner, dashboard, modelli e client), catena delle migrazioni, regole, suite, PR | integratore | — | ~25 | — |

### Sprechi trovati e ottimizzazioni applicate
- La revisione ha trovato 8 difetti, tra cui uno di privacy: con la chiave fissa eliminata il ruolo «solo
  locali» poteva andare al cloud. Il filtro ora vale per tutta la catena (regole 107–110).
- Aggiornamenti in massa senza filtro per proprietario e una GET che scriveva nel DB: corretti con test.
- Durante il rebase uno script Python in heredoc ha trasformato `"\n"` in a capo veri (regola 90): i
  conflitti nel codice si risolvono con Edit, non con script che contengono sequenze di escape.
- Conflitti nel client generato: si prende una versione e si rigenera con i passi di `scripts/client.sh`.
