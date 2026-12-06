# Errori del ridisegno variante F

Piano: `docs/superpowers/plans/2026-12-06-ridisegno-variante-f.md`. Ogni tappa scrive solo sotto la sua
intestazione, così le PR in parallelo non toccano le stesse righe. Stesse colonne di `errori.md`, numero libero;
R10 li riunisce con `py -3 -I scripts/riunisci_errori.py`.

Colonne: `| # | Errore | Gravità | Fase/Task | Regola applicata |`.

## R1

| R1-1 | Un test controllava un numero di riga fisso di `index.css` (`anti-ai.test.ts`): riscrivere il blocco dei token lo ha spostato e il test è andato rosso | Banale | R1 | Dopo aver cambiato un file di stile, cercare nei test il suo nome con il numero di riga (`grep -rn "index.css:" frontend/tests`) prima del push [scritta: nessun controllo automatico può sapere quali test citano un file di stile] |
| R1-2 | Il piano chiedeva schermate prima/dopo nel browser, ma con Ollama acceso non si possono fare (J2-9): la prova è rimasta fuori dalla PR | Medio | R1 | La regia spegne Ollama prima di dare la tappa che chiede schermate, o scrive nell'incarico che le fa lei [scritta: dipende dallo stato del PC della regia, non dal codice] |

## R2

## R3

## R4

## R5

## R6

## R7

## R8

## R9

## R10
