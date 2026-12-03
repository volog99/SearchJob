# Estrazione locale con NuExtract ed elenco fonti — piano

Spec: [`../specs/2026-12-03-estrazione-locale-design.md`](../specs/2026-12-03-estrazione-locale-design.md) (approvato il
03/12/2026). Elenco: [`../specs/2026-12-03-estrazione-locale-elenco.md`](../specs/2026-12-03-estrazione-locale-elenco.md).
Ricerca: [`../../riuso/2026-12-03-ricerca-estrazione-locale.md`](../../riuso/2026-12-03-ricerca-estrazione-locale.md).

**Stato:** in attesa di approvazione. Chi riprende: leggi il registro in fondo, poi la prima tappa non fatta.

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
| E1 | Elenco in `catalog/user_sites.yaml` + `scripts/classifica_fonti.py` (usa `find_sources._classify`, `discovery`, `limiter`, robots) + test con fixture e `respx`; rapporto `docs/fonti/2026-12-03-classificazione.md` dal giro vero | `catalog/`, `scripts/`, `backend/tests/catalog/` | E0 |
| E2 | `ai/providers/nuextract.py` (schema → template, ruoli `template`/`instructions`/`user`, `reasoning_effort: none`, senza `response_format`), `roles/estrattore/nuextract.Modelfile` (`num_ctx` 16384, temp 0.2), `skills/nuextract.md`, voce `nuextract3` in `catalog/models.yaml`, ritorno al provider di prima con Ollama spento, test di contratto e provider finto | `ai/providers/`, `roles/estrattore/`, `catalog/models.yaml`, `backend/tests/ai/` | E0 |
| E3 | Spezzatura delle pagine lunghe con `previous_output` e unione con `jobs.dedup` (adattata da Crawl4AI, Apache-2.0); limite di 20 annunci nel codice; `MAX_TEXT` per il solo modello locale; filtro «Dal tuo elenco» e pulsante «Scarica modello» con la dimensione nella pagina Fonti/impostazioni AI | `jobs/sources/extract_ai.py`, `frontend/src/…` | E1, E2 |
| E4 | Prova reale su 20 pagine `ricetta` (§5 dello spec: annunci trovati, scartati dalla fedeltà, secondi per pagina, confronto con l'estrattore attuale); roadmap, architettura, `errori.md` riunito, retrospettiva in `docs/ottimizzazione/estrazione-locale.md` | `docs/` | E3 |

E1 ed E2 toccano file disgiunti: due subagent in parallelo. E3 ed E4 in sequenza.

## Note per chi esegue
- E1: il giro vero della classificazione dura circa 150 siti × qualche richiesta × 2 s; in background con `timeout`.
  Siti senza indirizzo: esito `non_leggibile`, motivo «indirizzo mancante».
- E2: verificare con `ollama show numind/nuextract3` il template reale prima di scrivere il convertitore; il download
  del modello (3,4 GB) solo con l'ok dell'utente.
- E4: se NuExtract trova meno della metà degli annunci dell'estrattore attuale, si chiede all'utente prima di
  renderlo predefinito.

## Registro
| Tappa | PR | Esito |
|---|---|---|
| E0 | — | — |
| E1 | — | — |
| E2 | — | — |
| E3 | — | — |
| E4 | — | — |
