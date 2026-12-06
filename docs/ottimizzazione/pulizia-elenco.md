# Pulizia: elenco di ciò che si può eliminare (tappa 6, solo elenco)

Spec `superpowers/specs/2026-12-06-pulizia-versione-personale.md` §4 e decisione 5; piano `superpowers/plans/2026-12-06-pulizia.md`.
Stato: **bozza del 06/12/2026, da approvare da Carlo. Nessun file è stato cancellato.** Dopo l'ok si cancella in una PR
a parte (la storia resta in git). La cancellazione parte solo dopo R10 (i piani del ridisegno chiudono con R10).

## Come è stato verificato
- Ogni voce è stata cercata (nome e percorso) in codice, test, script, `roles/`, `catalog/`, `.claude/` (hook, skill,
  comandi), `AGENTS.md`, `README.md`, `docs/` e CI. Un riferimento **vivo** (codice, test, script, hook, skill, `AGENTS.md`)
  esclude la voce. Un riferimento solo da un altro documento chiuso si scrive qui sotto («link da ritoccare»).
- `third_party/`: un file è **citato** se compare in un `# Adattato da` (codice, ruoli, dati), nella mappa
  `riuso/2026-11-08-progetti-open-source.md` (percorso, cartella o `*`), o se lo legge uno script (`scripts/build_comuni.py`).
  Le cartelle LICENSE, NOTICE e SOURCE.md di ogni progetto si conservano sempre.
- Piano chiuso = tutte le righe `[x]` in `roadmap.md`, nessuna voce aperta che lo nomini.
- Escluso per decisione del capo: `docs/design/`, `docs/prove/ridisegno/`, piani e spec del ridisegno (variante F), e
  tutto ciò che il ridisegno cita ancora (rifacimento grafica, finestra del collaudo, monitor).

## Totale
| Gruppo | File | Righe | Peso |
|---|---|---|---|
| **A: eliminabili (nessun dubbio)** | 264 | 24 628 | 1,05 MB |
| **B: da decidere (Carlo)** | 110 | 15 970 | 0,94 MB |
| Totale se si approva tutto | 374 | 40 598 | circa 2,0 MB |

(Righe e peso di file di testo e font; `third_party/` pesa 7,2 MB in tutto, `docs/prove/ridisegno/` 19 MB e resta.)

