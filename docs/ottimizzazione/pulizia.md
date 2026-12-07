# Pulizia: retrospettiva del blocco (07/12/2026)

Piano: `../superpowers/plans/2026-12-06-pulizia.md`. Tappe 0–6 unite; 7 (spostamento) e 8 (misure «dopo») rinviate,
quindi **il guadagno complessivo prima/dopo non è ancora misurato**. L'unico misurato è la 5a: ricerca a caldo -18%
(`pulizia-misure.md`).

## Consumo
`token_audit.py` sulla sessione di regia del 07/12 (15 subagent); la sessione del 06/12 non è misurata.

| | Risposte | Cache scritta | Cache letta | Uscita |
|---|---|---|---|---|
| Regia | 104 | 189k | 14,5 M | 29k |
| 15 subagent (esecutori e revisori) | 330 | 885k | 19,1 M | 209k |
| Totale | 434 | 1,07 M | 33,6 M | 238k |

## Sprechi
- Regia: 43% della cache letta con 29k di uscita (contesto lungo): vale la regola 13 di `regia.md` (compattare).
- Due tappe in più sulla versione personale (1b, 1c) per difetti trovati in revisione, e due giri per il 5a (blocco
  SQLite): le prove della copia e dei lock andavano chieste già nel primo incarico.
- Il codice morto del frontend è passato da tre PR (#220, #239, #265) perché i file erano occupati dal ridisegno.
- Il rimando di `architettura.md` è stato fatto con molte PR aperte che toccano quel file: avranno un conflitto.

## Errori ripetuti (obiettivo 0)
`riunisci_errori.py`: 179 voci riunite (di tutti i blocchi chiusi, non solo la pulizia), 12 segnalate «RIPETUTO».
Lette una per una: 3 false (863, 870, 914), **9 vere**, quindi obiettivo mancato.

| Voci | Famiglia | Stato del controllo |
|---|---|---|
| 823, 951 | attese E2E sul testo; unione a mano | già rafforzato (`e2e-schemi.sh`, `bash_guard.py`) |
| 915 | testo grezzo dell'eccezione | il controllo ha funzionato in CI |
| 841, 864 | E2E orfani di un elemento spostato | lezione E2E estesa |
| 911, 917 | orari del server | lezione frontend; resta da fare: `regole-vietati.test.ts` vede `new Date(x).toLocale…`, non il confronto con `new Date(x)` |
| 935 | scarto di fuso fisso | resta da fare: nessuna regola generale, solo `test_discards.py` |
| 795 | `write_text` senza `newline` | lezione script; resta da fare: nessun controllo generale |
