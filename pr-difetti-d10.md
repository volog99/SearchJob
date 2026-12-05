## Cosa cambia
Difetto D10 (voce 3 di `errori-difetti-p5-d7.md`): `clean_message` trasformava l'ultima riga del traceback
(«RuntimeError: smtp 535 …») nella frase generica, così «Indaga» non riceveva il testo tecnico delle azioni HTTP.

- `actions.service.clean_log_line`: per le righe del registro dirette all'indagatore. Tiene il testo tecnico
  dell'eccezione e toglie segreti (`chiave=valore`, Bearer, token), credenziali negli indirizzi
  (`https://utente:password@host`), parametri dopo «?» (`core.errors.redact`), email, cartella dell'utente (entrambe
  le forme del percorso), poi `pseudonymize()`. `clean_message` resta per i testi mostrati all'utente e condivide la
  stessa pulizia (`_scrub`), quindi anche i messaggi del registro delle azioni ora mascherano credenziali e parametri
  degli indirizzi.
- `investigate`: le righe passano da `clean_log_line`, sia per le azioni HTTP sia per i lavori in background. Il filtro
  per utente di D7 non cambia, e restano `mask_owner` e `run_role` (che pseudonimizza prima del cloud, `data` di
  default = testo personale).
- Il testo dell'AI mostrato all'utente (`causa`, `soluzione`) passa da `without_exception_names`: niente
  «RuntimeError» o «(SMTPAuthenticationError)», anche se il modello li riprende dal registro (regola 165). Nel prompt
  dell'indagatore c'è anche una riga apposita.
- Tre guardie nuove in `GUARDS` di `scripts/mutazioni.py`, ciascuna verificata con `mutate.sh`.

Test: prima il test rosso con due utenti finti, su ciò che riceve il `FakeProvider` attraverso il vero `run_role`
(`test_investigate_log.py::test_investigator_gets_the_technical_line_without_secrets`); poi i test di unità e del
falso positivo in `test_messages.py`.

## Deviazioni dallo spec
Nessuna sul criterio. In più rispetto all'incarico (scelta mia, prudente): il filtro dei nomi di eccezione
sull'uscita dell'AI e la cartella dell'utente tolta anche dalle righe HTTP (prima la toglievano solo i lavori in
background).

## Errori nuovi
`docs/ottimizzazione/errori-difetti-p5-d10.md`: 3 voci (cartella dell'utente nei traceback HTTP verso l'AI,
credenziali negli indirizzi mascherate a metà, regola 165 sull'uscita dell'AI). La voce 3 di
`errori-difetti-p5-d7.md` ora cita il test.

## Riga di registro (per il piano e la roadmap)
- Registro: `D10 | «Indaga» riceve la riga tecnica del traceback (clean_log_line), senza segreti, credenziali negli indirizzi né cartella dell'utente; risposta dell'AI senza nomi di eccezioni | PR #123 | fatto`
- Roadmap: «Difetti P5 D10: all'indagatore arriva il testo tecnico dell'errore delle azioni HTTP, ripulito da segreti e dati personali, sempre con il filtro per utente di D7.»

🤖 Generated with [Claude Code](https://claude.com/claude-code)
