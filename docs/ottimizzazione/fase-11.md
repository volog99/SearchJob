# Fase 11 — consumo e ottimizzazioni

## Consumo per blocco
| Blocco | PR | Note |
|---|---|---|
| N0 — Documenti e mockup | #87 | spec, ricerca di riuso, 2 tavole nuove |
| D1 — Lettura robusta | #88 | lettori per formato in `documents/readers/`, OpenCV per le foto |
| D2 — Catalogo | #89 | regole in YAML, AI locale con visione, fronte/retro; trovate 2 fughe di dati sanitari (regola 154) |
| D3 — Finestra «Dati trovati» | #90 | lotto di caricamento; E2E con backend vero e con risposte simulate |
| C1 — ATS e controllo del PDF | #91 | pesi di Resume-Matcher, blocchi alla Reactive Resume; modello ATS predefinito |
| C2 — Studio «Crea CV» | #92 | 2 cicli in più: anteprima superata (155), clic dopo il trascinamento (156), E2E del tema instabile (157) |
| C3 — Rafforza il CV | #94 | ruolo nuovo con due skill; fedeltà con le risposte come fatti ammessi |

Sessione principale, nessun subagente. Per ogni milestone, un check completo in background mentre si legge il
codice della successiva (solo lettura, nessuna modifica).

## Sprechi trovati
- **Rotte simulate negli E2E con la query** (D3): `**/documents` non intercetta `/documents?batch=…`; si usa
  `**/documents*`.
- **Due righe JSON rifatte da biome** (C3): una sostituzione a riga singola non trovava più il testo dopo la
  formattazione. Regola: le modifiche con lo script si fanno prima di `biome --write`, oppure si cerca il testo
  formattato con `sed -n`.
- **Test passato per caso** (C2): un clic dopo il trascinamento a volte veniva scartato. Tre esecuzioni di fila
  prima di dire «stabile».

## Ottimizzazioni applicate
- Regole 154–157 in `errori.md`.
- `make_pdf_at` nei generatori di documenti finti, per provare colonne e posizioni senza Chromium.
- Lista unica `documents.models.SENSITIVE` per le categorie che non vanno mai al cloud.

## Lavori rimandati (R1–R4)
| Blocco | PR | Note |
|---|---|---|
| R1 — PDF scansionati con l'AI locale | #97 | 9 giri di controllo: `main` cambiava sotto (PR #96–#103 di un'altra sessione) con 9 E2E rossi da correggere |
| R2 — Stima del costo | #104 | biome toglieva la prop `role` (regola 533, numerata 195 fino al 03/12/2026) |
| R3 — Lingue e patenti dal catalogo | #105 | ridotto: la modifica per sezione era già arrivata con la #102 |
| R4 — Preferenze salvate da sole, SFL in Obblighi | (questa) | riuso di `useAutosave` della #99 invece di `use-debounce` |

Sprechi: ogni unione di `main` costava un controllo completo (8 minuti). Applicato: `scripts/merge_errori.py`
per il conflitto ricorrente su `errori.md` e la regola «unire `main` prima di aprire la PR» nella skill.

## Rimandati
- Nessuno.
