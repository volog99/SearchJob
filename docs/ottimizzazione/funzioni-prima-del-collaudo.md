# Funzioni prima del collaudo: retrospettiva del blocco (07-08/12/2026)

Tappe: T1 (rete LinkedIn), T3b (dati ESCO scaricati), T4 (contratto), T6 (calendario), T7 (affidabilità dell'azienda),
T8 (corsi su misura), T9 (concorsi), T10a e T10b (Andamento). Unite con la PR di gruppo #234 (T3b, T4, T6–T9), #263
(T1), #281 (correzione di T1) e #285 (T10).

## Cosa è andato bene
- Il gruppo #234 ha ridotto i conflitti: le cinque PR assorbite (#238, #264, #226, #233, #267) sono state chiuse
  senza rifare i test una per una.
- La decisione del capo su T1 (contatto ritrovato altrove resta «manuale», senza i campi solo di LinkedIn) è
  diventata una correzione piccola con un test, senza migrazione (`source_url` del link «linkedin» tiene
  `solo-rete:<campi>`).

## Sprechi e rossi ricorrenti
- **T10 aspettava #271 per 4 ore** (una bozza ferma): la coda delle PR dipendenti va dichiarata nel piano, con chi la
  sblocca. Il rebase di T10 è stato un cherry-pick di 4 commit sopra il main nuovo: i file generati (client, `MAPPA.md`)
  confliggono sempre e si risolvono prendendo quelli di main e rigenerando con `scripts/client.sh`.
- **Due rossi di CI su T10 che il locale non vedeva** (`tsc` sui test e sulla forma delle date): `bunx tsc --noEmit -p .`
  e `bun test ./tests/unit/regole-vietati.test.ts` vanno eseguiti sui file frontend toccati prima del push.
- **Nome duplicato nello schema OpenAPI:** due modelli `Report` (inchiesta e andamento) diventano
  `searchjob__…__Report` nel client e rompono il TypeScript dell'altro. Un modello esposto dall'API ha un nome unico.
- **Test dipendente dall'ordine** (`test_weekly`, un esperimento lasciato da un altro test): le asserzioni su elenchi
  completi si scrivono sul contenuto che conta, non sull'uguaglianza.
- **Instabile su Windows:** `tests/jobs/test_esco_install.py::test_occupation_pages_go_in_parallel_and_a_429_brakes_them`
  (conteggio dei parallelismi) è rosso una volta su Windows in #285, verde in #234.

## Da fare al collaudo
Aprire a mano l'indirizzo dell'Albo agenzie; indirizzi Coursera, edX e Federica non verificati.
