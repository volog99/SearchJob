# Fase 9 — consumo e ottimizzazioni

## Consumo per blocco
| Blocco | PR | Chi | Note |
|---|---|---|---|
| L — Gmail | #72 | sessione principale | spec, guida e verifica SMTP+IMAP in una PR |
| M — Controllo delle azioni | #73 | sessione principale | un solo intercettore axios invece di toccare ogni pulsante |
| A0 — Avanzamento | #74 | sessione principale | `tasks.report()` con contextvar: nessun id del task da passare |
| A — Documenti | #75 | sessione principale | nessuna libreria nuova (iframe del blob, `<pre>`) |
| B — Proposte automatiche | #76 | sessione principale | un test lento (61 s) ha rivelato il blocco SQLite (n. 149) |
| C — CV aggiornato | #77 | sessione principale | riuso di `delete_document` per le versioni vecchie |
| D — Lettera del profilo | #78 | sessione principale | segno `auto` sulle chiamate AI per il tetto mensile |
| E — Ricerca | #79 | sessione principale | la barra legge la stessa query del pannello «Attività» |

Nessun subagente nelle milestone: un check completo (~8 minuti) per milestone, lanciato in background mentre si
legge il codice della milestone successiva (senza modificarlo).

## Sprechi trovati
- **Blocco SQLite da sessioni separate** (n. 148, 149): `report()` e `submit_debounced()` chiamati con una scrittura
  aperta aspettano fino a 30 s. Trovato solo perché un test durava 61 s invece di 1.
- **Test che dipendevano dal vecchio comportamento** (conferma manuale delle proposte, pulsante di ricerca sempre
  attivo): si aggiornano nello stesso commit, con un test nuovo per il comportamento nuovo.

## Ottimizzazioni applicate
- Regola nella skill `searchjob-dev`: le funzioni che scrivono con una sessione propria si chiamano dopo il commit.
- Lettura del codice della milestone successiva durante il check completo: zero tempo morto, nessuna modifica.
- Mock nelle E2E della lettera e della ricerca: nessuna AI e nessuna attesa vera.
