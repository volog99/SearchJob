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

## R8b (punti rimasti aperti, 06/12/2026)

Non fatti in questa tappa, con il motivo; nessuno rompe un flusso:
- **«Da solo» (F20-F22, voce 8):** impostazioni, limiti e annullamento a 10 minuti non sono stati costruiti; senza un
  motore degli invii in coda non si può provare che nulla parta in automatico. Resta spento come prima.
- **F24 (voce 9)**, «Inviata (segnata da te)» che si chiude con l'email: serve la lettura della posta, fuori dalla tappa.
- **F26:** il link «copia salvata il …» è nel dettaglio; la copia intera dell'annuncio nella pagina no.
- **Aziende (22), agenzie e mappe ATS (23, F45-F47):** non ridisegnate.
- **Contatti a due colonne (24):** non ridisegnata.
- **Registro (25):** aggiunte le righe di colloquio, offerta e candidature fuori; la grafica non è stata toccata.
- **«Chi conosco qui»:** nessun dato di rete; non fatto.
- **«Simula 10 minuti» in testata (voce 13):** il pulsante sta nelle domande probabili.

## R9 (chiavi, spesa AI, agenda, criteri): critico 8/8/8, senza bloccanti

Secondo giro (06/12/2026). Corretto: «Da fare oggi» non ripete colloqui e scadenze già nell'agenda; l'agenda sta a
tutta larghezza sopra «Nuovi annunci migliori», con il prossimo impegno in evidenza.

| Punto | Perché resta aperto | Dove |
| --- | --- | --- |
| Pagina Valutazione con i selettori dei livelli di criteri e affidabilità | il backend è pronto, mancano le schermate | R9b |
| Mini-barre nei riquadri dei numeri | solo grafica, nessun dato nuovo | R9b |
