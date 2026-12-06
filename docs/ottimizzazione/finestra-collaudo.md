# Finestra del collaudo (F1-F4): retrospettiva

Piano `docs/superpowers/plans/2026-12-05-finestra-collaudo.md`, spec `docs/superpowers/specs/2026-12-05-finestra-collaudo-design.md`.
Blocco del 05-06/12/2026, PR #136 (F1), #140 (F2), #144 (F4), #145 (F3). Prova reale del 06/12/2026 tutta ✓
(`docs/prove/finestra-collaudo/2026-12-06-prova-reale.md`).

## Consumo per tappa (token dei subagenti)
| Passo | Token | Note |
|---|---|---|
| Riuso | 42k | solo idee, nessun codice copiato |
| Mockup | 187k | rifatto tre volte (vedi sprechi) |
| Controllo indipendente dello spec | 67k | 7 punti alti corretti |
| F1 voci | 106k | |
| Revisione F1 | 42k | 2 Medi, 1 Banale |
| F2 modulo, registro e rotte | 247k | opus; 3 voci d'errore |
| Revisione F2 | 99k | 2 Medi, 3 Banali |
| F4 script e pagina pubblica | 104k | |
| Revisione F4 | 53k | 2 Medi, 4 Banali |
| F3 finestra | 296k | circa 2 ore |
| Revisione F3 | 61k | 3 Medi, 2 Banali |
| Critico indipendente F3 | 111k | 6/10, giudicato dal codice (Ollama acceso) |
| Prova reale | non misurato | il numero non era disponibile al momento della chiusura |
| **Somma dei passi misurati** | **1415k** | |

Sessione della regia (`py -3 -I scripts/token_audit.py` sul file `f32151cc-...jsonl`): il comando misura solo la
finestra dopo l'ultima compattazione, circa 168k token e 138 chiamate (testo dell'utente 20%, output Bash 13%,
promemoria e testo di sistema 20%, ragionamento 9%, input Edit 10%). Il totale dell'intera sessione non è
ricostruibile da qui.

## Errori riuniti
Tre voci in `errori.md` (776-778, F2 e F4); le voci 779-781 sono di altri blocchi ancora aperti e non sono qui. Righe «RIPETUTO» dell'esecuzione di `riunisci_errori.py`:
- **Una:** voce 776 (F2: rotte nuove con contratti di tutta l'app rossi, GET con parametri finti e rotta dello
  screenshot senza `files=`) simile a «Contratti: schema, modelli, migrazioni, fonti, parser di terzi» (voce 628).
  Rafforzato in questa PR: `test_776_the_file_and_the_route_must_be_in_the_same_test` (`files=` e indirizzo nello stesso test), rosso prima della correzione di `has_http_test`.

## Sprechi
- **Contesto della regia oltre i 200k:** la sessione ha tenuto brief, spec, mockup e retrospettive nella stessa
  finestra; le compattazioni hanno perso dettagli e rallentato.
- **Mockup rifatto tre volte** (187k): la grafica è stata decisa solo dopo il Prototipo del capo; le prime due
  versioni hanno speso token su uno stile poi scartato.
- **F3 a 296k e 2 ore:** in parte per l'attesa con Ollama acceso (il browser vero non si può usare insieme, J2-9),
  scoperta a metà tappa invece che all'inizio; la prova a occhio è slittata alla regia.
- **Critico della UI dopo la revisione**, in un secondo giro con 111k: poteva stare nello stesso giro.

## Ottimizzazioni applicate
- **Controllo di Ollama all'inizio dell'incarico:** nell'incarico dell'esecutore, se la tappa chiede schermate o E2E
  locali, la prima riga è `tasklist | findstr -i ollama`; così l'E2E locale si decide subito (regola in `regia.md`
  per l'incarico). Regola per la regia: spegnere Ollama prima di dare una tappa con schermate.
- **Critico della UI nello stesso giro della revisione (regola in `regia.md`):** parte insieme al revisore sullo stesso head, per F3 e F4 le domande del
  critico nell'incarico del revisore (a regime il costo scende di un giro, circa 100k).
- **Mockup:** per le finestre nuove si parte dal Prototipo del capo e dai token di R1 (`tema.css` li usa) prima di
  disegnare; il mockup non si rifà senza un cambio di spec.
- **Brief sulle correzioni:** i punti non applicati della critica vanno subito in `docs/design/migliorie/<finestra>.md`
  e nel quaderno, non nella PR.
- **Script del capo:** `scripts/collaudo.py` (sessione di Carlo) evita di riscrivere a mano i comandi della prova.
