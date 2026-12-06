## Cosa cambia
Tappa **R4** del ridisegno variante F: Pannello, Statistiche, Annunci.
- **Voto 1-10 ovunque negli Annunci:** `vote` e `home_score` nell'API degli annunci (`jobs/vote.py` è l'unica funzione), voto con quadrante e numero in lista, nel dettaglio (64 px, «8/10 · Molto buono · 84 punti», «Perché 8/10», «Sopra la soglia (voto 7)»), nei migliori annunci del Pannello e nei cerchi della mappa (voto migliore del punto, colore = tragitto).
- **Elenco:** separatore «Sotto il voto 7», filtro «Sopra la soglia», ordine «Migliori vicino a casa» (F9: punteggio − 1 per minuto oltre i 15, la riga lo spiega).
- **Limite d'età (F10):** `jobs/age_limit.py` riconosce «età massima N anni», «massimo N anni di età», «fino a N anni» e scrive una nota nel «Perché»; mai punteggio o esclusione; «massimo 3 anni di esperienza» non scatta.
- **Salva con Annulla (F17/F18):** avviso «Annuncio salvato» con Annulla che annulla la riga di «Le mie azioni»; «Salvato alle …» nella barra di stato; il pannello si rilegge subito.
- **Briciole di pane** in testata (Pannello, Annunci › titolo, Confronto, Statistiche) e **contatore vero** sulla voce «Annunci» (`GET /profiles/{id}/menu-counts`).
- **Pannello:** numeri in una fascia, niente titolo con la data, «Nuovi annunci migliori» con quadrante.
- **Statistiche:** nuova rotta `/statistiche` (`/risultati` rinvia), riquadro «Voti degli annunci» dal 10 all'1 (F7, `vote_distribution` in `GET .../insights`).
- **Confronto:** tinta salvia e riga «Voto». **Involucro** `NewSearchDialog` («Nuova ricerca») per R5. Testo a 14 px in queste pagine.
- Prove in `docs/prove/ridisegno/R4.md` (schermate prima/dopo/prototipo a 1366×768), migliorie in `docs/design/migliorie/R4.md`, errori in `errori-ridisegno.md` (sezione R4: 5 voci).

## Deviazioni dallo spec
- «Candidati» con bozza e avviso Apri/Annulla resta «Candidatura veloce»: il flusso è di R8 (`useQuickApply`). «Rivaluta» non c'è: nessuna rotta rivaluta un annuncio (funzione nuova).
- L'elenco resta a righe (non tabella con colonne Tragitto/Fonte) e la barra dei filtri è quella di oggi: li decide R5 con la nuova ricerca. `NewSearchDialog` per ora avvia solo la ricerca.
- Pannello senza «Prossimo impegno», «Poi, in agenda» e «Spesa AI» (funzioni nuove / F54 in R9).
- I voti da avviso in Statistiche non sono arancio ma barra più chiara con «da avviso» (arancio solo alla lancetta, spec §2.3).
- Toccati fuori elenco R4, con una riga ciascuno: `_layout.tsx` (una riga: le briciole), `Sidebar/*` (contatore), `Applications/useGoToView.ts` (il rinvio «Risultati» → `/statistiche`), `Dashboard/Funnel.tsx` (link). R8 non deve rimettere `/risultati`.
- Contrasto di «Le mie azioni» e dell'avviso aperti non misurato (lo script misura pagine intere).
- Critico indipendente: lo lancia la regia.

## Autorevisione
Dati calcolati salvati: no (voto e `home_score` si derivano a ogni lettura, nulla da migrare). Opzione provata su ogni stato: ordine «vicino a casa» con tragitto assente e annuncio non valutato; separatore assente con tutti sopra o tutti sotto. Errore su un elemento resta su quell'elemento (Annulla già annullato → messaggio sulla riga). Nessun invio all'AI nuovo. Profilo vuoto: nessun annuncio, nessuna data di nascita, distribuzione vuota (E2E e test). Dato nuovo cancellato con profilo: nessun dato nuovo salvato. Riconoscitore (limite d'età): test del falso positivo.

## Errori nuovi (sezione R4 di `errori-ridisegno.md`)
R4-1 branch creato nella cartella principale (Medio), R4-2 «Le mie azioni» non riletto dopo «Salva» (Medio), R4-3 etichetta cambiata e E2E vecchio (Banale), R4-4 ordine dei test con `db` per primo (Banale), R4-5 `role` su `li` (Banale).

## Riga di registro (testo pronto per il piano)
| R4 | #156 | fatta: voto con quadrante in Annunci, Pannello e mappa, separatore e ordine «vicino a casa», limite d'età nel «Perché», Salva con Annulla in «Le mie azioni», briciole e contatore vero nel menu, `/statistiche` con i voti; «Candidati» e «Rivaluta» restano a R8; critico in `docs/design/migliorie/R4.md` |

🤖 Generated with [Claude Code](https://claude.com/claude-code)
