# Estrazione locale con NuExtract (E0–E4) — retrospettiva

Piano: `docs/superpowers/plans/2026-12-03-estrazione-locale.md` (registro con l'esito di ogni tappa). Prova di
accettazione: `docs/prove/2026-12-04-estrazione-locale.md`. Scritta il 04/12/2026 a chiusura di E4.

## Consumo per tappa
Token dei subagent misurati dalla regia («prima» = consegna dell'esecutore, «totale» = con le correzioni chieste
dalla revisione indipendente). Revisioni nell'ordine in cui le ha date la regia.

| Tappa | PR | Esecuzione | Totale con correzioni | Correzioni | Giri correttivi | Revisioni |
|---|---|---|---|---|---|---|
| Ricerca di riuso (prima di E0) | #40 | 90k | 90k | — | — | — |
| E1 elenco e classificazione | #42 | 184k | 266k | 82k | 2 | 99k + 92k |
| E2 provider NuExtract | #41 | 204k | 253k | 49k | 1 | 111k |
| E3a backend: finestre, tetto, lettura per sito | #43 | 230k | 278k | 48k | 1 | 103k |
| E3b interfaccia | #44 | 214k | 295k | 81k | 1 | 107k |
| **Totale E0–E3b** | | **922k** | **1.182k** | **260k** | **5** | **512k** |

E4 (prova di accettazione e chiusura, solo documenti): un subagent senza revisione indipendente (nessun codice
dell'app); la prova è durata ~40 minuti di GPU (7 min NuExtract, 32 min `qwen3:8b`) in background, senza token
durante l'attesa. Il conteggio dei token di E4 lo fa la regia.

Con le revisioni il blocco costa ~1,69 milioni di token di subagent (E4 escluso, lo misura la regia). Le correzioni
(260k) e le revisioni (512k) insieme valgono più dell'esecuzione stessa (922k): la revisione ha trovato difetti veri
in ogni tappa (`errori.md` 543–550 per E1, 555–558 per E2, 562–566 per E3a, 570–574 per E3b), quindi non è un costo da tagliare; da ridurre sono le
correzioni, cioè ciò che l'esecutore poteva vedere da solo.

## Sprechi
- **Descrizione di #41 sovrascritta:** E1 ed E2 in parallelo scrivevano la bozza in `pr.md` nella cartella temporanea
  condivisa dalla sessione; la descrizione di #41 è stata rifatta a mano (`errori.md` 577).
- **Deviazioni scoperte solo in revisione:**
  - E3b: la classificazione salvava solo l'esito, non `pagina` né `motivo`; «Attiva selezionati» ripartiva dalla home
    e il giro vero della classificazione è stato rifatto (`errori.md` 570);
  - E3a: con la ricetta rotta (`da_aggiornare`) la lettura locale non partiva mai e il ripiego andava al cloud: proprio
    l'opzione che la tappa introduceva (`errori.md` 564); con Ollama spento le finestre andavano al cloud (563);
  - E1: un solo sito con un href sbagliato fermava il giro prima del salvataggio (543), redirect senza robots.txt (544).
- **Prova rimandata due volte e poi impossibile:** il confronto con l'estrattore nel cloud, rimandato da E2 a E4,
  non si può fare da uno script (chiavi nella cassaforte cifrata, `errori.md` 576). Resta all'utente.
- **Elenco gonfiato nel piano e nella roadmap:** «~150 siti» erano 114; la stima ha guidato il tempo del giro di E1.

## Cosa ha funzionato
- E1 ed E2 in parallelo su file disgiunti: nessun conflitto di codice.
- Prova rapida su 3 pagine vere prima del codice (E2): ha mostrato subito che le istruzioni brevi servono (69 voci e
  160 s senza, 37 e 32 s con) e ha fissato l'id con il tag (`:latest`).
- Errori per tappa in `errori-<tappa>.md`: nessun conflitto su `errori.md` in 5 PR.

## Ottimizzazioni applicate (04/12/2026)
| Ottimizzazione | Dove |
|---|---|
| Autorevisione prima della PR con le domande che la revisione ha fatto in questo blocco (dati della verifica salvati, ogni stato della fonte, errore che resta sul suo elemento, niente cloud nel ripiego locale, deviazioni scritte) | skill `searchjob-dev`, «Fine milestone» |
| L'incarico di una tappa d'app rimanda all'autorevisione e alle voci `errori-<tappa>.md` delle tappe precedenti del blocco | `processo-di-lavoro.md` §4 |
| Prove con il cloud pianificate come prove dall'app con la cassaforte aperta dall'utente, o sostituite subito con un modello locale | `processo-di-lavoro.md` §4, `errori.md` 576 |
| Bozza della PR in `pr-<tappa>.md`, `--body-file` e controllo con `gh pr view` | skill `searchjob-dev` «Chiusura task», `processo-di-lavoro.md` §4 |
| «Chiusura task» della skill diceva ancora «GitHub Actions disattivate, verifica locale»: allineata ad AGENTS.md (CI su ogni PR, PC libero) | skill `searchjob-dev` |
