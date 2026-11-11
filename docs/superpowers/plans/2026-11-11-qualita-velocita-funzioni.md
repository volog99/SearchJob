# Qualità, velocità e funzioni nuove — piano

Spec: `docs/superpowers/specs/2026-11-11-qualita-velocita-funzioni-design.md`.
Voci (S, B, F, P, A, G): `docs/ottimizzazione/analisi-2026-11-11.md`.

Regole di ogni tappa: branch da `main` aggiornato; per ogni voce prima il test che fallisce, poi la correzione minima;
`scripts/quick.sh` dopo ogni gruppo di modifiche; `scripts/check.sh` una volta alla fine; revisione leggera del diff;
PR; unione a `main` con i test verdi; branch cancellato. Le voci di sicurezza hanno un test di guardia verificato con
una mutazione (`scripts/mutate.sh`).

## T1. Sicurezza e privacy (S1–S17)
1. Helper unico per l'annuncio ripulito (S2, S7, S8) e test sul payload del provider finto per lettera, CV su misura,
   sollecito, colloquio, reputazione, ricette.
2. Più tipi riconosciuti sul PC e `detect_identity` tollerante (S1), con un test «mai al cloud» per tipo.
3. `allow_signup` (migrazione, rotta, interruttore, pagina di registrazione) (S3).
4. Cassaforte: permessi e ritardo sui tentativi (S4).
5. Letture web: `link_alive` → `link_dead`, `guard_requests` comune, `is_global` (S5, S6, S15, S14).
6. Pulizia all'eliminazione dell'utente, log senza segreti, «Indaga» filtrato (S9, S10, S11).
7. Recupero password, token legato al cambio password, limite di decompressione, file temporanei (S12, S13, S16, S17).

## T2. Bug del backend (B1–B20)
1. Invii: importazione manuale, stato «invio in corso» per email, recupero degli «sending» (B1, B2, B3, B9).
2. AI: errori di parsing nel fallback, strumento «impostazioni», fedeltà del CV (B4, B5, B10).
3. Profilo: annulla sulle sole chiavi toccate, `update` sugli elenchi (B6, B7).
4. Ricerca: URL non validi, errori per pagina, sitemap inPA, chiave degli annunci estratti (B11, B12, B13, B17).
5. Email e contatti: casella giusta, scritture chiuse prima della rete, «Trova contatti» (B14, B15, B16).
6. Ripristino del backup, conferme atomiche, giorni a Roma, voci basse (B8, B18, B19, B20).

## T3. Bug del frontend e accessibilità (F1–F14, A1–A3)
1. `lib/queryKeys.ts` e `refreshProfile` (F1, F11).
2. Salvataggi che non perdono testo: CV, Preferenze, lettera, appunti (F2, F3, F13).
3. Assistente: conversazione che sopravvive alla chiusura, domanda ripristinata, area annunciata (F4, F13, A2).
4. Primo avvio che non si interrompe (F5).
5. Errori sempre visibili, `errorText`, scaricamenti con helper comune, pulsanti bloccati (F6, F7, F8, F9).
6. Date a Roma, stati vuoti veri, conferme con `useConfirm`, barra di stato (F10, F12, A1, A3, F14).
7. E2E dei flussi toccati.

## T4. Velocità (P1–P12)
1. Script di misura (`scripts/design/misure.mjs`): peso del primo caricamento, richieste a pagina ferma, richieste al
   cambio di pagina. Si registra il «prima».
2. Caricamento differito di Appunti, Assistente, grafici; zod fuori dall'ingresso; dipendenze inutili tolte (P1, P2, P12).
3. `staleTime`, precaricamento, riletture solo durante le attività, barra in alto, ricerca con attesa (P3, P4, P5).
4. Elenco annunci memoizzato e virtualizzato (P6).
5. Backend: pragma, client HTTP condiviso, attesa unica nelle fonti, annunci caricati una volta, indici e limiti,
   riuso di PDF e browser (P7–P11), con un test che conta le query.
6. Si registra il «dopo» in `docs/ottimizzazione/` e si confronta con gli obiettivi dello spec §3.

## T5. Grafica dal vivo (G)
1. Correzione delle voci G del rapporto, dalla più grave.
2. Regole di rifinitura nella guida di stile: scheletri, `tabular-nums`, passaggi di pagina.
3. Nuova verifica con `scripts/design/screenshot.mjs` a 390, 768, 1024, 1366 e 1920 px; schermate scelte in
   `docs/design/verifica/`.

## T6. Ricerca veloce e comandi
1. Tavola della palette nel mockup.
2. Migrazione FTS5 con trigger e ricostruzione; ripiego su `LIKE`.
3. `GET /profiles/{id}/search`, con il test di separazione tra profili e il test che conta le query.
4. Palette Ctrl+K, pulsante «Cerca», azioni.
5. Scorciatoie, elenco con `?`, interruttore nelle Impostazioni.
6. E2E: apri, cerca, vai al risultato solo con la tastiera.

## T7. Affinità in locale
1. Prova veloce di `model2vec` e `sqlite-vec` su annunci finti: tempo per annuncio, memoria, qualità in italiano.
   Se la prova non regge, ci si ferma e si riporta all'utente.
2. Scaricamento del modello su richiesta, stato nelle Impostazioni, tutto spento senza modello.
3. Vettori di annunci e profilo, tabella `vec0`, aggiornamento quando cambiano.
4. «Annunci simili» e proposta di doppione.
5. Prefiltro prima del Valutatore, spento di default, con la soglia nelle Impostazioni.
6. Test: provider finto, nessun testo in uscita, profilo vuoto.

## T8. Annuncio fantasma e nuove fonti
1. Segnali nuovi in `jobs/staleness.py` con pesi nelle Impostazioni e spiegazione nel dettaglio.
2. Adattatori `arbeitnow`, `remotive`, `remoteok` secondo la checklist della skill (fixture da risposte vere).
3. E2E della pagina Fonti con le fonti nuove spente di default.

## Fine
- `scripts/check.sh` completo, `docs/ottimizzazione/qualita-velocita-funzioni.md` con consumi e sprechi per tappa.
- Skill `searchjob-dev`: checklist «prima di una funzione che parla con l'AI» (helper unico dell'annuncio ripulito),
  chiavi di cache solo da `queryKeys`, script di misura.
- Regole nuove in `errori.md` per ogni errore commesso.
