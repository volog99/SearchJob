# Analisi dei token della sessione (2026-11-09)

Misurata con `python3 -I scripts/token_audit.py <sessione>.jsonl`, uno script senza AI che si può rilanciare
in ogni momento. Stima: 3,5 caratteri = 1 token.

## Dove vanno i token
- **Sessione intera:** circa 830k token in 818 chiamate.
- **Finestra attuale** (dopo l'ultima compattazione): circa 380k token in 420 chiamate.

| Voce (finestra attuale) | Token | Quota | Valutazione |
|---|---|---|---|
| Comandi Bash scritti dall'AI | 152k | 40% | Circa 55k sono codice nuovo, necessario. Circa 6k sono testo duplicato nelle sostituzioni (`old=`). Circa 3k sono ripetizioni (percorsi, trailer, filtri) |
| Uscite dei comandi Bash | 90k | 24% | **Lettura del codice: 57k in 96 letture, circa 590 token l'una**: lo spreco principale. Test e lint: 22k in 192 esecuzioni, già filtrati |
| File scritti (Write) | 54k | 14% | Codice e test nuovi: necessari |
| Notifiche delle PR | 34k | 9% | Ogni iscrizione a una PR porta 2 eventi con circa 3,4k token di istruzioni ciascuno. È un costo esterno |
| Promemoria di sistema | 8k | 2% | Costo esterno |
| Testo delle risposte all'utente | 7k | 2% | Già breve |

## Sprechi trovati e strategie applicate
1. **Letture di codice troppo ampie** (57k). Nuovo `scripts/outline.sh <file>`: classi, funzioni e route
   senza il corpo. Si legge prima la struttura, poi solo le righe che servono (`sed -n A,Bp`). Niente letture
   intere di `third_party/`: si cerca il simbolo con `grep`.
2. **Comandi ripetuti scritti a mano.** Nuovi script, così queste procedure non costano più ragionamento:
   - `scripts/sdd.sh start|done|note`: registro dei task senza percorsi lunghi;
   - `scripts/commit.sh "msg" [percorsi]`: commit con il trailer e push con i tentativi;
   - `scripts/mig.sh <rev> <nome>`: migrazione su DB vuoto, up→down→up, `alembic check`, avvisi su
     `NOT NULL` senza default e vincoli senza nome;
   - `scripts/mutate.sh`: prova di mutazione con ripristino garantito;
   - `scripts/token_audit.py`: questa analisi.
3. **Esecuzioni ripetute per il lint** (6 volte nella Fase 3 per `ARG001` nei test). Regola disattivata solo
   per `tests/**`: nei test le fixture si chiedono anche solo per il loro effetto.
4. **`quick.sh` lento** (75 s, quindi attese e output ripetuti):
   - i test con il browser hanno il marker `browser` e girano solo in `check.sh`;
   - `test_search_api` eseguiva tutti i task lasciati in coda dagli altri test: passato da 16,5 s a 0,4 s.
5. **Notifiche delle PR** (34k, esterne): una PR per milestone, unita subito, e annullamento
   dell'iscrizione appena unita.
6. **Qualità senza token in più:** si dà più peso a ciò che i controlli deterministici trovano da soli
   (mutazioni, avvisi delle migrazioni, prova reale via API) prima della revisione AI.

## Token per tappa (dal 03/12/2026)
In fondo allo stesso comando, la sezione «Token per subagent» legge i token veri (campo `usage` dell'API, non la
stima) della sessione e di ogni file in `<sessione>/subagents/` accanto al `.jsonl`: una riga per subagent (la
descrizione e il tipo dal suo `.meta.json`, altrimenti il nome del file) con risposte, chiamate agli strumenti,
token di ingresso, cache scritta, cache letta e uscita, poi il totale. Ogni risposta conta una volta anche se la
trascrizione la scrive su più righe. Con una tappa per subagent è il consumo per tappa della retrospettiva:

```bash
py -3 -I scripts/token_audit.py ~/.claude/projects/<progetto>/<sessione>.jsonl | sed -n '/Token per subagent/,$p'
```

## Regole nuove (in `CLAUDE.md` e nella skill `searchjob-dev`)
- Struttura prima, corpo poi: `scripts/outline.sh`, poi solo le righe necessarie.
- Una procedura ripetuta per la seconda volta diventa uno script in `scripts/`.
- Le sostituzioni nel codice usano il testo minimo che identifica il punto, non blocchi interi.
- Fine milestone: `python3 -I scripts/token_audit.py` per la retrospettiva, con numeri e non stime a occhio.

## Ricerca (2026-11-09): cosa cambia per noi
Fonti: guide di terze parti, più il blog di Anthropic citato in modo indiretto. Le cifre sono indicative.
- **I token in uscita costano circa 5 volte quelli in entrata**
  ([zeli.app](https://zeli.app/en/story/49300800)). Quello che scrive l'AI pesa più di quello che legge,
  quindi:
  - niente riscritture di file interi: modifiche con l'ancora minima;
  - nessun testo ripetuto (PR, risposte, retrospettive brevi; i dettagli restano nei documenti).
- **La cache del prompt è automatica:** le letture dalla cache costano circa il 10%
  ([dev.to](https://dev.to/ji_ai/10-habits-that-cut-my-claude-code-bill-in-half-1cf7),
  [claude.com](https://claude.com/blog/maximizing-the-value-of-your-claude-code-sessions)). Di conseguenza:
  - le sessioni lunghe senza pause non sono uno spreco
    ([dev.to](https://dev.to/recca0120/does-a-long-claude-code-session-waste-tokens-a-cost-model-most-people-get-wrong-20f7));
  - non si cambia modello né livello di ragionamento a metà task, perché rompe la cache
    ([digitalmarketer.co.kr](https://www.digitalmarketer.co.kr/class/claude-code-in-practice/claude-code-cost-and-limits-management)).
- **CLAUDE.md breve e a punti**, perché si carica a ogni turno
  ([kdnuggets](https://www.kdnuggets.com/7-practical-ways-to-reduce-claude-code-token-usage)). Le sue
  modifiche valgono solo dopo una compattazione: raggrupparle, non cambiarlo spesso.
- **Subagenti:** il loro contesto è separato, quindi tengono fuori dalla sessione le esplorazioni ampie,
  ma usano una cache da 5 minuti. Vanno usati per lavori grandi e isolati (revisione finale, ricerche),
  non per una lettura sola.
- **Letture mirate:** intervalli di righe invece dei file interi
  ([claudelog](https://claudelog.com/faqs/how-to-optimize-claude-code-token-usage/)), cioè ciò che fa già
  `scripts/outline.sh`.
