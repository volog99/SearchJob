# Prove R8b: Candidature a due colonne, Colloquio, Offerta

## Come sono fatte
Schermate 1366×768, tema scuro, movimento ridotto (anche tema chiaro: `*-dopo-chiaro.png`), Ollama spento, backend di
prova (porta 8010, DB nuovo, profilo «Mario Finti» con dieci candidature in tutti gli stati, solo dati finti).
**Prima** = `main` dopo R8 (`R8/candidature-dopo.png`), **dopo** = questo ramo, **prototipo** =
`docs/design/prototipo/index.html`. Si confronta la disposizione, non i dati. Immagini in `R8b/`.

## Tabella
| Parte | Prima | Dopo | Prototipo | Differenze |
| --- | --- | --- | --- | --- |
| Candidature | ![](R8b/candidature-prima.png) | ![](R8b/candidature-dopo.png) | ![](R8b/candidature-proto.png) | Due colonne, linguette con contatore, dettaglio fisso, pagina che non scorre, 7 righe visibili. **Motivate:** il canale è icona più parola; la bacheca resta (`candidature-bacheca-dopo.png`) |
| Bozza | ![](R8b/candidature-bozza-prima.png) | ![](R8b/candidature-bozza-dopo.png) | – | «Controlla e invia» e «Apri il CV» grandi |
| Fatta fuori | – | ![](R8b/candidature-fuori-dopo.png) | – | Nota mostrata nel dettaglio |
| Da fare entro domani | – | ![](R8b/candidature-fare-dopo.png) | – | |
| Vuoto | – | ![](R8b/candidature-vuoto-dopo.png) | – | «Aggiungi una candidatura» e «Vai agli annunci» |
| Aggiungi | – | ![](R8b/aggiungi-fuori-dopo.png) | – | Campo «Nota» |
| Colloquio | – | ![](R8b/colloquio-dopo.png), in fondo: ![](R8b/colloquio-sotto-dopo.png) | ![](R8b/colloquio-proto.png) | «Simula 10 minuti» in testata; tipo come barra unita con «Scelto da me: …»; domande con spunto e fonte; «Chi chiama» con nome, email e telefono; «Da chiarire» e «Domande da fare tu» con i dati della preparazione |
| Colloquio senza AI | – | ![](R8b/colloquio-senza-ai-dopo.png) | – | Nessun pulsante morto: ogni riquadro vuoto dice che serve un'AI e porta a Impostazioni › AI; «Simula 10 minuti» spiega la stessa cosa e porta lì |
| Offerta | – | ![](R8b/offerta-dopo.png), mercato: ![](R8b/offerta-mercato-dopo.png), risposta: ![](R8b/offerta-risposta-dopo.png) | ![](R8b/offerta-proto.png) | Confronto su tre colonne (voce, questa offerta, l'altra) con il valore migliore evidenziato; le voci vuote in una riga con «Aggiungi i dati dell'offerta»; campo RAL salvato in «Rispetto al mercato»; «Rispondi» con email da aprire |
| Contatti, Aziende, Registro | – | `contatti-dopo.png`, `aziende-dopo.png`, `obblighi-dopo.png` | `contatti-proto.png`, `aziende-proto.png` | **Non ridisegnati** (vedi `migliorie/rifinitura.md`); nel Registro solo le righe nuove |

## Numeri
- Backend: `tests/applications/test_r8b.py`, `tests/offers`, `tests/obligations`: 61 passati.
- Frontend: 7 file di unit test di Candidature, Colloquio e Offerta: 73 passati, 0 falliti.
- E2E nuovo `frontend/tests/candidature-r8b.spec.ts` (7 test) e specifiche adattate: li esegue la CI.
- Immagini a 1366×768 e 1920×1080 (`*-1920.png`), dati finti realistici (domande, «Da chiarire», benefit, due offerte
  confrontate, otto annunci per il mercato). L'app è solo scura: le `*-chiaro.png` sono la stessa schermata.

## Clic dei flussi (conteggio dal codice e dai test, 06/12/2026)
| Flusso | Clic | Come |
| --- | --- | --- |
| 5, bozza → invio | 2 | «Controlla e invia», poi «Conferma» nell'anteprima; senza conferma nulla parte |
| 7, «Candidati» da un annuncio | 1 | crea solo la bozza |
| 8, «Da solo» | non misurabile | non costruito (voce 8, assegnata in `migliorie/rifinitura.md`) |
| 11, fissare un colloquio | 3 + digitazione | campo data, campo ora, «Salva colloquio» |
| 17, esito del colloquio | 2 (4 con le note) | «Bene / Così così / Male»; note e «Salva nella candidatura» |
| 21, rispondere a un'offerta | 2 | la scelta, «Apri l'email pronta» |
| Simulare un colloquio | 2 | «Simula 10 minuti» in testata, «Inizia» |
| RAL nel confronto con il mercato | 1 + digitazione | «Salva la RAL» |
