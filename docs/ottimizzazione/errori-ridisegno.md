# Errori del ridisegno variante F

Piano: `docs/superpowers/plans/2026-12-06-ridisegno-variante-f.md`. Ogni tappa scrive solo sotto la sua
intestazione, così le PR in parallelo non toccano le stesse righe. Stesse colonne di `errori.md`, numero libero;
R10 li riunisce con `py -3 -I scripts/riunisci_errori.py`.

Colonne: `| # | Errore | Gravità | Fase/Task | Regola applicata |`.

## R1

| R1-1 | Un test controllava un numero di riga fisso di `index.css` (`anti-ai.test.ts`): riscrivere il blocco dei token lo ha spostato e il test è andato rosso | Banale | R1 | Dopo aver cambiato un file di stile, cercare nei test il suo nome con il numero di riga (`grep -rn "index.css:" frontend/tests`) prima del push [scritta: nessun controllo automatico può sapere quali test citano un file di stile] |
| R1-2 | Il piano chiedeva schermate prima/dopo nel browser, ma con Ollama acceso non si possono fare (J2-9): la prova è rimasta fuori dalla PR | Medio | R1 | La regia spegne Ollama prima di dare la tappa che chiede schermate, o scrive nell'incarico che le fa lei [scritta: dipende dallo stato del PC della regia, non dal codice] |

## R2

| R2-1 | Un modulo nuovo con il proprio `api.py` (che importa `searchjob.api.deps`) e un import di `profiles.proposals` da un altro modulo hanno fatto salire il cricchetto dei confini (160 su 159): `test_boundaries` rosso al primo giro | Banale | R2 | Le rotte di un modulo nuovo stanno in `api/routes/<modulo>.py` (lo strato `api/` è escluso dal conto); un dato di un altro modulo si legge da una funzione esposta nel suo `__init__.py` (`profiles.pending_proposals`), mai da un suo file interno [controllata da `tests/test_boundaries.py`] |
| R2-2 | Un E2E scriveva con `keyboard.type` subito dopo Ctrl+K: la palette si scarica al primo uso e le lettere andavano perse (palette aperta ma vuota) | Banale | R2 | Dopo Ctrl+K si scrive con `fill` sul campo (aspetta che esista), mai con `keyboard.type` [scritta: nessun controllo sa quale componente è pigro] |
| R2-3 | Un E2E cliccava due link di pagina di seguito aspettando solo l'indirizzo: la prima navigazione veniva interrotta dalla seconda, non arrivava mai e non entrava tra le «pagine recenti» (sul runner lento falliva a giri alterni) | Medio | R2 | Prima del clic successivo si aspetta il titolo della pagina appena aperta (`getByRole("heading")`), non solo l'URL [scritta: nessun controllo vede una navigazione interrotta] |

## R3

## R4

## R5

## R6

## R7

## R8

## R9

## R10
