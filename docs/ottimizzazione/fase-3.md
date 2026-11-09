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

## Milestone B — Form via Playwright (Task 5–7)

| Task | Indicatori | Tentativi ripetuti / sprechi |
|---|---|---|
| 5 Classificazione dei campi | circa 6 chiamate | 1 pattern troppo largo («indirizzo» catturava «Indirizzo email»); 1 aspettativa del test sbagliata (telefono già normalizzato) |
| 6 Agente form | circa 10 chiamate | Una prova veloce per capire il formato di `aria_snapshot(mode="ai")` prima di scrivere il parser, che ha evitato riscritture; fixture senza `charset` (accenti storpiati); un test che cercava il testo nel sorgente invece che nella pagina visibile |
| 7 Integrazione | circa 10 chiamate | Browser condiviso nel fixture da limitare al modulo (due istanze sync di Playwright non convivono); fixture che cancellava `tmp_path` |
| Chiusura | circa 5 chiamate | `check.sh` verde; prova reale via API (form locale e portale) |

**Revisione leggera:** ha trovato 1 problema importante di privacy. CV e lettera in PDF restavano nella
cartella temporanea; ora vengono cancellati in un `finally`, con un test (errore n. 27).

### Ottimizzazioni applicate
1. Prima di scrivere un parser per un formato esterno si fa una prova di 1 chiamata su un esempio reale
   (`aria_snapshot`): è costata poco e ha evitato ipotesi sbagliate. Va nella skill.
2. Fixture HTML sempre con `<meta charset="utf-8">`.
3. `scripts/mutate.sh` usato per tutte le guardie (CAPTCHA, dati sensibili, approvazione, doppio invio,
   portali): 6 mutazioni, tutte rilevate.

## Milestone C — Risposte e follow-up (Task 8–10)

| Task | Indicatori | Tentativi ripetuti / sprechi |
|---|---|---|
| 8 Risposte delle aziende | circa 8 chiamate | 1 caso mancato dai test: una newsletter contata come risposta. Corretto con un controllo sulle email di massa |
| 9 Solleciti | circa 6 chiamate | Nessuno |
| Analisi dei token | circa 10 chiamate | Vedi `docs/ottimizzazione/sessione-token.md`: letture di codice al 15% della finestra di contesto e notifiche delle PR al 9% |
| 10 `.ics` | circa 4 chiamate | Nessuno (già con gli script nuovi) |
| Chiusura | circa 3 chiamate | `check.sh` verde (438 test backend, 62 E2E); prova reale via API riuscita |

**Revisione leggera:** nessun problema nuovo.
- Abbinamento delle risposte: nel dubbio non si indovina.
- Stato messo a mano: mai cambiato in automatico.
- Corpo delle email: mai salvato.
- Sollecito: mai inviato in automatico.

### Ottimizzazioni applicate (dettagli in `sessione-token.md`)
- Script `sdd.sh`, `commit.sh`, `mig.sh`, `outline.sh`, `token_audit.py`.
- `ARG001` ignorato nei test.
- Marker `browser` fuori da `quick.sh`.
- Test API isolato: `quick.sh` passa da 75 a circa 45 secondi.

## Milestone D — Colloquio, notifiche, interfaccia (Task 11–13)

| Task | Indicatori | Tentativi ripetuti / sprechi |
|---|---|---|
| 11 Preparazione al colloquio | circa 5 chiamate | Linee guida di career-ops lette solo nei titoli (`grep "^#"`) invece delle 181 righe |
| 12 Notifiche e riepilogo | circa 6 chiamate | 2 aspettative dei test sbagliate per lo stato condiviso del DB dei test (regola n. 6 di nuovo) |
| 13 Interfaccia | circa 10 chiamate | Client rigenerato una sola volta; E2E: 1 sola correzione (testo presente sia nel toast sia nella scheda); nasce `scripts/e2e.sh` |

## Riepilogo della fase
- **Finestra di contesto attuale:** circa 418k token in 458 chiamate (`token_audit.py`). Letture di codice:
  61k token in 105 letture, circa 585 token l'una. Test: 23k in 210 esecuzioni, circa 111 token l'una.
- **Subagenti:** uno solo, il revisore finale (in corso al momento di questa nota).
- **`check.sh`:** 6 esecuzioni (una per milestone e le verifiche), tutte verdi al primo colpo dopo la
  Milestone A.
- **Errori nuovi registrati:** n. 24–27. Ricorrente: n. 6 (stato condiviso nei test), comparso 3 volte.
  Rimedio: nei test che eseguono task o iterano su tutti i profili si filtra sempre per il profilo del test
  o si svuota la coda.

### Ottimizzazioni per la Fase 4
1. Leggere `third_party` sempre per titoli e simboli (`grep "^#"`, `scripts/outline.sh`) prima del testo.
2. Script nuovi e da usare sempre: `e2e.sh` (spec scelte), `commit.sh`, `sdd.sh`, `mig.sh`, `mutate.sh`,
   `outline.sh`, `token_audit.py`.
3. Nei test che usano `run_pending()` o funzioni su «tutti i profili», isolare per profilo o svuotare la
   coda. Va aggiunto a `errori.md` come estensione della regola n. 6.

## Revisione finale (indipendente) e correzioni
- Revisore: ~165k token, 43 chiamate, ~7 minuti. Esito: 1 critico, 8 importanti, 13 minori.
- Correzioni in un solo passaggio, ciascuna con test rosso→verde (C1, I1–I8); 3 mutazioni di controllo rilevate.
- Il problema critico (doppio invio da «Riprova») nasceva da una guardia messa nel percorso automatico invece che
  nel punto d'ingresso: regola n. 33 in `errori.md`.
- Sprechi: un commit con un test rosso (n. 30) e due test scritti male (n. 31, n. 32), ognuno costato un giro in più.
- Nuovo script: `scripts/client.sh` rigenera `openapi.json` e il client TypeScript in un solo comando (idempotente).
- 13 minori rinviati: elenco nel riepilogo della PR della milestone D.

## Minori della revisione (M1–M13), tutti corretti
- Ognuno con un test rosso→verde; 2 mutazioni di controllo rilevate.
- Trovati durante il lavoro due E2E instabili con una causa reale (modulo sovrascritto dai dati in arrivo,
  `e2e.sh` che non aspettava lo spegnimento del backend): corretti, regola n. 38.
- Errori nuovi: n. 36–38. Ricorrenza della n. 28 (DB dei test condiviso): resta il tipo di errore più frequente.
