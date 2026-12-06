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
| Colloquio | – | ![](R8b/colloquio-dopo.png) | ![](R8b/colloquio-proto.png) | Tipo, esito, note, colonna destra. **Diverso:** «Simula il colloquio» sta nelle domande, non in testata; le domande compaiono dopo «Prepara» |
| Offerta | – | ![](R8b/offerta-dopo.png), risposta: ![](R8b/offerta-risposta-dopo.png) | ![](R8b/offerta-proto.png) | Confronto, «Rispetto al mercato», «Rispondi» con email da aprire |
| Contatti, Aziende, Registro | – | `contatti-dopo.png`, `aziende-dopo.png`, `obblighi-dopo.png` | `contatti-proto.png`, `aziende-proto.png` | **Non ridisegnati** (vedi `migliorie/rifinitura.md`); nel Registro solo le righe nuove |

## Numeri
- Backend: `tests/applications/test_r8b.py`, `tests/offers/test_market.py`, `tests/obligations`: 38 passati.
- Frontend: 7 file di unit test di Candidature, Colloquio e Offerta: 66 passati, 0 falliti.
- E2E nuovo `frontend/tests/candidature-r8b.spec.ts` (7 test) e specifiche adattate: li esegue la CI.
- Clic: candidarsi da un annuncio 1 (solo bozza, nessun invio senza «Conferma»); segnare l'esito del colloquio 2;
  rispondere a un'offerta 2 (scelta, «Apri l'email pronta»).
