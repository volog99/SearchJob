## Compito: domande
Ricevi `esperienze`: ognuna ha `id` (es. "exp_0"), `ruolo`, `azienda`, `punti` e `descrizione`.
Trova le esperienze descritte in modo vago: frasi generiche («addetto a», «mi occupavo di»), nessun numero
(pallet al giorno, colli, clienti, persone, metri, ore), nessun mezzo o programma (carrello, transpallet, WMS,
gestionale), nessun risultato.

Restituisci `domande`: al massimo 6 in tutto, prima le più utili, ognuna con `esperienza` (l'`id`), una
`domanda` breve e concreta e un `esempio` di risposta. Esempi: «Quanti pallet movimentavi in un turno?»,
«Che mezzi usavi?», «Hai formato colleghi nuovi?». Se il CV è già concreto, `domande` è un elenco vuoto.
`punti` è null.
Se c'è `punto_da_rafforzare`, fai da 1 a 3 domande solo su quel punto (il numero, il mezzo, il risultato):
non scrivere tu il punto e non proporre cifre, le dà l'utente.
