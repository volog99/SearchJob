# Qualità, velocità e funzioni nuove — consumo e ottimizzazioni

Piano: `docs/superpowers/plans/2026-11-11-qualita-velocita-funzioni.md`.

## Consumo

| Blocco | Chiamate | Token dei subagenti | Tentativi ripetuti | Note |
|---|---|---|---|---|
| Analisi · ricerca online | 90 | 183k | 0 | un subagente; tre tabelle e una classifica |
| Analisi · backend (API, core, AI) | ~60 | 350k | 1 ripresa | interrotto dal limite d'uso e ripreso |
| Analisi · backend (annunci, documenti, CV) | ~70 | 404k | 1 ripresa | come sopra |
| Analisi · codice del frontend | ~60 | 312k | 1 ripresa | come sopra |
| Analisi · interfaccia dal vivo | 86 | 333k | 1 ripresa | 35 voci con schermate e misure; ha dovuto scrivere da sé l'avvio su Linux e i dati finti |
| Spec, piano, domande | ~25 | 0 | 0 | quattro domande di scelta e una di approvazione |
| T1 · sicurezza e privacy (17 voci) | ~75 | 0 | 3 | fatta senza subagenti; 7 commit, 40 test nuovi, 3 guardie verificate con una mutazione |
| T2 · bug del backend (19 voci) | ~110 | 0 | 6 | fatta senza subagenti; 7 commit; backend 1849 verdi, E2E 177 verdi al primo giro; 60 test nuovi (rossi prima della correzione); helper nuovi: `applications.accounts.pick_account`, `clock.day_start`/`local_date`, `providers.base.readable`, `tests/utils/locks.write_lock_free` |

## Sprechi trovati e ottimizzazioni applicate

- **Cinque subagenti insieme** hanno esaurito il limite d'uso: quattro si sono fermati e sono stati ripresi. Regola 233:
  al massimo tre in parallelo. Le tappe di correzione si fanno senza subagenti: ogni voce ha già file e riga nel rapporto.
- **Un `grep` su un file generato** ha portato 20 KB nel contesto (regola 228, aggiunta anche alla skill).
- **`scripts/mig.sh`** falliva in silenzio senza `.env`: ora imposta da solo i valori di prova (regola 229).
- **Test scritti a gruppi:** i test di più voci vicine si scrivono in un solo comando e si lanciano una volta per vedere
  il rosso; poi una sola modifica con uno script Python ad ancore di testo (niente Edit uno per uno, niente riletture).
- **Helper unici al posto di correzioni sparse:** `jobs.clean` (testo esterno), `core.throttle` (tentativi),
  `webpolicy.guard_requests` (browser), `profiles.delete.owner_cleanup` (file e segreti). La skill li elenca nella
  checklist nuova «sicurezza delle rotte», così la prossima funzione li riusa senza cercarli.
