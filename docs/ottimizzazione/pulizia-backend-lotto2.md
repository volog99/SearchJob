# Pulizia backend, lotto 2 (tappa 3 + 4a): quattordici moduli

Strumenti da fuori (nessuna dipendenza aggiunta): `uvx vulture <modulo> --min-confidence 60/80`, `uvx radon cc -n C`, `mi`.
vulture ≥80%: nessuna segnalazione. Indice di manutenibilità: tutti i file in rango A. Ogni candidato al 60% è stato
cercato con `grep` in backend, test e script (rotte, eventi, scheduler e registri compresi).

| Modulo | Righe prima / dopo | Complessità C o più | Esito |
|---|---|---|---|
| `affinity` | 323 / 323 | `similar` D, `refresh` C | usati; `set_encoder` è l'aggancio dei test |
| `actions` | 483 / 482 | `investigate` C, `_log_lines` C | tolta `ESTIMATE_TOKENS` di `investigate.py` (mai letta) |
| `checks` | 178 / 178 | `career_gaps` C, `_ai_findings` C | solo campi di modello, usati |
| `classifications` | 95 / 95 | nessuna | usato solo dai test: vedi sotto |
| `courses` | 202 / 202 | `search` C | tutto usato da rotte e diario |
| `jobmap` | 64 / 64 | nessuna | usato dalla rotta |
| `mail` | 402 / 402 | `process_replies`, `classify_reply`, `match_application`, `_apply` C | `replies.py` escluso (PR aperte); `alert_from_bytes` serve ai test sulle email finte |
| `notes` | 445 / 445 | `targets` C | tutto usato (rotte, pulizia, fusione contatti) |
| `notifications` | 47 / 47 | nessuna | tutto usato |
| `obligations` | 550 / 550 | quattro C | tutto usato dalle rotte |
| `offers` | 339 / 339 | cinque C | tutto usato dalle rotte |
| `plugins` | 255 / 255 | `read_plugin` D, due C | tutto usato (rotte e Assistente) |
| `quicksearch` | 393 / 385 | `parse` C | tolta `index.rebuild` (mai chiamata: all'avvio c'è `install`, al ripristino `rebuild_statements`) |
| `useractions` | 139 / 135 | nessuna | tolta `service.kinds` (mai chiamata) |

## Da decidere: `classifications`
Nessun modulo dell'app lo importa: lo usano solo i suoi test. Non è stato cancellato perché è un'interfaccia
prevista (spec connettori e carriera §2.8, «per collegare mansioni, aziende e CCNL»), descritta in
`docs/architettura.md` e alimentata da `scripts/raccordi_istat.py`: toglierla è una scelta di prodotto, non pulizia.

Funzioni C e D: nessuna semplificazione (riscrittura senza prova di identità non giustificata).
