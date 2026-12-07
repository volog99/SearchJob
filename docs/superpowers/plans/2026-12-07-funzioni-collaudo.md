# Funzioni utili prima del collaudo: piano di esecuzione (07/12/2026)

Spec (PR #216): `docs/superpowers/specs/2026-12-07-funzioni-prima-del-collaudo.md`, scelte 1b, 2b, 3b, 4a (T10: 5a, 6b, PR #229).
Stato: **approvato da Carlo il 07/12**: si sviluppa in anticipo e si unisce in ordine. Valgono la tabella
«Regola di velocità»; la colonna «Parte dopo» e le «Ondate» sono la prima versione.

## Regola di velocità (Carlo, 07/12)
| Tappa | Parte | Si unisce dopo | Fine prevista (unita) |
|---|---|---|---|
| T2, T3, T5 | 10:50 | — | 12:30, 13:30, 13:00 |
| T7 | 10:55 (`core/extcache.py` dal branch di T2) | T2, I0 | 14:00 |
| T6 | 10:55 | T8, T9 | 18:30 |
| T1, T4, T9 | I0 unita (stima 13:30); T1 anche #207, #206 | T1 prima di T4 | 17:00, 17:30, 17:30 |
| T8 | T3 unita (13:30) | T4 | 18:00 |
| Chiusura del blocco | T6 unita | — | **19:30 del 07/12** |

### Registro dei tempi
| Quando (07/12) | I0 unita | Fine del blocco | Perché |
|---|---|---|---|
| 10:50 | 13:30 | 19:30 | piano approvato |
| ~11:00 | 13:30 | 18:45 | bozze, revisore, critico e CI insieme |
| ~11:00 (Carlo) | ~14:30 | **~19:45** | alle 13:30 I0 è solo pronta: il commit su `mail/replies.py` aspetta #217 (~13:15) |

La tabella qui sopra conta I0 alle 13:30: T1, T4, T9, T7 e la chiusura slittano di un'ora.

- La migrazione si scrive per ultima e prende il numero libero all'unione; ordine di unione T1, T4, T8, T6.
- T7: il conflitto con I0 su `privacy/recognizers.py` si risolve con update-branch.
- T6 e T9 in parallelo su `api/main.py`, unite in ordine.
- La scheda «Concorsi» del mockup la fa T9 e va mandata a Carlo prima di unire.

Ogni tappa: una PR, esecutore in worktree, `revisore-pr` (e critico in parallelo se c'è interfaccia), CI, unione.
File e contratti: righe di §5 e §2 della spec (non si ricopiano). «Spec» = ore della spec, critico (+30 min a giro)
incluso; «Agente» = durata di calendario prevista.

| Tappa | Modello | Parte dopo | Migrazione | Critico UI | Spec (h) | Agente (h) |
|---|---|---|---|---|---|---|
| T2 Eurostat, `core/extcache.py` | sonnet | subito | no | sì | 4,5 | 1,7 |
| T3 Competenze ESCO | sonnet | subito | no | sì | 7 | 2,7 |
| T5 Avvisi di sistema | opus (sicurezza) | subito | no | sì | 6 | 2,2 |
| T7 VIES e Albo | sonnet | T2, I0 (¹), #206/#217 per `JobDetail`/`api` se si sovrappongono | no | sì | 4,5 | 1,7 |
| T1 Connections.csv e MCP `contatti` | opus (privacy, migrazione) | I0, #207, #209 (unita), #206, #212, #217 | 1ª | sì | 8 | 3 |
| T9 Concorsi | opus (privacy) | I0, #211, #217, scheda «Concorsi» nel mockup (Carlo) | no | sì | 10 | 3,5 |
| T4 Lettura del contratto | opus (privacy, migrazione) | I0, T1 | 2ª | sì | 9 | 3 |
| T8 Corsi su misura | sonnet (migrazione) | T3, T4 | 3ª | sì | 9 | 3 |
| T6 Feed ICS | opus (token, migrazione) | T8, T9 (`api/main.py`), #211, #212 | 4ª | sì | 5 | 2 |
| T10a Andamento: dati e conti | opus (tempo attivo, proprietà) | T1 e le colonne di C0 (`sent_by`, `stop_code`, `capo_seconds`, dopo #217) | no | sì | 6 | 2,2 |
| T10b Andamento: confronto, consigli, scheda | opus (payload AI a lista consentita) | T10a, T2, T3, T5, T8, T9 (si sviluppa prima sulle loro interfacce); scheda «Andamento» nel mockup (Carlo) | no | sì | 8 | 3 |

Andamento (spec §2.9, PR #229, scelte 5a e 6b): sviluppo anticipato come le altre tappe. T10a legge i campi del
contratto C0 della spec dell'invio e non ha migrazione; nessuna tappa I aspetta T10a. T10b si unisce per ultima del
blocco, dopo T6.

(¹) Non è nel brief: T7 rende pubblica `_piva_valid` in `privacy/recognizers.py`, che I0 modifica (modelli nuovi).
Un file solo in due PR insieme: T7 aspetta I0.

## Ondate (massimo parallelismo)

| Ondata | Tappe | Inizio previsto | Fine prevista |
|---|---|---|---|
| 1 | T2, T3, T5 | 10:50 | 13:30 |
| 2 | T1, T7, T9 (file disgiunti; ciascuna parte appena ha le sue dipendenze) | I0 unita, non prima delle 12:30 | +3,5 h |
| 3 | T4 (può partire con T9 ancora in corso) | T1 unita | +3 h |
| 4 | T8 | T4 unita | +3 h |
| 5 | T6, poi chiusura del blocco (1 h) | T8 e T9 unite | +3 h |

Con I0 e le PR del ridisegno e della pulizia unite entro le 13:30: ondata 2 alle 17:00, T4 verso le 19:30,
T8 verso le 22:30, T6 e chiusura verso l'01:30 dell'08/12. Se I0 slitta, slitta tutto ciò che segue di altrettanto.
Percorso critico: I0 → T1 → T4 → T8 → T6 (le migrazioni in fila).

## Regole del blocco
- Prima di ogni tappa: `gh pr list` e i file delle PR aperte; nessun file in due PR insieme (client generati esclusi).
- Migrazioni in fila T1, T4, T8, T6: ognuna prende il numero libero dopo l'unione della precedente.
- Errori in `docs/ottimizzazione/errori-funzioni-t<n>.md`; roadmap e registro nella PR di chiusura.

## Registro
| Tappa | PR | Esito |
|---|---|---|
| T2, T3, T5 | — | avviate 07/12 10:50 |
