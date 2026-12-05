# Provider AI liberi — piano

Spec: [`../specs/2026-12-04-provider-ai-liberi-design.md`](../specs/2026-12-04-provider-ai-liberi-design.md)
(decisioni dell'utente del 04/12/2026). Riuso: nulla di esterno (spec §10).

**Stato:** completato (05/12/2026): P1–P5 unite; prova con Ollama e cloud all'utente
(`docs/prove/2026-12-05-provider-ai-liberi.md`), decisioni aperte in `docs/roadmap.md`. Approvato dall'utente il 05/12/2026 (anche «Invia anche l'immagine, questa volta» per l'identità). Ordine: P1 (con J4+J5 se disgiunte), P2 e P4 dopo l'unione di J5, P3 dopo J6, P5 ultima.

## Regole del piano
- Ogni tappa: subagent nuovo (`esecutore-tappa`) in un worktree da `main` aggiornato, incarico chiuso, TDD, una PR
  (AGENTS.md, fase 5). Revisione indipendente del diff (`revisore-pr`) in parallelo alla CI per P1–P4.
- Unione solo con 8 controlli verdi su 8 (`gh pr checks <n> --watch`), poi branch e worktree cancellati.
- Provider finti in `backend/tests/fakes/`; il finto che **registra** testo e immagini ricevuti nasce in P1 e lo
  usano tutte le tappe. Ogni test di comportamento ha la variante con i campi vuoti.
- In locale solo il file di test della tappa e il lint dei file toccati; suite ed E2E li fa la CI.
- Una sola migrazione (P2), mai in volo insieme a quella di J5 del piano
  [JS e formati](2026-12-04-js-formati.md) (`Document.job_id`). Numeri: ultima su `main` la `0099`; J5 ha già
  prenotato la `0100` e la tiene, **P2 usa la `0101`** e parte dopo l'unione di J5 (`down_revision` = testa del momento;
  controllare `backend/searchjob/alembic/versions` prima di scrivere).
- Client del frontend rigenerato (`scripts/client.sh`) da una tappa alla volta: P2, poi P3, poi P4.
- Errori nuovi in `docs/ottimizzazione/errori-<tappa>.md`, riuniti in P5.

