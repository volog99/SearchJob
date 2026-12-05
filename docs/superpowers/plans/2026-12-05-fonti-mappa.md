# Piano «fonti-mappa»: Transitous, stapply, markercluster

Approvate dal capo il 05/12/2026 (quaderno, voce «sì a Transitous, stapply e markercluster»). Tre tappe in ordine,
una PR ciascuna. Stato del piano: **in attesa dell'ok di Carlo**.

## Correzioni di Carlo (05/12/2026, prevalgono sul testo sotto)
- **Ordine: F2, F3, F1.** F3 e F1 dopo l'unione di #98 (file in comune); F1 anche dopo la scelta sulla licenza.
- **Licenza:** Transitous chiede un progetto open source con licenza e il repo non ne ha. La decide il capo (la
  chiede Carlo); intanto F1 aspetta e nessuno aggiunge un file `LICENSE`.
- **F2 comprende l'uso minimo del catalogo:** nel modulo «aggiungi fonte», cercando un'azienda per nome, l'app
  propone l'URL del suo ATS preso da `catalog/aziende_ats.yaml` (solo ATS con adattatore). Nessuna fonte aggiunta in
  automatico; file assente o vuoto: nessuna proposta e nessun errore. Quindi F2 tocca anche backend e frontend del
  modulo, con i loro test.

## F1 Transitous (complessa: privacy, modello opus)
Regole lette: `User-Agent` con nome, versione e contatto; link visibile a `transitous.org/sources` e attribuzione
OSM; sopra 720 `/plan` in 24 ore va concordato; niente uso commerciale; niente server di staging. L'API corrente è
`GET https://api.transitous.org/api/v6/plan?fromPlace=lat,lon&toPlace=lat,lon&time=…` (durata in
`itineraries[].duration`, secondi); la ricerca di riuso citava la v5.

File: `backend/searchjob/commute/{routing,service}.py`, nuovo `commute/transit.py`, `tests/commute/`,
`frontend/src/components/Jobs/CommuteLine.tsx`.

- Si inviano solo i centroidi dei comuni arrotondati a 3 decimali, mai indirizzi o dati del profilo.
- Partenza fissa: primo giorno feriale successivo alle 08:00 (Europe/Rome); si prende l'itinerario più breve.
- Chiamata solo quando serve il tragitto di un annuncio; mai in blocco (`table()` resta solo OSRM). Tetto di 1
  richiesta al secondo e di 500 al giorno, poi stima.
- Cache nella tabella `RouteCache` con modo `mezzi` (nessuna migrazione prevista); `cached_minutes` la usa e ripiega
  sulla stima. Se la tabella ha una data, scadenza a 90 giorni (gli orari cambiano); altrimenti resta permanente.
- Errore, nessun collegamento, stesso comune o `ROUTING_ENABLED=false`: stima di oggi, non salvata; «nessun
  collegamento» si ricorda in memoria per non richiederlo a ogni apertura.
- `User-Agent`: `SearchJob/<versione> (+https://github.com/volog99/SearchJob)`, nessuna email.

Criteri: test senza rete con `httpx.MockTransport` (successo, errore, lista vuota, cache, arrotondamento,
`User-Agent`, tetto); una chiamata vera Milano→Monza con esito e regole annotati nella PR; attribuzione con link
visibile quando il tempo viene da Transitous; CI verde 8 su 8; revisione senza HIGH.

## F2 stapply
File: `scripts/stapply_aziende.py`, il suo test in `backend/tests/scripts/`, `docs/architettura.md`.

- Lanciato a mano dal capo; nessuna pianificazione né download dall'app. Solo stdlib e `httpx`.
- Legge `manifest.json`, tiene solo gli ATS che hanno già un adattatore in `jobs/sources/ats/`, scorre i CSV in
  streaming (senza salvarli), filtra `country_iso=IT`, scrive azienda, ATS, slug e numero di annunci.
- I CSV pesano GB (Workday circa 6 GB): prima mostra il totale e chiede conferma; opzione `--ats` per sceglierne uno.
- In cima al file generato: fonte, data, licenza CC0. Nel manifest la licenza non si legge: l'esecutore la verifica
  nel repo `kalil0321/ats-scrapers` e annota l'indirizzo; se non è CC0 si ferma.
- Un download fallito a metà non cancella il catalogo esistente.
- Il catalogo generato dal capo si committa, come `catalog/models.yaml` (decisione della regia, 05/12/2026): non si
  ignora.

Criteri: test con manifest e CSV finti (filtro, slug per ATS, campi enormi, errore a metà); una prova vera su un solo
ATS piccolo; CI verde; revisione senza HIGH. Il catalogo completo lo genera il capo quando vuole.

## F3 markercluster
File: `frontend/src/vendor/leaflet.markercluster/` (codice 2.0.0, CSS, `LICENSE` MIT, `SOURCE.md`),
`frontend/src/components/Jobs/JobsMap.tsx`, `frontend/tests/mappa.spec.ts`, `docs/architettura.md`.

- Copia della versione rilasciata, come per Leaflet; nessuna dipendenza nel `package.json`.
- Caricato solo con la mappa (`React.lazy`); gruppi nei colori della guida di stile; clic sul punto come oggi.
- `scripts/misure.sh` prima e dopo: JS iniziale invariato, numeri nella PR.

Criteri: E2E della mappa aggiornato (gruppo visibile, si apre, il punto porta alla scheda); CI verde; revisione senza
HIGH.

## Chiusura
`py -3 -I scripts/riunisci_errori.py` (voci in `errori-fonti-mappa.md`), roadmap, architettura, quaderno, registro
qui sotto, pulizia di branch e worktree.

## Registro
| Tappa | PR | Stato |
|---|---|---|
| F1 | — | da fare |
| F2 | — | da fare |
| F3 | — | da fare |
