# Leaflet 1.9.4 (copiato, non installato)

- **Origine:** pacchetto npm `leaflet@1.9.4`, tarball `https://registry.npmjs.org/leaflet/-/leaflet-1.9.4.tgz`,
  integrità verificata `sha512-nxS1ynzJOmOlHp+iL3FyWqK89GtNL8U8rvlMOsQdTTssxZwCXh8N2NB3GDQOL+YR3XnWyZAxwQixURb+FA74PA==`.
- **Licenza:** BSD-2-Clause, testo in `LICENSE` (dal pacchetto). Eccezione approvata dall'utente il 12/11/2026
  (`AGENTS.md`, flusso fase 2).
- **File copiati:** `dist/leaflet-src.esm.js`, `dist/leaflet.css`, `dist/images/{layers,layers-2x,marker-icon}.png`.
- **Modifiche:** intestazione «Adattato da» in cima ai due file; tolto da `leaflet-src.esm.js` solo il rimando
  `//# sourceMappingURL`. `leaflet-src.esm.d.ts` è scritto a mano: solo le funzioni usate dal progetto.
- **Uso:** `frontend/src/components/Jobs/JobsMap.tsx`, caricato a richiesta (`React.lazy`) dalla vista «Mappa»
  degli Annunci: non entra nel JavaScript iniziale. Biome non controlla questa cartella.
- **Aggiornare:** scaricare la nuova versione dal registro, verificare l'integrità con quella pubblicata,
  sostituire i file, ripetere le modifiche sopra e aggiornare questa nota.
