# Siti JavaScript, formati e download dei dati (J0–J7) — prova di accettazione e retrospettiva

Piano `docs/superpowers/plans/2026-12-04-js-formati.md`, spec `docs/superpowers/specs/2026-12-04-js-formati-design.md`
§9. Prova del 05/12/2026 sul PC dell'utente, Ollama spento per tutta la prova, nessuna AI (né locale né cloud),
nessun dato personale. Solo pagine pubbliche, robots.txt rispettato, ritmo del progetto (2 s per dominio).

## 1. Prova di accettazione

### Come
`render.render_page` chiamato da uno script (fuori dal repo, in `data/` del worktree) invece che dal server: stessa
funzione dei lettori, senza database né giri pianificati, quindi più leggero di un server con
`SCHEDULE_SEARCH=false`. Per ogni sito una lettura statica (`manual.fetch_response`) e 3 letture col browser; per ogni
lettura i secondi (avvio e chiusura di Chromium compresi, come in un giro), la RAM massima dei processi Chromium figli
(campionata ogni 0,25 s: somma del working set e della memoria privata), gli annunci dai dati della pagina
(`render.jobs`: stato JavaScript, JSON incorporato, risposte intercettate) e dal JSON-LD dell'HTML reso.

### Siti
Lo spec chiedeva almeno 10 siti `serve_js`, ma la classificazione J1 ne ha trovato **uno solo** (Etjca) e robots.txt
ne vieta la pagina delle offerte (`render_page` si ferma prima di leggerla: corretto). Si sono usati quindi 12 siti
`layout` dell'elenco dell'utente, sulle loro pagine delle offerte (errore 637).

| Sito | Testo visibile statico → reso (migliaia di caratteri) | Secondi (3 giri) | RAM max MB (working set / privata) | Risposte JSON | Annunci dai dati | JSON-LD |
|---|---|---|---|---|---|---|
| michaelpage.it | 6,7 → 7,4 | 5,7 / 4,0 / 4,3 | 341 / 186 | 2 | 0 | 0 |
| maw.it | 259,0 → 190,7 | 7,7 / **16,9** / 5,8 | **798 / 612** | 2 | 0 | 0 |
| orienta.net | 9,2 → 10,0 | 4,3 / 4,2 / 4,2 | 310 / 145 | 2 | 0 | 0 |
| offerte.trovolavoro.com | 54,1 → 54,8 | 5,5 / 4,5 / 4,3 | 358 / 189 | 3 | 0 | 0 |
| cercolavoro.com | 43,0 → 43,3 | 4,7 / 1,6 / 2,6 | 321 / 161 | 0 | 0 | 0 |
| jobintourism.it | 16,4 → 23,8 | 6,2 / 5,4 / 5,0 | 405 / 222 | 1 | 0 | 0 |
| expat.com | 8,7 → 9,9 | 5,3 / 4,0 / 4,0 | 297 / 135 | 0 | 0 | 0 |
| addlance.com | 9,2 → 9,7 | 5,1 / 5,6 / 5,2 | 286 / 130 | 0 | 0 | 0 |
| cronoshare.it | 10,4 → 10,4 | 5,0 / 4,0 / 4,0 | 279 / 107 | 0 | 0 | 0 |
| talentgarden.com | 2,2 → 2,9 | 4,8 / 4,3 / 4,8 | 371 / 276 | 6 | 0 | 0 |
| happyangel.it | 10,3 → 11,1 | 4,8 / 6,6 / 5,5 | 315 / 158 | 0 | 0 | 0 |
| artribune.com | 9,1 → 22,4 | 7,8 / 4,3 / 4,1 | 335 / 168 | 2 | **717 falsi** | 0 |

- **36 letture, 0 fallite.** Secondi per pagina: mediana 4,8, media 5,2, minimo 1,6, massimo 16,9. RAM di
  Chromium: mediana 324 MB di working set (163 MB di memoria privata), massimo 798 MB (612 MB privata). 4-5 processi.
  La stima dello spec (200-400 MB, 2-5 s) regge per 11 siti su 12.
- **Soglia dello spec (15 s o 600 MB per pagina): superata da maw.it** (pagina da ~900 KB con 190 mila caratteri di
  testo): 16,9 s in un giro su 3, oltre 600 MB di working set in tutti e 3, 612 MB di memoria privata in uno. Da dire
  all'utente prima di accendere il browser per tutti i siti `serve_js` (oggi ce n'è uno solo, quindi nessuna
  impostazione è cambiata).
- **Nessuno dei 12 siti ha bisogno del browser:** il testo statico c'è già (Artribune e Job in Tourism ne aggiungono
  col browser, ma non annunci nei dati). La regola di J1 per `serve_js` resta prudente come detto in J1.
- **Annunci da JSON contro DOM:** 0 annunci veri dai dati della pagina e 0 dal JSON-LD su tutti i siti. Gli annunci
  del DOM si leggono con l'Estrattore (AI), non provato: Ollama doveva restare spento e niente cloud. Quanti annunci
  per pagina dà il DOM resta la misura di E4 (`docs/prove/2026-12-04-estrazione-locale.md`).
- **Difetto Grave trovato (errore 635):** su artribune.com `render.jobs` ha restituito **717 «annunci» falsi**, uguali nei 3
  giri: è la lista dei fornitori pubblicitari del banner dei cookie (JSON di un dominio di terzi), presa perché ogni
  oggetto ha `name`. Nessun link, quindi un giro vero li salverebbe come annunci senza indirizzo. Da correggere prima
  di usare il browser nei giri veri (proposta in roadmap).
