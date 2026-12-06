## Cosa cambia
Tappa F3 del piano `2026-12-05-finestra-collaudo.md`: la finestra del collaudo (`/collaudo`), solo frontend.
- **Finestra a sé** (560x820) dalla voce «Collaudo» sotto «Monitor» (solo amministratore), senza barra laterale. Due viste: elenco e scheda (Esc o «Elenco» tornano alla stessa posizione).
- **Elenco**: giro (menu dei giri passati, in sola lettura, «Nuovo giro» con conferma), avanzamento per colonna, gruppi con celle, ricerca e menu «Filtri · N» (esito, colonna, esce dal PC, cambiate dal giro precedente; i filtri restano tra una visita e l'altra). Frecce, `/`, Invio.
- **Scheda**: passi, atteso, difetti noti, le due colonne con l'ultima prova (l'altra installazione in sola lettura), «Inizia prova» / «Riprova (dopo PR #n)», modulo con esito, gravità, causa, titolo, PR, nota e screenshot (Ctrl+V, trascinamento, scelta del file, anteprima con «Togli»), vista grande con frecce ed Esc, righe del Monitor della prova (`Monitor/EventList` riusato), storia.
- **Dal vivo**: `hooks/useLiveStream.ts` è il ciclo SSE del Monitor estratto e reso comune; `useMonitorStream` lo usa senza cambiare comportamento (`monitor.test.tsx` invariato e verde). `useCollaudoStream` tiene l'ultima prova per voce e colonna.
- **Stati vuoti**: senza giri «Apri il primo giro»; registro non disponibile: messaggio con il percorso.
- **Grafica**: colori e nomi del prototipo solo in `components/Collaudo/tema.css`, sotto `.collaudo`; un test cerca colori scritti nei `.tsx`.
- Avvisi (toaster) spenti anche in `/collaudo`; `routeTree.gen.ts` rigenerato.
- Test: `tests/unit/collaudo.test.tsx` (22), `tests/collaudo.spec.ts` (4 E2E), `app-toaster.test.tsx` (+1).

## Deviazioni dallo spec e dal mockup
Tutte in `docs/design/migliorie/collaudo.md` (cosa, com'era, cosa è cambiato, perché, prova). Le principali: caratteri di ripiego; nessun «unita/aperta» sulla PR (il registro non salva lo stato); righe del Monitor in un riquadro a scorrimento senza «Mostra tutte»; menu del giro come `select`; firma di `useLiveStream` con la funzione del servizio al posto del percorso; il testo cercato non si ricorda.

## Prove fatte in locale
Solo unitari (happy-dom), `biome`, `tsc`: 22 + 4 test del Monitor/toaster verdi. **L'E2E non l'ho eseguito in locale**: Ollama era acceso (errore J2-9) e l'incarico dice di non spegnerlo; lo esegue la CI.

## Errori nuovi
Nessuno di rilievo (vedi `docs/ottimizzazione/errori-finestra-collaudo-f3.md` solo se la CI ne trova).

## Riga di registro (per il piano)
| 06/12/2026 | F3 | PR #?: finestra del collaudo (elenco, filtri, scheda, esiti del capo, screenshot incollati, dal vivo, giri), `useLiveStream` comune con il Monitor, scostamenti in `docs/design/migliorie/collaudo.md` |

🤖 Generated with [Claude Code](https://claude.com/claude-code)
