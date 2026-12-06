# Rifiniture: note per sezione

## palette

- **Barra di stato, «scorciatoie» (controllo del 06/12/2026, 1366×768, tema scuro):** nessun difetto. A pannello
  chiuso «? scorciatoie» e «Ctrl K cerca o esegui» sono interi e distanziati. Nella schermata con l'Assistente aperto
  la parte destra della barra è coperta dal pannello laterale (è lo strato scuro del pannello, non un troncamento).
  Nessuna modifica a `StatusBar.tsx` (è dove interviene R9, spesa AI).
- **Assistente, intestazione (fuori dall'ambito della PR):** nella stessa schermata «Nuova conversazione» tocca il
  pulsante di chiusura in alto a destra. Da sistemare nella tappa dell'Assistente, non qui.
- **«Cerco…» nella palette:** compare anche durante l'attesa prima della richiesta (`isSearching`), non solo a
  richiesta in volo; prova `palette-firma.test.tsx`.
