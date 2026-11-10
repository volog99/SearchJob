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

## Impostazioni e chiavi API

### Consumo per task
| Task | Chi | Token subagente | Chiamate | Tentativi ripetuti |
|------|-----|-----------------|----------|--------------------|
| Chiavi API (registro, verifica, saldo e uso del mese), Impostazioni in sezioni con ricerca dei campi, ripristino per sezione, notifiche per evento, E2E e test unitari | agente | ~187k | ~430 | guardia heredoc; una suite fallita per un URL scritto nel frontend |
| Revisione indipendente del diff | revisore | 140k | 42 | — |
| Correzioni della revisione (7 difetti) | stesso agente | (compresi sopra) | (comprese sopra) | — |
| Rebase su main dopo Fase 2 e Ruoli (conflitti in ricerca web, API, Dashboard, pagina Impostazioni, E2E dei connettori e client), catena delle migrazioni, regole, suite, PR | integratore | — | ~45 | import della cassaforte sbagliato nella ricerca web, corretto dal test |

### Sprechi trovati e ottimizzazioni applicate
- La revisione ha trovato 7 difetti: salvataggi persi, numeri in formato italiano, doppio invio, ripristino
  senza conferma, notifiche finte, utenti non amministratori, lacune della §6.5. Tutti corretti con test
  (regole 111–113).
- La Fase 2 salva le chiavi comuni nella cassaforte (`api:tavily`, `api:brave`), la Fase 3 le sposta nel
  registro delle Chiavi API: la ricerca web ora legge prima le Chiavi API e poi il segreto della libreria
  (regola 114). Da unificare: la libreria dei connettori dovrebbe salvare nel registro.
- Gli E2E dei connettori aprivano la vecchia scheda «Connettori e plugin»: ora vanno a `/settings/connettori`.
  Le pagine con URL per sezione rendono gli E2E più corti e stabili.
