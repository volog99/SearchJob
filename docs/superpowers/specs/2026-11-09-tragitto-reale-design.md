# Tragitto reale — Specifica di design

Nuova funzione approvata il 2026-11-09. Si collega a Preferenze (`radius_km`), agli Annunci (scheda e filtri), al
Confronto offerte e a `jobs/geo.py` (`distance_km` e coordinate dei comuni).

## 1. Obiettivo

Sapere quanto costa davvero arrivare al lavoro, in tempo e in denaro, e vedere il **netto reale**: netto meno il
costo del tragitto. Oggi c'è solo la distanza in linea d'aria.

## 2. Calcolo

- **Auto, bici e a piedi:** tempo e km su strada con il server pubblico **OSRM**, che usa i dati di
  OpenStreetMap ed è gratuito.
  - **Uso personale e leggero:** al massimo 1 richiesta al secondo, con l'attribuzione «© OpenStreetMap
    contributors, OSRM».
  - **Cache permanente** per coppia di comuni (origine → destinazione): ogni percorso si chiede una volta sola.
  - **Indirizzo configurabile** (`routing_url` nelle impostazioni), per chi vuole usare un server OSRM proprio.
- **Mezzi pubblici:** stima = km su strada ÷ velocità media (25 km/h in città, 40 km/h tra comuni) + 10 minuti
  di attesa. Compare sempre con l'etichetta **«stima»**: non si usano orari reali.
- **Andata e ritorno:** tempo giornaliero e mensile, con 21 giorni lavorativi predefiniti, modificabili.
- **Costo mensile:**
  - **auto:** km giornalieri × giorni × consumo (l/100 km o kWh/100 km) × prezzo, dalle Preferenze. Pedaggi e
    parcheggio sono facoltativi, inseriti a mano;
  - **mezzi:** abbonamento mensile indicato nelle Preferenze;
  - **bici e a piedi:** 0 €.
- **Netto reale** = netto mensile (`jobs/salary.py`) − costo mensile del tragitto.

## 3. Interfaccia

- **Preferenze:** mezzo abituale (auto, mezzi, bici, a piedi), consumo, prezzo del carburante, abbonamento,
  giorni lavorativi al mese, **massimo minuti di viaggio**. Tutti facoltativi.
- **Scheda annuncio:** «25 min in auto · 18 km · circa 95 €/mese · netto reale 1.405 €». Chi ha scelto i mezzi
  vede «stima» accanto.
- **Filtro** «entro N minuti» accanto al raggio in km. Un annuncio senza tempo calcolato resta visibile, con
  «tempo non calcolato».
- **Confronto offerte:** righe del tragitto e del netto reale.

## 4. Dati

- `RouteCache`: `origine` (codice ISTAT del comune), `destinazione`, `modo`, `km`, `minuti`, `calcolato_il`.
  Dati non personali, condivisi tra i profili.
- **Calcolo pigro:** si calcola quando si apre la scheda o il confronto, oppure in blocco a fine ricerca entro un
  limite di richieste per giro, sempre 1 al secondo.

## 5. Privacy

- **Si inviano solo le coordinate del centro dei comuni,** mai l'indirizzo dell'utente né quello dell'azienda.
- **Nessuna AI coinvolta.**

## 6. Casi limite

| Caso | Comportamento |
|---|---|
| OSRM non raggiungibile o limite superato | Si usa la distanza in linea d'aria × 1,3 con l'etichetta «stima»; nuovo tentativo più tardi |
| Comune dell'annuncio sconosciuto | «Tempo non calcolato» |
| Lavoro da remoto | Nessun tragitto; netto reale = netto |
| Preferenze vuote | Tempo mostrato; costo «—» con l'invito a indicare il consumo o l'abbonamento |
| Comune dell'utente mancante | Tragitto non calcolato, con l'invito a completare la scheda |

## 7. Test

Server OSRM finto (`httpx.MockTransport`), nessuna chiamata vera.
- **Calcolo:** risposta OSRM → minuti e km; cache (seconda richiesta senza chiamata); limite di 1 al secondo.
- **Costi:** auto, mezzi e bici; netto reale.
- **Ripiego** se OSRM fallisce, con l'etichetta «stima».
- **Filtro** per minuti.
- **Privacy:** la richiesta contiene solo le coordinate dei comuni.
- **E2E:** preferenze → scheda annuncio con tempo, costo e netto reale.

## Fonti
- Policy del server dimostrativo OSRM: https://github.com/Project-OSRM/osrm-backend/wiki/API%20Usage%20Policy
- https://map.project-osrm.org/about.html
