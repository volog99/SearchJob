# Estrazione locale con NuExtract ed elenco fonti — piano

Spec: [`../specs/2026-12-03-estrazione-locale-design.md`](../specs/2026-12-03-estrazione-locale-design.md) (approvato il
03/12/2026). Elenco: [`../specs/2026-12-03-estrazione-locale-elenco.md`](../specs/2026-12-03-estrazione-locale-elenco.md).
Ricerca: [`../../riuso/2026-12-03-ricerca-estrazione-locale.md`](../../riuso/2026-12-03-ricerca-estrazione-locale.md).

**Stato:** eseguito (04/12/2026). Approvato dall'utente il 03/12/2026; esito delle tappe nel registro in fondo.

## Regole del piano
- Ogni tappa: subagent nuovo in un worktree da `main`, TDD, una PR, 8 controlli verdi in CI, revisione indipendente
  del diff se tocca il codice dell'app, poi unione e branch cancellato (AGENTS.md, flusso fase 5).
- Errori nuovi in `docs/ottimizzazione/errori-<tappa>.md` (es. `errori-E1.md`), riuniti in E4.
- Nessuna dipendenza nuova: NuExtract è un modello di Ollama, non un pacchetto; la spezzatura si riscrive.
- In locale solo il file di test della tappa e il lint dei file toccati; la suite la fa la CI.

## Tappe (una PR ciascuna)
| Tappa | Contenuto | File principali | Dipende da |
|---|---|---|---|
| E0 | Spec, elenco, ricerca e questo piano su `main` | `docs/` | — |
| E1 | Elenco in `catalog/user_sites.yaml` + `scripts/classifica_fonti.py` (`fetch_page` + `classify.classify_site`, `discovery`, `limiter`, robots; esiti di `classify.Kind`) + test con fixture e `respx`; giro vero, esito salvato in `user_sites.yaml` e rapporto `docs/fonti/2026-12-03-classificazione.md` | `catalog/`, `scripts/`, `backend/tests/catalog/` | E0 |
| E2 | Prova rapida su 3 pagine vere (spec §5, dopo l'ok al download; se va male stop e domanda all'utente); `ai/providers/nuextract.py` (schema → template, ruoli `template`/`instructions`/`user`, `reasoning_effort: none`, senza `response_format`), `roles/estrattore/nuextract.Modelfile` (`num_ctx` 16384, temp 0.2), `skills/nuextract.md`, voce Ollama in `catalog/models.yaml`, test di contratto, provider finto, caso «Ollama spento» sulla catena di riserva esistente | `ai/providers/`, `roles/estrattore/`, `catalog/models.yaml`, `backend/tests/ai/` | E0 |
| E3a | Backend: spezzatura oltre ~8.000 token con `previous_output` e unione con `jobs.dedup` (adattata da Crawl4AI, Apache-2.0); limite di 20 annunci e tetto di lunghezza della descrizione nel codice; `MAX_TEXT` per il solo modello locale; tetto di pagine per giro in `jobs.limits`; scelta per sito «Leggi con il modello locale» sui siti `layout` (di serie la ricetta) | `jobs/sources/`, `jobs/limits.py`, `api/routes/` | E1, E2 |
| E3b | Interfaccia: filtro «Dal tuo elenco» nella pagina Fonti, interruttore per sito, tetto nei Limiti, guida all'installazione con i comandi `ollama` nelle impostazioni AI; client rigenerato con `scripts/client.sh` | `frontend/src/…` | E3a |
| E4 | Prova di accettazione su 20 pagine `layout`/`non_strutturata` (spec §5: annunci trovati, scartati dalla fedeltà, secondi per pagina, confronto con l'estrattore attuale); roadmap, architettura, `errori.md` riunito, retrospettiva in `docs/ottimizzazione/estrazione-locale.md` | `docs/` | E3b |

E1 ed E2 toccano file disgiunti: due subagent in parallelo. E3a, E3b ed E4 in sequenza.

## Note per chi esegue
- E1: il giro vero della classificazione dura circa 150 siti × qualche richiesta × 2 s; in background con `timeout`.
  Siti senza indirizzo: nessuna lettura, nel rapporto il motivo «indirizzo mancante» (nessun esito nuovo nel codice).
- E2: il download del modello (3,4 GB) solo con l'ok dell'utente; verificare con `ollama show numind/nuextract3` il
  template reale prima di scrivere il convertitore. La prova rapida viene prima del codice.
- E4: se NuExtract trova meno della metà degli annunci dell'estrattore attuale, si chiede all'utente prima di
  renderlo predefinito.

## Registro
| Tappa | PR | Esito |
|---|---|---|
| E0 | #40 | spec, elenco, ricerca di riuso e piano (03/12/2026) |
| E1 | #42 | elenco (114 siti) e classificazione senza AI; giro vero nel rapporto `docs/fonti/` (03/12/2026) |
| E2 | #41 | provider NuExtract, Modelfile, voce di catalogo, test con provider finto; prova rapida 57/70 corretti, 17–33 s a pagina, 5,2 GB di VRAM (03/12/2026) |
| E3a | #43 | pagine lunghe a finestre con `previous_output` solo sul PC, tetto per giro e per profilo (10), «Leggi con il modello locale» per sito (04/12/2026) |
| E3b | #44 | interfaccia: «Dal tuo elenco», lettura locale per sito, tetto, note del giro, guida NuExtract; elenco con pagina e motivo (04/12/2026) |
| E4 | #E4PR | prova di accettazione su 20 pagine (`docs/prove/2026-12-04-estrazione-locale.md`), roadmap, `errori.md` riunito, retrospettiva (04/12/2026) |
