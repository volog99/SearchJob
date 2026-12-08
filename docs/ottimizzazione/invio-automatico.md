# Invio automatico avanzato: retrospettiva del blocco (07-08/12/2026)

Tappe I0–I11, unite con #235 e #266 (I0), #231 (C0 e I4a), #252 (I1a, I1b, I2, I3, I1c), #271 (I4b, I6, I7, I8, I5,
I5b, I9 e colonne di «Andamento»), #274 (aggancio), #270 (I10) e #287 (I11).

## Numeri
| Misura | Valore |
|---|---|
| Voci del blocco in `errori.md` (da 1014 a 1100, quelle dell'invio) | 75: 24 Gravi, 36 Medie, 15 Banali |
| Errori ripetuti (obiettivo 0) | 3: voci 1021, 1064, 1100 |
| Tappe rifatte | I2: tre versioni di `provenance` (voci 1034-1036) |
| Commit con trailer nelle 8 PR unite (somma dei corpi) | 385 Opus, 100 Sonnet |
| Difetti gravi per modello (Sonnet contro Opus) | non misurato: il registro non dice chi ha scritto il codice |
| Tappe fallite per modello | non misurato |
| Token e ore per tappa | non misurato |
| #287 | 1 correzione di CI (mutazione sopravvissuta, esecutore Sonnet); revisione Opus del delta senza Gravi |

## Errori ripetuti
- **1021 (date senza fuso, categoria «Date e fusi orari»):** rafforzato. `tests/test_error_rules_code.py`
  (`test_1021_dates_keep_their_timezone`) ora vieta `replace(tzinfo=None)` fuori dai due file ammessi. Limite: non
  vede una data nata senza fuso (letta da SQLite o da un parser).
- **1064 (numero di migrazione doppio dopo il merge):** nessun controllo nuovo. `tests/test_migrations_heads.py`
  rifiuta già numeri doppi e due teste, in CI. Anticiparlo al pre-push richiede Alembic, e l'hook non esegue test.
- **1100 (`timeout` su `mutazioni.py`, ricorrenza della 923):** nessun controllo nuovo in questa PR. Un processo
  ucciso non può ripristinare in modo affidabile su Windows; il file mutato si vede con `git status`. Proposta, da
  decidere: `bash_guard.py` rifiuta `timeout` davanti a `mutazioni.py` (è configurazione degli agenti, non si cambia in
  una PR di soli documenti).

## Cosa è andato bene
- Unione a gruppi con revisione per tappa: la revisione del gruppo ha trovato difetti Gravi tra tappe (voci 1031,
  1053, 1054).
- «Da solo» è rimasto spento fino a I11: nessun invio vero durante il blocco.

## Sprechi
- Merge e riallineamenti della pila: voci di allineamento (1030, 1037, 1040, 1047, 1050, 1051, 1079).
- Guardie di mutazione scoperte solo in CI (1033, 1089, 1090).
- CI affollata e partenze mancate delle bozze (note di passaggio del piano).

## Per il prossimo blocco
- Il registro per tappa annota il modello dell'esecutore: senza, il confronto Sonnet contro Opus non si può fare.
- Chi aggiunge un interruttore prova anche lo stato acceso (voci 1082-1086).
