# Pulizia: misure «prima» (tappa 0, 06/12/2026)

Numeri di partenza per giudicare le tappe 3-8 del piano `docs/superpowers/plans/2026-12-06-pulizia.md`. Si rifanno
con gli stessi comandi a fine pulizia e si confrontano. Solo dati finti, nessuna rete, nessun token.

## Backend (`scripts/misure_api.py`)
Comando: `cd backend && uv run python ../scripts/misure_api.py` (50 chiamate per endpoint, 40 annunci finti).
Database in una cartella temporanea, mai `data/`. Macchina: PC di sviluppo Windows 11, un solo giro (il rumore tra
due giri è di qualche ms: guardare l'ordine di grandezza, non il decimo).

- Ricerca completa (una fonte finta con 40 annunci, provider finto, valutazione compresa): **0,61 s**
- Valutazione di un lotto di 40 annunci (provider finto): **0,23 s**

| Endpoint | Chiamate | Mediana ms | p95 ms | Errori |
|---|---|---|---|---|
| /profiles/ | 50 | 6.7 | 10.8 | 0 |
| /profiles/{id}/jobs | 50 | 50.8 | 63.1 | 0 |
| /profiles/{id}/applications | 50 | 8.0 | 12.1 | 0 |
| /profiles/{id}/sources | 50 | 9.9 | 13.4 | 0 |
| /profiles/{id}/notifications | 50 | 8.6 | 11.5 | 0 |
| /profiles/{id}/insights | 50 | 12.1 | 17.0 | 0 |
| /settings/app | 50 | 6.9 | 12.1 | 0 |
| /utils/health-check/ | 50 | 3.1 | 8.0 | 0 |

Lettura per la tappa 5a: l'unico endpoint lontano dagli altri è l'elenco annunci (`/profiles/{id}/jobs`, circa 6
volte la mediana degli altri con 80 annunci); gli altri stanno sotto i 20 ms di p95. È il primo candidato se serve
un guadagno backend.

### Tappa 5a: contatti della ricerca con un SAVEPOINT per annuncio (07/12/2026)
Comando: `cd backend && uv run python ../scripts/misure_api.py --calls 1 --giri 6` (6 ricerche nello stesso
processo, 40 annunci nuovi a ogni giro; «a caldo» = mediana dei 5 giri dopo il primo). Cinque processi per lato,
alternati prima/dopo sullo stesso PC (prima = file di `origin/main`, dopo = branch), mediana dei cinque:

| Misura | Prima | Dopo |
|---|---|---|
| Ricerca a caldo, primo giro di misure (mediana di 5 processi) | 0,477 s | 0,404 s (-15%) |
| Salvataggio contatti, primo giro, 6 giri da 40 annunci | 0,528 s | 0,118-0,162 s |
| Query nel salvataggio contatti, primo giro, 6 giri | 714 | 720 |
| Ricerca a caldo dopo la revisione (una transazione SQLite vera) | 0,397 s | 0,327 s (-18%) |

Primo giro: lato ORM un solo commit, ma con pysqlite (modalità legacy, `core/db.py` non cambia) il SAVEPOINT aperto
fuori da una transazione la apriva lui e il suo RELEASE valeva COMMIT di SQLite: in pratica un commit SQLite per
annuncio. Il guadagno veniva solo dalle ricariche dei campi scaduti tolte. Dopo la revisione il lotto apre prima la
transazione (`BEGIN IMMEDIATE`, solo su SQLite e solo se non è già aperta): un solo COMMIT di SQLite, verificato dal driver
(`test_batch_is_one_sqlite_transaction`, traccia delle istruzioni di sqlite3). Le query restano circa 3 per annuncio
(DELETE dei vecchi contatti, SAVEPOINT, RELEASE): non è un N+1 da raggruppare, perché la DELETE resta dentro il
SAVEPOINT per isolare ogni annuncio. PC con poca memoria libera: i valori assoluti cambiano da un giro all'altro (il
«prima» va da 0,36 a 0,48 s); conta il confronto alternato.

## Righe per cartella (`scripts/misure_api.py --righe`, file tracciati da `git ls-files`)
Include `third_party/` (codice altrui, non si tocca) e i dati di `catalog/`.

| Cartella | Righe |
|---|---|
| third_party | 125702 |
| frontend | 119991 |
| backend | 118054 |
| docs | 107862 |
| catalog | 8112 |
| scripts | 4663 |
| roles | 1218 |
| . (radice) | 1048 |
| .claude | 789 |
| .github | 159 |
| data-static | 79 |

Misurato su `main` al commit di partenza della tappa; la riga di `scripts` esclude il file nuovo di questa tappa
solo se si rifà prima del suo merge.

## Avvio di Windows (`avvia.ps1 -Misura`)
**Non eseguito in locale**: lo script installa strumenti, fa il backup e migra il database in `data/`, che la
regola della tappa vieta di toccare. La CI lo esegue già tre volte per ogni PR su Windows (passo «Misura
dell'avvio», `check.yml`) e stampa i tempi di ogni passo. Valori dell'ultimo giro verde su `main` (un solo giro per
tipo, non la mediana di 5, su macchina di CI):

| Avvio | Pronto dopo |
|---|---|
| primo (installa l'interfaccia, migra) | 28,3 s (interfaccia 17,5 s, database 4,8 s, server 4,1 s) |
| completo (tutti i passi senza salti) | 9,6 s |
| rapido (senza modifiche) | 5,2 s |

Per la mediana di 5 serve un giro in CI con `foreach` a 5 invece di 3, oppure un PC di prova senza `data/`:
si decide quando la tappa 4 avrà qualcosa da confrontare.

## Tempo di caricamento per pagina (`scripts/design/misure.mjs`)
Il ritocco è fatto: la riga JSON ha ora `pageLoadMs`, con la mediana di `PAGE_RUNS` caricamenti (5 di serie, da
`goto` a rete ferma) per Pannello `/`, Annunci, Profilo, Candidature e Impostazioni (`/settings`).
**Numeri non ancora presi**: lo script avvia Chromium e su questo PC Ollama era acceso (errore J2-9: mai browser e
Ollama insieme, e lo spegnimento non spetta a questa tappa). Come prenderli: spegnere Ollama, poi
`scripts/misure.sh` (build di produzione, preview e backend con dati vuoti) e incollare `pageLoadMs` qui.

| Pagina | Mediana ms |
|---|---|
| Pannello | da misurare |
| Annunci | da misurare |
| Profilo | da misurare |
| Candidature | da misurare |
| Impostazioni | da misurare |
