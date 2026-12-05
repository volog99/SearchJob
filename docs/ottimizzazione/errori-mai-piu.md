# «Errori mai più»: chiusura del blocco (05/12/2026)

Piano: `../superpowers/plans/2026-12-05-errori-mai-piu.md`. Dettagli per categoria: `copertura-errori.md`.

## Misura

| | Prima (E1) | Dopo (E5, `py -3 -I scripts/copertura_errori.py`) |
|---|---|---|
| Voci | 551 | 603 |
| Con un controllo automatico | 111 (20%) | 261 (43%) |
| Solo scritte | 440 | 342 (Banale 170, Medio 171, Grave 1, Critico 0) |
| Grave solo scritti | 6 | 1 |

L'obiettivo «Grave e Critico al 100%» non è raggiunto per una voce: la 704 (cognome in chiaro verso il cloud), arrivata
con la prova reale P5. La corregge la PR #101 (D1), che fa citare alla regola della 704 i suoi test e svuota
`EXCEPTIONS`: con la sua unione l'obiettivo è raggiunto.

## Da ora (per costruzione)

- `scripts/controlla_errori.py` (in `check.sh` e CI) rifiuta una voce nuova senza un controllo esistente o
  «[scritta: motivo]»; Grave e Critico solo con un controllo. Le voci storiche sono riconosciute dal testo dell'errore
  (`errori-storiche.txt`, bloccato da un test), non dal numero. Un Grave o Critico senza controllo è rifiutato anche se storico, senza eccezioni (`EXCEPTIONS`, vuoto dalla #101, può solo calare).
- `scripts/riunisci_errori.py` segnala «RIPETUTO» (`categorie-errori.json`); la PR di chiusura rafforza il controllo.

## Ripetuti di questo blocco (obiettivo 0)

| Voci | Che cosa | Esito |
|---|---|---|
| 692, 693, 698 | Script di modifica con barre rovesciate nel comando (famiglia della 624) | `bash_guard.py` ferma anche lo script scritto con `cat <<` ed eseguito nello stesso comando |
| 701 | `cat > /dev/null` senza ingresso, come la 673 (non segnalata dallo script) | `bash_guard.py` lo ferma |
| 696 | Segnalata, ma è un difetto trovato dal controllo della 401: falso positivo | nessuna azione |

4 ripetuti veri, 2 dei 3 segnalati dallo script (692, 698; 693 e 701 trovati leggendo).

## Limiti

- «Automatico» vuol dire che la regola cita un controllo che esiste, non che quel controllo copra davvero l'errore:
  quello lo guarda la revisione.
- La somiglianza di RIPETUTO è testuale (precedente citato per numero o due parole della categoria): ha falsi positivi
  (696) e falsi negativi (693, 701). Copre le 11 categorie con un controllo; stato condiviso, mobile, processo e lezioni
  restano fuori.
- Riscrivere il testo di una voce storica la rende nuova. Aggiungere righe a `errori-storiche.txt` aggira la regola: non
  si fa.
- Le impronte coprono solo le voci in `main` alla chiusura: le PR aperte prima di E5 devono adeguare le loro voci.

## Costo del blocco (subagent, circa)

E1 360k, E2 390k, E3 380k, E4 200k, Haiku 300k: circa 1,6 milioni di token, E5 esclusa.
