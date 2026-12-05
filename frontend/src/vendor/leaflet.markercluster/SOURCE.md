# Leaflet.markercluster 2.0.0 (copiato, non installato)

- **Origine:** pacchetto npm `leaflet.markercluster@2.0.0`, tarball
  `https://registry.npmjs.org/leaflet.markercluster/-/leaflet.markercluster-2.0.0.tgz`, integrità verificata
  `sha512-wHc5qUVEkJI0LcR8PnVBYJDkgu2LZgV/+7eaNgU4KNvfXastsVQigz2eSAfoLJAQ6fJt3rrMb5nwQfimHfJ/zg==`.
- **Licenza:** MIT, testo in `LICENSE`: il pacchetto non lo contiene, viene da `MIT-LICENCE.txt` del tag `v2.0.0`
  del repository `Leaflet/Leaflet.markercluster`. Eccezione approvata il 05/12/2026 (`AGENTS.md`, flusso fase 2).
- **File copiati:** `dist/leaflet.markercluster.js`, `dist/MarkerCluster.Default.css` (non importato: i gruppi hanno
  l'icona nei colori della guida di stile).
- **Modifiche:** intestazione «Adattato da»; l'import `"leaflet"` punta a `../leaflet/leaflet-src.esm.js`; tolto il
  rimando `//# sourceMappingURL`. `leaflet.markercluster.d.ts` è scritto a mano: solo ciò che il progetto usa.
- **Uso:** `frontend/src/components/Jobs/JobsMap.tsx`, caricato a richiesta con la mappa.
- **Aggiornare:** scaricare dal registro, verificare l'integrità pubblicata, ripetere le modifiche sopra.