## A: eliminabili
| Gruppo | File | Righe / peso | Motivo e rimando |
|---|---|---|---|
| A1 `pr-finestra-collaudo-f3.md`, `pr-r4.md`, `pr-r6.md`, `pr-r7b.md` (radice) | 4 | 102 / 14 KB | Bozze di PR già unite (#145, #156, #160, #168), committate per errore; nessun riferimento. Regola: `pr-<tappa>.md` non si committa. |
| A2 piani chiusi: `plans/` 2026-11-08 fase-1, fase-2; 2026-11-09 fase-3, fase-4, fase-6, piano-miglioramento; 2026-11-10 fase-8-sette-funzioni, fase-9-10, lavori-rimandati, profilo-a-mano-e-gestione; 2026-11-11 qualita-velocita-funzioni (+ `-avanzamento`); 2026-11-12 avvio-senza-password, otto-funzioni; 2026-12-02 stabilizzazione; 2026-12-05 fonti-mappa | 16 | 4 663 / 260 KB | Tutte le tappe sono `[x]` in `roadmap.md` (righe «Dove siamo», Stabilizzazione S1–S6, T6–T17 #17–#33, fonti-mappa «chiuso»). Nessun riferimento da codice, test, script o hook. **Link da ritoccare nella PR di cancellazione:** `roadmap.md` (otto-funzioni, stabilizzazione, fonti-mappa) e 4 spec del gruppo B (profilo-a-mano, qualita-velocita, selezione-rapida). |
| A3 `prove/` di fasi chiuse: `fase-6.md`, `fase-8.md`, `fase-10.md`, `fase-11.md`, `stabilizzazione.md`, `note-prova-reale.md` | 6 | 212 / 14 KB | Prove reali di blocchi chiusi, nessun riferimento vivo. `roadmap.md` e `proposte/` citano `stabilizzazione.md`: link da ritoccare. |
| A4 retrospettive in `ottimizzazione/`: `fase-1`, `fase-2`, `fase-3`, `fase-4`, `fase-6`, `fase-8`, `fase-10`, `fase-11`, `fase-5-decisioni`, `fase-6-decisioni`, `miglioramento-fase-0/1/2/3/5/6/7`, `analisi-2026-11-11`, `velocita-t4`, `qualita-velocita-funzioni`, `verifica-interfaccia-2026-11-10`, `otto-funzioni-retrospettiva`, `stabilizzazione`, `affinita-t7`, `inventario-2026-12-02` | 25 | 1 695 / 136 KB | Retrospettive di blocchi chiusi; le lezioni vive stanno in `lezioni/` e le regole in `errori.md`. Nessun riferimento da codice, test, script, hook. **Link da ritoccare:** `roadmap.md` (stabilizzazione, otto-funzioni, inventario), `proposte/2026-12-03-dopo-otto-funzioni.md`, `grafica-t5.md`; `analisi-2026-11-11` e `qualita-velocita-funzioni` si tolgono insieme alla spec B1 `qualita-velocita-funzioni-design`. |
| A5 `third_party/full-stack-fastapi-template/` tutto tranne LICENSE, SOURCE.md e `frontend/src/index.css` | 209 | 17 366 / 637 KB | Scheletro già estratto in `backend/` e `frontend/` (Fase 1 chiusa). Nessun `# Adattato da` e nessun percorso nella mappa (solo il nome del progetto). Citazioni solo in ricerche e piani chiusi. `index.css` si conserva: la ricerca grafica lo cita ancora. |
| A6 `third_party/react-dnd-kit-tailwind-shadcn-ui/` (4 file) | 4 | 590 / 15 KB | Già adattata in `frontend/src/components/Applications/Board.tsx`; nessun percorso citato nella mappa. **Da fare insieme:** il commento di `Board.tsx` dice «vedi third_party/» e va riscritto con la licenza (MIT) nel commento stesso. |

Totale A: **264 file, 24 628 righe, 1,05 MB.**

## B: da decidere (Carlo)
Hanno un rimando a un blocco chiuso, ma qualcuno li cita ancora come documentazione o come origine di un porting.
| Gruppo | File | Righe / peso | Perché dubbio | Proposta |
|---|---|---|---|---|
| B1 specs delle fasi chiuse (25): `2026-11-09-*-design` (analisi-risultati, annunci-affidabili, appunti, bacheca-candidature, candidature-spontanee, confronto-offerte, contatti, corsi-gratuiti, cv-colloqui, dashboard, errori-agenti, fonti-pubbliche-agenzie, obblighi-disoccupato, selezione-rapida-impostazioni, tragitto-reale, verifica-chiavi), `2026-11-10-*` (documenti-profilo, lavori-rimandati, ordine-semplicita, profilo-a-mano-e-gestione), `2026-11-11-cv-ats-documenti`, `2026-11-11-qualita-velocita-funzioni`, `2026-11-12-*` (avvio-senza-password, connettori-carriera, otto-funzioni) | 25 | 3 704 / 222 KB | Descrivono il comportamento deciso con l'utente e le regole di ogni funzione; nessun riferimento vivo, ma non esiste altrove una descrizione della stessa profondità (`architettura.md` è più sintetica). | Tenere finché non c'è `MAPPA.md` completa; poi eliminare. |
| B2 ricerche di riuso: `riuso/` fase-8, profilo-a-mano, lavori-rimandati, analisi-completa, riuso-area-ai | 5 | 421 / 38 KB | Ricerche di fasi chiuse; la sintesi sta nella mappa. | Eliminabili. |
| B3 `third_party/mrzmini/` (9 file; restano LICENSE, README, SOURCE) | 9 | 2 815 / 129 KB | Porting completo in `backend/searchjob/documents/mrz/`; `mrz/__init__.py` cita la cartella come origine. | Eliminabile se si riscrive l'intestazione con licenza MIT e commit di origine nel file. |
| B4 `third_party/career-ops/` non citato: `fonts/` (6 file, 164 KB: DM Sans e Space Grotesk, OFL), `keyword-match.mjs`, `modes/heuristics/recruiter-side.md`, `modes/it/*` (pipeline, README, interview/practice, interview/README) | 25 | 2 201 / 248 KB | `_moderno.css` nomina i due caratteri ma usa solo caratteri di sistema (commento nel file): i font non servono. Il resto è citato da nessuno. | Eliminabili. |
| B5 `third_party/ai-job-search/claude-prompts/` (`commands/apply.md`, `rank.md`, `skills/.../03..08-*.md`) | 8 | 1 779 / 132 KB | `roles/copywriter/system.md` cita `03-writing-style.md` e `06-cover-letter-templates.md` nel commento di origine (percorso diverso: `.claude/skills/`). Le altre non sono citate. | Tenere 03 e 06, eliminare il resto. |
| B6 `third_party/Resume-Matcher/` (`prompts/writing.py`, `schemas/models.py`, `resume-single-column.tsx`) | 3 | 1 862 / 61 KB | Citati solo da ricerche chiuse. | Eliminabili. |
| B7 `third_party/Jobs_Applier_AI_Agent_AIHawk/src/aihawk/plugins/*.md`, `plugins.py`, `secret.py` | 19 | 487 / 46 KB | La mappa dice «**C**: guida per ogni ATS» (piano non ancora fatto): valore futuro se si riprende la compilazione automatica dei moduli. | Tenere finché il capo non esclude la funzione. |
| B8 `third_party/job-ops/orchestrator/` onboarding e `prompt-templates.ts`, `scorer.ts` | 10 | 1 798 / 55 KB | La mappa cita `scorer.ts` come idea. | Eliminabili dopo R10 (onboarding ridisegnato). |
| B9 `third_party/autoply/` fixture e `form-filler` (4 file) | 4 | 621 / 16 KB | I test `test_apply_form.py` hanno le proprie fixture `greenhouse.html`/`lever.html`: nessun uso vivo. La ricerca fasi 2-4 li cita. | Eliminabili. |
| B10 `third_party/mini-swe-agent/` `agents/default.py`, `environments/local.py` | 2 | 282 / 11 KB | Citati dalla mappa come «ripiego per provider non Anthropic», lavoro rimandato (piano fase 4, riga 610). | Tenere (decisione sulla funzione, non sulla pulizia). |

Totale B: **110 file, 15 970 righe, 0,94 MB** (con B10 e B7 conservati: meno 21 file, 0,06 MB).

## Da conservare (anche se sembrano vecchi)
| Cosa | Motivo |
|---|---|
| `docs/riuso/2026-11-08-progetti-open-source.md` e le ricerche che cita (`ricerca-fasi-2-4`, `ricerca-fase-5`, `ricerca-fase-9`, `ricerca-cv-documenti`, `ricerca-funzioni-connettori`, `riuso-area-app`, `riuso-area-fonti`, `riuso-online-js`) | La mappa è letta da `AGENTS.md`, skill `searchjob-dev`, agente ricercatore; le ricerche sono citate da piani aperti e dal quaderno. |
| `riuso/2026-11-10-termini-abbonamento.md`, `riuso/dati/fisco_2026_bozza.yaml` | Citati dal codice (`claude_cli.py`, `subscription.py`, `providers.yaml`, `SubscriptionNotice.tsx`). |
| `superpowers/specs/2026-11-08-searchjob-design.md` | Fonte di verità (`AGENTS.md`, `README.md`, skill). |
| Piani e spec di blocchi con voci aperte in roadmap: `estrazione-locale`, `js-formati`, `provider-ai-liberi` (piani, spec, `ottimizzazione/*`, `prove/2026-12-0*`, `riuso/*ricerca-estrazione-locale`, `ricerca-js-formati`); `collaudo-carlo*` (`checklist.json`, `inventario.md`, `.md`, `pagina.html`: usati da `scripts/collaudo_*.py` e dai test) | Prova dell'utente e decisioni aperte (`roadmap.md` righe 123, 136, 144, 148, 184–202); letti da script e test. |
| `fase-5` (piano, `ottimizzazione/fase-5.md`, `prove/fase-5.md`, `riuso/2026-11-09-ricerca-fase-5.md`) e `fase-9.md` in `ottimizzazione/` | `backend/.../scam_rules.yaml` cita la fase 5; la mappa cita `fase-9.md`. |
| Ridisegno: `docs/design/`, `docs/prove/ridisegno/` (19 MB), piani e spec variante F; finestra del collaudo e monitor (piano, spec, mockup, `ottimizzazione/`, `prove/`), `rifacimento-grafica` (piano, spec, riuso, ottimizzazione), `grafica-t5.md`, `docs/collaudo/*.json` | Li usa il ridisegno (R1–R10); `docs/design/migliorie/collaudo.md` cita il mockup; `collaudo/*.json` sono letti da `schemas.py`, `store.py`, test. |
| `ottimizzazione/`: `errori.md`, `errori-*.md`, `errori-storiche.txt`, `categorie-errori.json`, `copertura-errori.md`, `lezioni/`, `regia.md`, `processo-di-lavoro.md`, `sessione-token.md`, `instabili.md`, `velocita-sviluppo.md`, `pulizia-misure.md`, `finestra-collaudo.md`, `monitor.md` | Letti da script, hook, skill, test e `AGENTS.md` (`riunisci_errori.py`, `controlla_errori.py`, `unisci-tappa.sh`, `avvia-regia.sh`). |
| `docs/idee/quaderno.md`, `docs/proposte/`, `docs/fonti/`, `docs/architettura.md`, `docs/roadmap.md`, `docs/avvio.md` | Citati da `AGENTS.md` o dalla roadmap. |
| `third_party/comuni-italiani/` intero | `scripts/build_comuni.py` legge `comuni.json` e `italy_geo.json` (784 KB); i due README sono le note di licenza dei dati. |
| `third_party/JobSpy/` intero (39 file), `JobRadar`, `job-radar-agent`, `rendercv` (`date.py`) e le parti già adattate di `career-ops`, `Resume-Matcher`, `ai-job-search`, `job-ops`, `AIHawk`, `autoply` | Citati da un `# Adattato da` o dalla mappa (JobSpy: «`jobspy/*` fonte opzionale»). `career-ops/modes/oferta-signals/*` è citato da `jobs/scam.py`. |
| In ogni cartella di `third_party/`: LICENSE, NOTICE, SOURCE.md | Licenze e origine. |
| `scripts/build_comuni.py`, `frontend/src/vendor/` | Rimandi a `third_party/` e licenze di Leaflet. |

## Cosa serve alla PR di cancellazione
1. Cancellare A (e i B approvati), con `git rm`.
2. Ritoccare i link che restano senza destinazione: `roadmap.md` (righe di stabilizzazione, otto-funzioni, fonti-mappa,
   inventario, otto-funzioni-retrospettiva), `proposte/2026-12-03-dopo-otto-funzioni.md`, `ottimizzazione/grafica-t5.md`,
   tre spec di B1 se restano; sostituirli con «vedi la storia di git, PR #N».
3. Riscrivere il commento di `Board.tsx` (A6) e, se B3 è approvato, l'intestazione di `documents/mrz/__init__.py`.
4. Controllo prima di unire: `grep` dei nomi cancellati su codice, test, script, `.claude/`, `AGENTS.md`; `check.sh`
   dei controlli sul repo (mappa, link) verde.
5. `.gitignore`: aggiungere `pr-*.md` (la regola dice di non committarli: quattro ci sono finiti).

## Note sul lavoro
- Strumenti usati da fuori (nessuna dipendenza aggiunta): script Python di conteggio e di ricerca dei riferimenti,
  non committati.
- Il conteggio dei file «citati» di `third_party/` è prudente: una cartella citata per intero (`...jobspy/*`, `plugins/*.md`)
  conta come citata.

## Esito della cancellazione (06/12/2026)
Cancellati A (tranne `docs/prove/stabilizzazione.md`, voce aperta in roadmap) e i B approvati da Carlo. Tenuti: spec B1 e
`searchjob-design`; `career-ops/fonts/` e `modes/it/interview/*`, `Resume-Matcher` `writing.py`, `job-ops` `scorer.ts` e
onboarding, `autoply` (citati dalla mappa del riuso); `ai-job-search` 04, 05, 07, 08; JobSpy e `comuni-italiani`.
Il commento di `Board.tsx` resta (PR #170 lo modifica).
