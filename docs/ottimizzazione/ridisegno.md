# Retrospettiva: ridisegno variante F (R1–R10, 06–07/12/2026)

Numeri da `gh pr list` e `gh run list --workflow Verifica` (07/12/2026), orari UTC.

## Numeri
- 22 PR del ridisegno unite (#143–#244), dalla prima aperta il 05/12 alle 23:32 all'ultima unita il 07/12 alle 22:35:
  circa 47 ore.
- 208 run di «Verifica» sui loro branch: 64 verdi, 69 rossi, 74 annullati (push o nuovo stato della PR mentre
  giravano), 1 `startup_failure`.
- Le più care: #196 (19 run, 12 annullati), #189 e #172 (15 run), #212 (13), #244 (12, aperta quasi 11 ore).
- Token per tappa: **non misurati** (le sessioni sono di più regie ed esecutori; `scripts/token_audit.py` non è
  stato lanciato).

## Ritardi del 07/12
| Causa | Effetto | Rimedio |
|---|---|---|
| `startup_failure` di GitHub non visto dalle attese (#244) | circa 3 ore perse | fatto: `scripts/_run_avvio.sh` in `attendi-ci.sh` e `pr-stato.sh` (#278) |
| Coda della CI con molti blocchi aperti | giri di circa 30 minuti | fatto in parte: bozza con un solo giro (#228); CI più leggera ancora aperta (#261) |
| Conflitti a catena tra unioni | main da unire e client da rigenerare più volte; un'unione committata con i marcatori (errore 830) | fatto: test sui marcatori; da fare: meno PR aperte insieme sugli stessi file |
| Memoria del PC | attese fermate; immagini finali non fatte | da fare: immagini a PC libero (`docs/prove/ridisegno/R10.md`) |

## Sprechi e regole
- 74 run annullati su 208: un push per giro di lavoro, mai a ogni commit.
- Voci del registro senza controllo scoperte solo in CI (tre in un giorno): ora le ferma `scripts/commit.sh`.
- `gh pr ready` subito dopo un push: `regia.md`, punto 15.
