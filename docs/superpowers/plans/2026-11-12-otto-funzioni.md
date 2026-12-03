# Otto funzioni + connettori e carriera — piano

Spec: `docs/superpowers/specs/2026-11-12-otto-funzioni-design.md` (T1–T8) e
`docs/superpowers/specs/2026-11-12-connettori-carriera-design.md` (T0, T9–T17). Una PR per tappa, unita a `main` con `quick.sh` ed E2E
verdi. T0 per prima (abbassa il costo di tutto ciò che segue), poi dalle più piccole alle più delicate.
«C §» = spec connettori e carriera; le altre righe rimandano allo spec delle otto funzioni.

| Tappa | Contenuto | Spec |
|---|---|---|
| T0 | Costi AI: cache dei prompt e costi giusti, JSON imposto (citazioni tolte, routing già presente) | C §2.1 |
| T1 | Annunci in scadenza: impostazione `deadline_days`, voce in «Da fare oggi» | §2.1 |
| T2 | Salva da qualunque sito: pagina `/importa`, bookmarklet in Impostazioni, JSON-LD → `expires_at` | §2.2 |
| T3 | Ricerche salvate: filtri nuovi nell'URL, tabella `saved_search`, linguette con i nuovi, Pannello e palette; mockup | §2.3 |
| T4 | Confronto annunci: selezione a 3, vista affiancata, «Chiedi all'AI» con costo e verifica; mockup | §2.4 |
| T5 | Registro completo: risposte, solleciti, annunci salvati (interruttore), palette e link dalle Candidature | §2.5 |
| T6 | Manutenzione: sezione in Sistema, attività mensile, controllo e compattazione, pulizia proposta con conferma | §2.6 |
| T7 | Aggiornamento con un clic: controllo dal backend, avviso, codice 4 in `avvia.ps1` con ritorno indietro | §2.7 |
| T8 | Avvio più rapido: tempi per passo in `avvio.log`, passi saltati se nulla è cambiato, misura prima/dopo | §2.8 |
| T9 | Lettore sitemap + JSON-LD (6 agenzie) e Openjobmetis | C §2.2 |
| T10 | EURES con URI ESCO | C §2.2 |
| T11 | ATS nuovi (Ashby, Recruitee, Teamtailor, Workable, Breezy, BambooHR, Pinpoint, Manatal) e remoti (Jobicy, Himalayas, WWR, HN) | C §2.2 |
| T12 | Server MCP con invio confermato | C §2.3 |
| T13 | Profilo dall'archivio LinkedIn ed Europass | C §2.4 |
| T14 | Revisione di LinkedIn e ruoli vicini (ESCO) | C §2.4–2.5 |
| T15 | Contatti come CRM e richiesta di segnalazione | C §2.6 |
| T16 | Mappa degli annunci (Leaflet, eccezione approvata) | C §2.7 |
| T17 | Servizi pubblici, avvisi normativi, raccordi CP2021/ATECO | C §2.8 |
| Fine | `check.sh`, documenti, errori nuovi, skill se nasce una procedura, retrospettiva | — |

Ogni tappa: test prima (TDD), campi vuoti provati, `prepr.sh`, PR in italiano, unione e ripartenza da `main`.

## Registro
| Tappa | PR | Esito |
|---|---|---|
| T0 | #132 | unita; quick 1909, E2E 213; citazioni tolte, routing già presente |
| T0b | — | tolta dall'utente (12/11/2026): risparmio ~0,20 €/mese con Haiku 5.5, punteggi in ritardo |
| T1 | #133 | unita; quick 1912, E2E 213 |
| T2 | #134 | unita; quick 1914, E2E 216; build rigenera le rotte (errore 285) |
| T3 | #135 | unita; quick 1931, E2E 217; errori 286-287 |
| T4 | #136 | unita; quick 1934, E2E 219; ruolo Consigliere |
| T5 | #137 | unita; numeri dei test non annotati (registro completato il 02/12/2026) |
| T7 | #27 | PR aperta; 29 test backend (controllo su repo git finti, servizio, `aggiorna.ps1` eseguito da PowerShell su un clone finto: ritorno indietro di codice e dati, build fallita, rilancio di `avvia.ps1`), 7 unitari, 2 E2E; errori 470–472 |
| T8 | #29 | in revisione; avvio su Windows in CI (avvia.ps1 -Misura): pronto in 7,7 s con tutti i passi (prima) e 4,1 s senza modifiche (dopo), primo avvio 21,9 s; database 3,0 s → 0,1 s; test 43 + 15; errori 490–491; uniti T7 (codice 4 e rilancio) e il controllo delle impronte nel suo uv sync |
| T10 | #26 (nuovo repo) | in revisione; fonte `eures` spenta di serie, 17 test nuovi + contratto; errori 460-462 |
| T14 | #32 | in revisione; ruoli vicini da ESCO in locale (relazioni mestiere-competenza, licenza 2011/833/UE con citazione), revisione LinkedIn con verifica di fedeltà: patenti, anni, attestati, numeri e mansioni dichiarate («ho lavorato come…») tolgono il testo; nomi propri fuori dal profilo (aziende, luoghi) restano ma «da verificare»; competenze per parola intera su competenze, esperienze, istruzione e attestati. Rischio accettato: i numeri valgono anche se compaiono solo in date della scheda («dal 2018» è vero). Test backend 9 + 8 + 2 rotte + 2 script, 5 unitari |
| T11 | (PR da aprire) | in revisione; 8 ATS (Ashby, Recruitee, Teamtailor, Workable, Breezy, BambooHR, Pinpoint, Manatal) e 4 fonti remote spente di serie (Jobicy, Himalayas, WWR, HN «Who is hiring?» con regole, senza AI); 18 test nuovi + 12 casi nel contratto; errori 500-501 |
| T17 | #30 | in revisione; servizi pubblici e avvisi negli Obblighi, modulo `classifications` (CP2021/ISCO, ATECO 2025, CCNL indicativo); errori 480-482 |