## File occupati da altre tappe (verificato il 04/12/2026)
- **J2-bis (PR #60, aperta):** `jobs/render.py`, `jobs/webpolicy.py`, `applications/forms/{agent,run}.py`,
  `plugins/library.py`, `api/routes/plugins.py`, `scripts/unisci-tappa.sh`, `.claude/agents/**`. Nessuna tappa di
  questo piano tocca i file di codice; **P5 tocca `.claude/agents/{esecutore-tappa,revisore-pr}.md` e parte solo dopo
  l'unione di #60.**
- **SE-4 (rotte `async def` con DB):** già unita (#58). La rotta toccata in P4 (`reanalyze`) è `def` e resta `def`.
- **Piano JS e formati, tappe ancora da fare:** J5 tocca `documents/models.py` e aggiunge una migrazione (non in
  parallelo con P2 e P4); J6 tocca `jobs/sources/recipe_page.py` (non in parallelo con P3).

## Tappe (una PR ciascuna)
Percorsi del backend relativi a `backend/searchjob/`, verificati con grep il 04/12/2026.

| Tappa | Contenuto | File principali | Dipende da |
|---|---|---|---|
| P1 | Politica e runner (spec §4): `privacy/destination.py` (`Data`, `Verdict`, `Consent`, `Route`, `route`) con test di ogni cella; `run_role(data=, consent=, remembered_image=)` filtra la catena con `route`, `ConsentRequired`, `SEND_TEXT_ONLY` toglie le immagini, visione dal catalogo + `accepts_images`; `vision_ready(role, data)` (`documents/vision.py` importa `local_vision_ready` alle righe 35-37: in P1 resta come involucro, lo toglie P3); `images` senza `data` di tipo immagine → `ValueError`; gettone di conferma monouso in memoria (`privacy/consent_tokens.py`), mai nel `Task.payload`; `route(consents=frozenset, remembered_image=)` con il runner che filtra le conferme per `document_id`; `local_only` resta per ora come alias interno (lo toglie P3); provider: `accepts_images` in `base`, conversione `image_url` → blocco `image` in `anthropic`, `claude_cli` e `nuextract` senza immagini; provider finto che registra | `privacy/destination.py` e `privacy/consent_tokens.py` (nuovi), `ai/runner.py`, `documents/vision.py` (solo l'involucro), `ai/providers/{base,anthropic,claude_cli,nuextract,openai_compat}.py`, `backend/tests/fakes/`, `backend/tests/privacy/test_destination.py`, `backend/tests/ai/` | — |
| P2 | Scelta iniziale (spec §6) e migrazione unica: `RoleSetting.chosen_at` (nessun riempimento dei `RoleSetting` esistenti), `Document.cloud_image_ok` (`server_default` false); `ai/first_choice.py` (`FREED_ROLES`, `pending` = `chosen_at IS NULL`, `still_local`); `GET /ai/first-choice` (vuoto per chi non è superuser); `PUT /roles/{role}` scrive `chosen_at` e, con un modello locale scelto, `fallback="solo_locali"`; `configs.activate` azzera `chosen_at` dei `FREED_ROLES` se ne cambia il modello; notifica una volta sola, solo al superuser; passo nel giro iniziale e scheda in Impostazioni → AI; client rigenerato | `ai/first_choice.py` (nuovo), `ai/models.py`, `ai/configs.py`, `documents/models.py` (solo la colonna), `alembic/versions/0101_provider_liberi.py`, `api/routes/ai_settings.py`, `frontend/src/components/Onboarding/Wizard.tsx`, `frontend/src/components/Settings/FirstChoiceCard.tsx` (nuovo), `frontend/src/client/` | — (parallela a P1) |
| P3 | Annunci, siti e Lettore di foto (spec §3, righe jobs e vision): `vision.read_image(data=)` che rilancia `ConsentRequired`, `local_vision_ready` tolto, `scan_reader` con `PUBLIC_IMAGE`; **il filtro `still_local` per i `FREED_ROLES` dentro `run_role`, `first_model` e `vision_ready`** (nessun chiamante passa parametri) + test di non regressione per le fonti senza `modello_locale`; `lettore_foto` con descrizione nuova e procedura `solo_testo`; `recipe_page._with_local_model` → `_with_ai`, `find_sources:307`, `extract_ai.local_turn`/`extract_postings` con `first_choice.still_local`; `_read_local` con `local_models_only`; `local_only` tolto da `run_role` e `first_model` + test AST; `ai_reading` nella rotta delle fonti; «Leggi con l'AI invece della ricetta» con il provider accanto; client rigenerato | `documents/vision.py`, `roles/lettore_foto/{role.yaml,skills/solo_testo.md}`, `jobs/sources/recipe_page.py`, `jobs/sources/extract_ai.py`, `jobs/find_sources.py`, `jobs/manual.py` (solo se cambia la firma), `ai/runner.py`, `api/routes/sources.py`, `frontend/src/components/Sources/LocalReadingSwitch.tsx` (→ `AiReadingSwitch.tsx`), `frontend/src/components/Sources/SourcesTab.tsx`, `frontend/src/client/` | P1, P2; non insieme a J6 |
| P4 | Documenti dell'utente (spec §5): `ingest` con OCR prima, testo al cloud, «nel dubbio è identità» = stato `da_confermare` senza inoltrare `document.analyze`, `read_method` nuovi; tipi d'identità in `documents/data/tipi.yaml`; `identity.strip_mrz`; `SENSITIVE = ("identita",)`; `proposals` salta l'AI per `category == "identita"` o dubbio e analizza la Salute; Revisore solo `status == "analizzato"`, `category != "identita"` e `detect_identity(text)` falso; dopo una conferma su documento nel dubbio o d'identità sempre `_archive_identity` (categoria `identita`, testo tolto) qualunque sia la risposta dell'Analista; `POST /documents/{id}/analyze` con 409 dallo stato salvato (nessun OCR nella rotta) e conferma come gettone monouso (mai nel payload); `cloud_image_ok` per i soli documenti non d'identità; finestra di conferma e pulsante «Leggi con l'AI»; etichette «Salute» e «Letto con…»; client rigenerato; un E2E nella pagina Documenti | `documents/ingest.py`, `documents/identity.py`, `documents/data/tipi.yaml`, `documents/models.py`, `profiles/proposals.py`, `checks/rules.py`, `api/routes/documents.py`, `frontend/src/components/Profile/{documentKind.ts,UploadSummaryDialog.tsx,ConsentDialog.tsx}` + scheda del documento, `frontend/src/client/`, `frontend/tests/` | P3; non insieme a J5 |
| P5 | Regole e chiusura: `SKILL.md:52,242`, `.claude/agents/esecutore-tappa.md:33`, `.claude/agents/revisore-pr.md:13-14`, `docs/architettura.md:79,147-151`, spec principale §8.3 e riga 163; prova reale (Ollama + una chiave cloud, solo documenti finti: identità, attestato, locandina); roadmap; `errori.md` riunito (`scripts/riunisci_errori.py`); retrospettiva `docs/ottimizzazione/provider-ai-liberi.md` | `.claude/skills/searchjob-dev/SKILL.md`, `.claude/agents/`, `docs/` | P4; #60 (J2-bis) unita |

**Gruppi in parallelo (file disgiunti, verificati):**
1. **P1 e P2** insieme: P1 resta in `privacy/`, `ai/runner.py`, `ai/providers/`; P2 in `ai/models.py`,
   `ai/first_choice.py`, `ai_settings`, migrazione, frontend. Solo P2 rigenera il client.
2. **P3** da sola (runner, vision, jobs, fonti).
3. **P4** da sola (documenti, profilo, controlli).
4. **P5** dopo P4 e dopo l'unione di #60.

## Note per chi esegue
- **Formato immagine di Anthropic (P1):** rileggere la documentazione ufficiale dell'API Messages prima di scrivere
  la conversione; nessun nome di campo a memoria.
- **Mai dati veri:** nei test e nella prova reale solo documenti finti (carta d'identità di prova, attestato,
  locandina); niente immagini dell'utente al cloud.
- **P3:** dopo la tappa `grep -rn "local_only" backend/searchjob` deve restituire zero righe (resta solo
  `local_models_only` in `_read_local`).
- **P4:** la verifica «nel dubbio è identità» si prova anche con una foto finta d'identità sfocata (OCR sotto soglia):
  con un provider cloud nessuna chiamata.
- **Stima del costo (`ai/estimate.py`):** se P3 o P4 mostrano un costo «gratis, sul PC» sbagliato per il cloud,
  correggerlo nella stessa tappa e scriverlo nella PR.

## Registro
| Tappa | PR | Esito |
|---|---|---|
| P1 | #65 | Unita: politica privacy/destination.py, gettoni monouso, run_role(data=, consents=), ConsentRequired, vision_ready, accepts_images e immagini Anthropic, FakeProvider che registra testo e immagini; NuExtract: rifiuto per modello (deviazione 1), MRZ tolte nel runner (deviazione 2) (05/12/2026) |
| P2 | #71 | Scelta iniziale: chosen_at (0101), first_choice + first_choice_view, GET /ai/first-choice solo superuser, cloud_image_ok, notifica una volta, passo del giro e scheda in Impostazioni → AI (05/12/2026) |
| P3 | #74 | Lettore di foto sul PC finché manca la scelta (filtro nel runner, solo lettore_foto: deviazione 1); read_image(data=) rilancia ConsentRequired; locandine PUBLIC_IMAGE; lettura per sito con l'AI e runner.still_local; local_only tolto (test AST, resta local_models_only in _read_local); read_locally IDENTITY_IMAGE fino a P4 (deviazione 2); ai_reading e AiReadingSwitch con il provider accanto; stima sulla catena vera (05/12/2026) |
| P4 | #76 | Documenti: identità e dubbio riconosciuti sul PC prima di ogni invio (consent.py), da_confermare senza analisi automatica, conferma come gettone monouso con 409 dallo stato salvato, archiviazione come identità dopo ogni conferma, Salute analizzata, Revisore senza identità né dubbio, «Leggi con l'AI» con la finestra di conferma; deviazioni: «Letto con» senza nome del provider (niente migrazione), MRZ già tolte dal runner (05/12/2026) |
| P4-bis | #79 | «È un documento d'identità?» (Sì / No) nella finestra di conferma per i documenti nel dubbio: No = documento normale (`identity_user_says_no`, migrazione 0102), testo pseudonimizzato al cloud, categoria dell'Analista o «altro», letto dal Revisore; Sì o nessuna risposta = identità come prima; immagine solo con la sua conferma; deviazione: il No non vale contro la MRZ (05/12/2026) |
| P5 | #77 | Regole (skill, agenti, architettura, spec principale) su run_role(data=, consents=) e privacy/destination; prova reale senza AI: artribune.com 0 annunci in 3 letture (prima 717 falsi), carta d'identità finta senza provider resta sul PC senza chiamate, GET /ai/first-choice solo al superuser; prova con Ollama e cloud scritta per l'utente (docs/prove/2026-12-05-provider-ai-liberi.md); errori riuniti (639–655); commit.sh col trailer nei worktree; retrospettiva docs/ottimizzazione/provider-ai-liberi.md (05/12/2026) |
| D1 | #101 | Privacy: valori dei campi etichettati dei documenti d'identità tolti prima del cloud (`strip_identity`), «Cognome:»/«Nome:»/«Luogo di nascita:» pseudonimizzati in ogni testo; difetto 1 della prova P5 chiuso (05/12/2026) |
| D2 | #102 | Lettura delle foto sul PC con `qwen3.5:4b` (12 s su 8 GB), attesa massima 90 s, pausa di 10 minuti e notifica se il modello non risponde (05/12/2026) |
| D3–D5 | #109 | Niente testo vuoto al cloud e «solo il testo» non proposto con OCR vuoto; la domanda di conferma non è più un errore; l'etichetta dice dove è stato analizzato il testo (migrazione 0103). Dalla revisione: foto HEIC, testo vuoto controllato dopo la MRZ, finestra immagine per le scansioni senza testo (05/12/2026) |
| D6 | #108 | Decisione di Carlo: con l'abbonamento i livelli tornano a scegliere il modello (peso «consumo»: economico haiku, bilanciato sonnet, qualità opus); controlli del profilo su haiku e contati come automatici, lettera automatica su sonnet; la scelta fissa dell'utente vince sempre (05/12/2026) |
| D7 | #115 | «Indaga» manda all'AI solo le righe del registro di chi indaga: ogni riga del registro del server porta utente e richiesta; utente normale solo le proprie voci della stessa operazione (traceback compreso), amministratore tutto (05/12/2026) |
| D8 | #121 | Nessun lavoro automatico usa Opus senza scelta fissa del ruolo, riserva e chiave API comprese; con livello «qualita» controlli del profilo e lettera automatica su sonnet; la scelta fissa vince sempre (05/12/2026) |
| D9 | #122 | Date affiancate non più lette come telefono, telefono dopo una data mascherato, intestazioni dei documenti non più nomi; 3 guardie di mutazione (05/12/2026) |
| D10 | #123 | «Indaga» riceve la riga tecnica del traceback (`clean_log_line`), senza segreti, credenziali negli indirizzi né cartella dell'utente; risposta dell'AI senza nomi di eccezioni (05/12/2026) |
