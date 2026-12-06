# Rifinitura: punti aperti dopo i voti dei critici

Per ogni tappa: cosa il critico ha segnalato e non è stato chiuso nella tappa, con dove va.

## R8 (Candidature, Aggiungi, anteprima dell'invio): critico 7/7/7, senza bloccanti

Chiusi nell'ultimo giro (06/12/2026): nel pannello della bozza «Stato» è il menu del progetto (`Select`) e la data
del colloquio è il campo data del progetto con l'ora in un menu (niente `datetime-local`); «Elimina bozza» sta in
fondo, sotto una linea; l'elenco a 1366×768 ha 8 px in meno sopra le linguette (la settima riga finisce a 47 px dalla
barra di stato). Immagini rifatte in `docs/prove/ridisegno/R8/`.

Non chiusi qui: tutti i punti sono passati in R8b (06/12/2026), con il criterio del voto finale, in
`docs/design/migliorie/R8b-lista.md`.


## palette

- **Barra di stato, «scorciatoie» (controllo del 06/12/2026, 1366×768, tema scuro):** nessun difetto. A pannello
  chiuso «? scorciatoie» e «Ctrl K cerca o esegui» sono interi e distanziati. Nella schermata con l'Assistente aperto
  la parte destra della barra è coperta dal pannello laterale (è lo strato scuro del pannello, non un troncamento).
  Nessuna modifica a `StatusBar.tsx` (è dove interviene R9, spesa AI).
- **Assistente, intestazione (fuori dall'ambito della PR):** nella stessa schermata «Nuova conversazione» tocca il
  pulsante di chiusura in alto a destra. Da sistemare nella tappa dell'Assistente, non qui.
- **«Cerco…» nella palette:** compare anche durante l'attesa prima della richiesta (`isSearching`), non solo a
  richiesta in volo; prova `palette-firma.test.tsx`.
