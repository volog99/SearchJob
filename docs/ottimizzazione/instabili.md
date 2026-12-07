# Test instabili

Annotati da `scripts/unisci-tappa.sh` quando un solo controllo è rosso e il suo rilancio (uno solo) è verde.
Un test che compare la seconda volta va nel piano di stabilità. La causa si scrive a mano quando è nota.

| Test | Date | Controlli | Causa |
|---|---|---|---|
| tests/catalog/test_user_sites.py::test_page_and_reason_are_optional_and_saved_only_when_present | 05/12/2026 | Backend, tipi, lint e build (windows-latest) | non nota (PR #78, run 47502174105 tentativo 1) |
| tests/manutenzione.spec.ts › la pulizia mostra cosa cancella e senza conferma non cancella nulla | 04/12/2026 | E2E windows-latest (giro 1) | `net::ERR_NO_BUFFER_SPACE` di Chromium su Windows (run 47403145097) |
| tests/annunci-scartati.spec.ts › «Scartati (N)» mostra motivo, data e «Ripristina» | 05/12/2026 | E2E windows-latest (giro 3) | `net::ERR_NO_BUFFER_SPACE` su Windows, come la riga sopra: stessa causa, da mettere nella stabilità (PR #85, run 47512592569) |
| tests/documents/test_ingest.py::test_image_without_tesseract_marks_da_verificare | 05/12/2026 | Backend, tipi, lint e build (windows-latest) | database dei test condiviso tra file; corretta in P4-bis (`errori-P4bis.md`, voce 4) |
| tests/sources-find.spec.ts › scheda Fonti: cerca, impara con conferma del costo e aggiungi a mano | 05/12/2026 | E2E windows-latest (giro 3) | body inviato con `roles: []` e `zone: null` (riga 110); causa trovata il 06/12/2026: le Preferenze arrivate dopo la digitazione riempivano di nuovo i campi di `FindSources.tsx`; ricomparso in 47591379237 (giro 3) e 47606131292 (giro 2); corretta con `errori-fonti-prefs.md` voce 779 (PR #85, run 47515112483 tentativo 1) |
| tests/mappa.spec.ts › mappa: punti colorati per tragitto, clic → scheda, tessere senza dati del profilo | 05/12/2026 | E2E windows-latest (giro 2) | «Apri Aziende» non trovato (riga 110), verde al rilancio (PR #124, run 47557046140 tentativo 1): il cambio dell'URL alla scelta dell'annuncio avviava una View Transition che si mangiava il clic dopo; corretta nelle rifiniture fonti-mappa (voce 734, non riprodotta: dedotta da log, schermata e codice). #104 corretto in F3, voce 730 |
| tests/assistant.spec.ts › simulazione colloquio | 06/12/2026 | E2E ubuntu-latest (giro 1) |  |
| tests/monitor.spec.ts › un lavoro vero senza AI: lettura di un documento col tipo, senza nome del file | 06/12/2026 | E2E windows-latest (giro 1) |  |
| tests/jobs/test_search.py::test_pipeline_counts_and_threshold | 06/12/2026 | Backend (ubuntu e windows) | soglia di voto 10 lasciata da altri test nello stesso processo; corretta in `errori-stabilita-windows-2.md` voce 790 (PR #159, #160, #161) |
| tests/notes.spec.ts › beforeEach | 06/12/2026 | E2E windows-latest | osservato dalla regia, non riprodotto: nessun rosso conservato nei log (voce 791) |

Traccia di un rosso: `gh run download <id> -n e2e-<os>-giro-<n>`; in `test-results/` ci sono le schermate e, su Linux, `trace.zip` (`bunx playwright show-trace <file>`). Su Windows la traccia resta spenta (errore 424).
| tests/cv-ridisegno.spec.ts › CV: genera, duplica ed elimina una versione; leggibilità ATS con un clic | 06/12/2026 | E2E windows-latest (giro 1, parte 1/3), E2E windows-latest (giro 1, parte 2/3), E2E ubuntu-latest (giro 3, parte 3/3), E2E windows-latest (giro 3, parte 3/3) |  |
| tests/guscio.spec.ts › «Le mie azioni» dalla barra di stato: Annulla riuscito e Annulla che non si può fare | 06/12/2026, 07/12/2026 | E2E windows-latest (giro 1, parte 2/3), E2E ubuntu-latest (giro 3, parte 3/3), E2E windows-latest (giro 3, parte 3/3), E2E windows-latest (parte 1/3, 3 giri), E2E windows-latest (parte 2/3, 3 giri) |  |
| tests/robustness.spec.ts › un 401 (sessione non valida) riporta al login | 06/12/2026, 07/12/2026 | E2E windows-latest (giro 1, parte 2/3), E2E ubuntu-latest (giro 3, parte 3/3), E2E windows-latest (giro 3, parte 3/3), E2E ubuntu-latest (giro 3, parte 3/3), E2E windows-latest (parte 2/3, 3 giri), E2E ubuntu-latest (parte 1/3, 3 giri), E2E windows-latest (parte 3/3, 3 giri), E2E ubuntu-latest (parte 1/3, 3 giri) |  |
| tests/grafica-rimandate.spec.ts › Profilo con API lente: niente falso stato vuoto nei contatti (G6) | 06/12/2026 | E2E windows-latest (giro 3, parte 3/3) |  |
| tests/annunci-r5.spec.ts › con la ricerca in corso l'elenco parte in alto e i dettagli sono a richiesta | 07/12/2026 | E2E windows-latest (parte 2/3, 3 giri), E2E ubuntu-latest (parte 1/3, 3 giri), E2E windows-latest (parte 3/3, 3 giri) |  |
| tests/candidature-r8b.spec.ts › colloquio: il tipo e l'esito si salvano nella candidatura | 07/12/2026 | E2E windows-latest (parte 2/3, 3 giri), E2E ubuntu-latest (parte 1/3, 3 giri), E2E windows-latest (parte 3/3, 3 giri) |  |
| tests/cv-studio.spec.ts › studio CV: anteprima, sezioni, salvataggio e punteggio ATS | 07/12/2026 | E2E windows-latest (parte 2/3, 3 giri), E2E ubuntu-latest (parte 1/3, 3 giri), E2E windows-latest (parte 3/3, 3 giri) |  |
| tests/cv-ridisegno.spec.ts › CV: sezione nuova, lingua con livello, modello per stampare, TXT e pagine | 07/12/2026 | E2E ubuntu-latest (parte 1/3, 3 giri), E2E windows-latest (parte 1/3, 3 giri), E2E windows-latest (parte 2/3, 3 giri) |  |
| tests/sources-find.spec.ts › interruttore delicato chiede conferma | 07/12/2026 | E2E ubuntu-latest (parte 1/3, 3 giri), E2E windows-latest (parte 1/3, 3 giri) |  |
| tests/onboarding.spec.ts › cassaforte chiusa: schermo di blocco e «Apri» | 07/12/2026 | E2E ubuntu-latest (parte 1/3, 3 giri), E2E windows-latest (parte 1/3, 3 giri) |  |
| tests/offers.spec.ts › due offerte: confronto, migliore evidenziato, bozza e copia | 07/12/2026 | E2E windows-latest (parte 1/3, 3 giri), E2E windows-latest (parte 2/3, 3 giri), E2E ubuntu-latest (parte 2/3, 3 giri), E2E ubuntu-latest (parte 3/3, 3 giri), E2E windows-latest (parte 3/3, 3 giri), E2E windows-latest (parte 1/3, 3 giri), E2E windows-latest (parte 1/3, 3 giri) |  |
| tests/login.spec.ts › Redirects to /login when token is wrong | 07/12/2026 | E2E ubuntu-latest (parte 2/3, 3 giri) |  |
| tests/monitor.spec.ts › ripresa dopo la chiusura del flusso senza doppioni, poi azzera | 07/12/2026 | E2E ubuntu-latest (parte 2/3, 3 giri), E2E ubuntu-latest (parte 3/3, 3 giri) |  |
| tests/candidature-r8.spec.ts › Elimina bozza chiede conferma e cancella solo la bozza | 07/12/2026 | E2E windows-latest (parte 3/3, 3 giri), E2E windows-latest (parte 1/3, 3 giri) |  |
| tests/companies.spec.ts › aziende: trova, prepara, invia, contatto a mano e spontanea | 07/12/2026 | E2E windows-latest (parte 1/3, 3 giri) |  |
