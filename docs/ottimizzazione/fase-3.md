# Retrospettiva token — Fase 3

Misura come nelle fasi precedenti: chiamate agli strumenti, tentativi ripetuti, esecuzioni complete. I token
esatti si vedono solo per i subagenti.

## Milestone A — Debito della Fase 2 e impostazioni (Task 1–4)

| Task | Indicatori | Tentativi ripetuti / sprechi |
|---|---|---|
| 1 Sicurezza delle fonti | circa 12 chiamate | 1 ricorsione causata da una sostituzione di testo troppo ampia (`adzuna_keys` chiamava se stessa); 1 vecchio test da aggiornare al nuovo formato delle chiavi |
| 2 Ricerca e apprendimento | circa 12 chiamate | Trovati 5 test di privacy sempre verdi (`json.dumps` ASCII, dalla Fase 1); 1 secondo tentativo per le fonti predefinite dopo il conflitto; migrazione con pulizia dei doppioni |
| 3 Impostazioni | circa 6 chiamate | Nessuno |
| 4 Estrattore AI | circa 8 chiamate | Mutazione rimasta nel codice dopo un `git checkout` su un file non tracciato, accorgendosene subito; nasce `scripts/mutate.sh` |
| Chiusura | circa 4 chiamate | `check.sh` verde al primo colpo; prova reale via API riuscita |

**Revisione leggera:** nessun problema nuovo. Le protezioni (redirect e DNS privati, robots 401, config
validata) sono verificate con mutazioni.

### Ottimizzazioni applicate
1. `scripts/mutate.sh`: prove di mutazione con ripristino garantito (errore n. 26).
2. Regola sulle asserzioni «non contiene»: `ensure_ascii=False` (errore n. 24).
3. Regola sulle migrazioni che aggiungono vincoli: pulire prima i dati (errore n. 25).
4. `ALLOW_PRIVATE_URLS` permette le prove reali su localhost senza indebolire la protezione in produzione.
5. Le sostituzioni di testo su più punti di un file si verificano con `grep -c` subito dopo; quella
   sbagliata del Task 1 l'avrebbe rivelata subito.
