## Cosa cambia
- **Candidature a due colonne:** linguette con contatore (Tutte, Da fare entro domani, In attesa di risposta, Chiuse), elenco a sinistra, dettaglio fisso a destra, frecce su/giù, indirizzo che ricorda la scelta, pagina che non scorre a 1366×768 (almeno 7 righe). Stati vuoto ed errore con «Riprova».
- **«Candidati»** (Annunci, Aziende, Pannello, Assistente) crea solo la bozza: nessun invio senza «Conferma». Test che lo prova.
- **Pagina del Colloquio** (`/candidatura/colloquio/$id`): tipo, esito, note salvati nella candidatura, domande probabili, «Chi chiama», «Da chiarire», «A portata di mano».
- **Pagina dell'Offerta** (`/candidatura/offerta/$id`): confronto con «non indicato», «Rispetto al mercato» (annunci veri, 60 giorni, 30 km, meno di 5 = «non bastano»), risposta come email da aprire (`mailto:`), nulla parte dall'app. `/offerte` rinvia alle Candidature.
- «Aggiungi»: campo «Nota». Migrazione `0107` (note, tipo/esito/note del colloquio). Registro: righe di colloquio, offerta e candidature fuori.
- Prove e schermate in `docs/prove/ridisegno/R8b.md`, migliorie in `docs/design/migliorie/R8b.md`.

## Deviazioni dallo spec e dalla lista
Non fatti (motivi in `docs/design/migliorie/rifinitura.md`): «Da solo» F20-F22, F24, copia intera dell'annuncio F26, ridisegno di Aziende e agenzie (F45-F47), Contatti a due colonne, grafica del Registro, «Chi conosco qui». «Simula il colloquio» sta nelle domande e non in testata.

## Errori nuovi
R8b-1..4 in `docs/ottimizzazione/errori-ridisegno.md`.

## Prove
Backend 38 passati (`test_r8b`, `test_market`, `obligations`); frontend 66 passati su 7 file (prima del merge), 28 dopo; tsc pulito. E2E: `candidature-r8b.spec.ts` e specifiche adattate, in CI.

## Riga di registro
R8b (PR #<n>): Candidature a due colonne, «Candidati» solo bozza, pagine Colloquio e Offerta, nota e mercato; aperti: F20-F22, F24, Aziende/Contatti/Registro grafici.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
