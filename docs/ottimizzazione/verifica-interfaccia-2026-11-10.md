# Verifica dell'interfaccia (10/11/2026)

## Cosa è stato fatto
- Verifica completa dell'interfaccia: pulsanti, percorsi, spazi, testi e telefono a 390 px.
- Correzioni a lotti: A (#96), B (#98), C (#100).
- Funzioni nuove: annunci scartati e bozza della risposta alle offerte (#99), gestione profili (#101),
  profilo a mano (#102).
- Ritocchi finali (questa PR): X delle finestre, dei pannelli e degli avvisi a 40px sul telefono,
  casella «Lavoro qui ancora» con area tattile da 40px, email intera nel menu dell'utente,
  «Dashboard» diventa «Pannello» ed «Email» come sezione o canale diventa «Posta».

## Consumi dei subagenti

| Lavoro | Token | Chiamate |
|---|---|---|
| Lotto A | 157k | 214 |
| Merge e verifica del lotto A | 110k | 60 |
| Secondo merge del lotto A | 52k | 11 |
| Lotto B | 121k | 154 |
| Merge del lotto B | 139k | 77 |
| PR A | 105k | 119 |
| Merge della PR A | 110k | 57 |
| Lotto C | 150k | 198 |
| Merge del lotto C | 132k | 70 |
| PR B | 75k | 102 |
| Merge della PR B | 132k | 68 |
| PR C | 84k | 128 |
| Merge e verifica della PR C | 107k | 128 |

## Sprechi trovati e ottimizzazioni applicate
- Script di verifica sbagliati, con più giri (il primo «Chiudi», l'Invio prima di `aria-selected`):
  conviene attendere lo stato prima di agire.
- Riavvii con la cassaforte chiusa.
- 4 riavvii per la procedura guidata.
- Doppio merge perché main è avanzato nel frattempo: il merge di origin/main si fa subito prima dei
  test finali.
- `start.sh | tail` bloccato: regola nuova (n. 192 in `errori.md`).
- I merge con verifica nel browser costano quasi quanto lo sviluppo: la verifica nel browser si può
  fare nello stesso agente che sviluppa.

## Ancora aperto
- `cv/render.py` `_store` lascia i CV in fase «caricato» con avanzamento 5 (il frontend lo aggira).
- Test forse instabile `test_concurrent_send_due_respects_cap`.
- Gli E2E nuovi (`annunci-scartati`, `offerte-bozza`, `profile-manual`) sono scritti ma non eseguiti
  con la suite E2E completa.