- **Difetto Medio (errore 636):** `import searchjob.jobs.render` da solo fallisce per un import circolare
  (`endpoint_probe` ↔ `sources.public_endpoint`); l'app non lo vede perché carica prima il registro delle fonti.

### Documenti (bandi in PDF)
`manual.read_document` su PDF trovati nelle pagine dei bandi di 6 siti pubblici (un livello di link):

| Esito | Quanti | Dettaglio |
|---|---|---|
| Letto, «Letto con: documento» | 3 | 2 avvisi pubblici (12,3 e 12,6 mila caratteri, 1,5-3,6 s) e una guida (48,8 mila caratteri, 4,5 s) |
| Rifiutato: più di 30 pagine | 2 | il tetto dei PDF scaricati funziona prima della lettura |
| Rifiutato: risposta troppo grande | 1 | tetto di byte di `webpolicy` |
| Fermato da robots.txt | 2 | allegati di un albo che vieta la lettura automatica |

**Scansioni e locandine non provate:** Tesseract su questo PC è installato ma non è nel `PATH` e non ha la lingua
italiana (SearchJob chiede `ita+eng`), e la rilettura con la visione richiede Ollama. I passi per l'utente sono in
`docs/prove/2026-12-05-j7-scansioni-locandine.md` (2 bandi scansionati, 2 locandine, un allegato salvato).

## 2. Consumo per tappa
Token dei subagent: colonna «regia» = conteggio dato dalla regia (correzioni comprese); colonna «stima» =
`py -3 -I scripts/token_audit.py` sul file della sessione (3,5 caratteri = 1 token, senza la cache). J0–J3 e J2-bis
sono in sessioni precedenti della regia, non misurate qui.

| Tappa | PR | Regia | Stima | Chiamate | Lettura del codice | Test e lint | Errori nel registro |
|---|---|---|---|---|---|---|---|
| J4 widget, feed, sitemap, «carica altri» | #68 | ~293k | 242k | 373 | 57k (59 letture, ~970 l'una) | 6k (47) | 7 (4 Medi) |
| J5 allegati | #67 | ~262k | 213k | 349 | 65k (74 letture, ~870 l'una) | 2k (25) | 4 (1 Medio) |
| J6 dati grezzi ed esportazione | #72 | ~276k | 224k | 455 | 70k (76 letture, ~920 l'una) | 4k (36) | 6 (2 Medi) |
| Revisioni indipendenti | — | ~45-75k l'una | 20-53k | 11-41 | — | — | J4: 2, J2-bis: 4 |

Registro degli errori del piano (J1–J6, prima di J7): 40 voci, 2 Gravi (J2 redirect, J2-bis), 18 Medi, 20 Banali.

## 3. Sprechi
1. **Lettura del codice ~27-31% di ogni tappa** (57-70k), con letture medie di 870-970 token, contro ~590 della regia
   nella stessa sessione (`token_audit.py`). La maggior parte sono rami di `third_party/` e file vicini riletti.
2. **Prova reale solo alla fine:** il difetto 635 (717 annunci falsi) è passato da J2, J4 e J6 con test verdi e
   revisioni, perché nessuna tappa ha letto una pagina vera con banner dei cookie. Una pagina vera costa ~5 s.
3. **Criterio di accettazione irraggiungibile (errore 637):** 10 siti `serve_js` chiesti dallo spec, 1 trovato in J1; il
   piano non è stato corretto e J7 ha dovuto ripiegare su siti `layout`.
4. **Isolamento del worktree** (errori 614, 615, 638): heredoc e comandi verso il checkout principale rifiutati, giri persi
   in ogni tappa.
5. **`commit.sh` senza trailer nei worktree** (errore 619): commit rifatti a mano.
6. **Worktree non rimovibile mentre l'agente aspetta la CI:** `unisci-tappa.sh` non toglie il worktree finché la shell
   dell'esecutore (con `gh pr checks --watch`) lo tiene aperto; la regia ha dovuto aspettare o ripulire dopo.

## 4. Cosa ha funzionato
- Revisione indipendente in parallelo alla CI: difetti veri in J2-bis (4) e J4 (2), corretti prima di unire.
- Mutazioni (`scripts/mutate.sh`) su ogni guardia di J5 e J6 (proprietario, pulizia dei contatti, cartella per UUID).
- J4 e J5 in parallelo su file disgiunti, nessun conflitto; J6 dopo J5 come da piano.
- La prova di J7 senza server né AI: 36 letture col browser in ~4 minuti, PC libero, nessun token durante l'attesa.

## 5. Ottimizzazioni proposte (alla regia: questa tappa tocca solo `docs/`)
1. **Prova di una pagina vera nelle tappe che aggiungono annunci «senza AI»** (lettori di JSON, feed, sitemap): uno
   script di 5-10 righe in `data/` del worktree, 1-3 pagine pubbliche, risultato nella PR. Da scrivere nella skill
   `searchjob-dev` («Fine milestone») e nell'incarico dell'esecutore.
2. **Criteri di accettazione ricontrollati dopo ogni misura** (errore 637): la regia confronta il registro del piano con lo
   spec §Prove quando unisce una tappa che misura qualcosa.
3. **Incarico dell'esecutore con l'isolamento del worktree:** script e uscite in `data/` del worktree, `uv run` dal
   `backend/` del worktree, niente percorsi fuori (errore 638); `commit.sh` con il trailer anche nei worktree (errore 619).
4. **CI aspettata dalla regia, non dall'esecutore:** l'esecutore apre la PR e consegna; la regia lancia
   `gh pr checks --watch` in background e chiama l'esecutore solo per un rosso suo. Così il worktree si toglie subito.
5. **Letture del codice con le righe nell'incarico:** la regia, che ha già cercato, indica funzioni e righe da leggere.
