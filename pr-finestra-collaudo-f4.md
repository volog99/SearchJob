## Cosa cambia
Tappa F4 del piano `2026-12-05-finestra-collaudo.md` (senza la prova reale, che fa la regia).
- `scripts/collaudo.py` (sola libreria standard, non importa `searchjob`): `inizia`, `esito` (con `--nota --gravita --causa --titolo --pr --dopo-pr --bloccata-da --motivo --screenshot`), `stato [--gruppo] [--difetti]`, `giro-nuovo`, `copia`, `pubblica <cartella>`; `--porta` (di serie 8010) e `--registro` o `SEARCHJOB_COLLAUDO_DIR`. La chiave si legge da `<registro>/.chiave-carlo` e non si stampa mai; errori di rete, 503 e chiave mancante danno messaggi in italiano e codice d'uscita diverso da 0.
- `pubblica` scrive `checklist.json` (schema della spec: `stato` = esito di Carlo, `capo`, `pr`, `nota` vuota) e `meta.json`; mai note né titoli.
- Pagina `2026-12-05-collaudo-carlo-pagina.html`: colonne Carlo, Capo e PR.
- Piano del collaudo: inventario da `docs/collaudo/voci.json` (righe 12 e 100), ambiente della copia con `SEARCHJOB_COLLAUDO_DIR` e `SEARCHJOB_COLLAUDO_COLONNA=carlo`, esiti con lo script.
- Test `backend/tests/scripts/test_collaudo_cli.py` (10): server HTTP finto, chiave nell'intestazione e mai nell'output, `stato` breve senza note, stringhe-spia assenti da `pubblica`, zip di `copia` senza chiave, nomi confrontati con il backend.

## Deviazioni dallo spec
Cinque, tutte in `docs/design/migliorie/collaudo.md` (registro dall'argomento o dalla variabile; `copia` legge il disco e non il server; valori `saltata` e `pr` in `pubblica`; colonne della pagina; costanti copiate e confrontate).

## Errori nuovi
`docs/ottimizzazione/errori-finestra-collaudo-f4.md`: 1 voce, Banale.

## Riga di registro (per il piano)
| 06/12/2026 | F4 | Script `scripts/collaudo.py` (inizia, esito, stato, giro-nuovo, copia, pubblica), pagina con colonna del capo e PR, piano del collaudo aggiornato; prova reale alla regia |

🤖 Generated with [Claude Code](https://claude.com/claude-code)
