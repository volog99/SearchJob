# Indagine online su chi assume — piano di esecuzione

Spec (approvata dal capo il 07/12/2026, PR #236): `../specs/2026-12-07-indagine-online.md`.
Stato: approvato da Carlo il 07/12/2026. N0 avviata il 07/12 alle 12:07.

## Come si va veloci senza abbassare la qualità
- N0 (primo commit di N1) fissa i contratti; poi N1, N2 e N3 partono **insieme** dal suo branch, su file disgiunti.
- Le PR restano in bozza finché non serve il gate completo; revisore, CI (e critico per N4) partono sullo stesso head.
- Unioni in ordine: N1 → N2 → N3 → N4. Dopo ogni unione le successive uniscono `main`.
- Prima di ogni tappa e di ogni unione: `gh pr list` con i file.

## Tappe

| Tappa | Contenuto (spec) | File propri | Modello | Stima spec |
|---|---|---|---|---|
| N0 | Contratti: tipi, modelli e migrazione, `policy.py`, test di contratto e finti, firme dei moduli (§4.1–4.5) | `inquiry/{__init__,types,models,policy}.py`, `inquiry/data/review_sites.yaml`, `inquiry/collectors/__init__.py`, migrazione, `searchjob/models.py`, `tests/inquiry/` | opus | dentro N1 |
| N1 (complessa: privacy) | Soggetti, omonimi, vita privata, raccoglitori motori/persona/Reddit/GDELT/HN/segnali locali, `similar` pubblica (§4.2, §5, §7) | `inquiry/{subjects,relevance}.py`, `inquiry/collectors/{search,person,reddit,news,hn,local}.py`, `inquiry/data/private_terms.yaml`, `jobs/reviews.py`, `jobs/sources/reddit.py` | opus | 14 h |
| N2 (complessa: sicurezza) | Pagine dirette, Places, GLEIF, link ufficiali, VIES se c'è, passaggio al capo 3B (§4.3, §5, §10) | `inquiry/collectors/{pages,trustpilot,glassdoor,indeed,places,official}.py`, `inquiry/handoff.py` | opus | 14 h |
| N3 (complessa: privacy) | Ruolo, sintesi con `<PERSONA_1>`, fedeltà, servizio, stima e conferma, cache, pulizia, route, «Incolla il testo» (§4.4–4.5, §6, §7) | `roles/reputazione_soggetto/`, `inquiry/{synthesis,fidelity,service}.py`, `inquiry/data/alarm_terms.yaml`, `api/routes/inquiry.py`, `api/main.py`, client generato | opus | 12 h |
| N4 | Pulsante, finestra, E2E con backend finto, prova reale su 3 datori, documenti (§8, §12) | `frontend/src/components/Jobs/{JobDetail,InquiryDialog}.tsx`, `frontend/tests/`, `docs/` | sonnet | 8 h |

File condivisi: `collectors/__init__.py` (le righe di `COLLECTORS` le aggiunge N1; N2 aggiunge le sue dopo l'unione
di N1).

## Sovrapposizioni con le PR aperte (07/12, 12:05)
| File | PR | Regola |
|---|---|---|
| migrazioni 0115, 0120 | #234, #233, #217, #212, #231 | numero libero; `down_revision` si riallinea prima dell'unione |
| `searchjob/models.py` | #231, #217, #212 | solo righe di registrazione |
| `api/main.py`, client generato | #234, #217, #211 e altre | N3 unisce `main` e rigenera il client prima del gate |
| `jobs/scam.py`, `jobs/vat.py` (T7) | #226 | solo lettura; VIES con import protetto |
| `components/Jobs/JobDetail.tsx` | #226 | N4 parte dopo l'unione di #226, o la unisce |
| `privacy/`, `ai/runner.py` | #235 | l'indagine non li tocca |

`jobs/websearch.py`, `companies/`, `applications/forms/`: solo import, nessuna modifica.

## Previsione (lette con `date`, inizio 07/12 12:06)
| Traguardo | Fine prevista |
|---|---|
| N0 | 07/12 13:15 |
| N1 unita | 07/12 18:00 |
| N2 e N3 unite | 07/12 23:00 |
| N4 unita e blocco chiuso | 08/12 13:00 |

Ipotesi: agenti in parallelo, un giro di revisione per tappa, CI senza code lunghe (oggi ci sono molte PR aperte).
Le ore della spec (48) sono la stima del lavoro, non il tempo a orologio. La prova reale di N4 e i controlli
CAPTCHA richiedono il capo al PC.

## Decisioni
- **07/12/2026, capo, Google Places: scelta B.** Come da spec: i testi delle recensioni si salvano 30 giorni con
  l'indagine. Rischio noto (le condizioni di Google vietano di conservarle: rischio sulla chiave del capo), scritto
  nelle impostazioni accanto alla chiave Google Places.
- **07/12/2026, Carlo:** tutta l'indagine in una sola unione (#250), con le tappe rivedute una per una e le bozze
  #245, #248 e #254 come riferimento (sostituisce «unioni in ordine N1 → N4»).
- **Deviazioni dallo spec accettate** (testo completo nelle descrizioni di #245, #248, #254 e #250):
  - N0/N1: segnali dell'annuncio fuori da `COLLECTORS`; «probabile» solo con nome e città (persona: nome ed
    `employer`); dominio aziendale più severo; filtro della vita privata solo per la persona; al massimo 2
    selezionatori; Reddit non guarda l'interruttore `reviews_reddit`; `inquiry_id` solo per la persona; anche il 401 è
    un blocco.
  - N3: `Inquiry.subject_ids` contiene chiavi; il resoconto è una fotografia `{report, evidence, sources}`;
    `InquiryEstimate`; il backend di ricerca lo passa la rotta; «Incolla» fuori stato dà 400.
  - N2: Chromium visibile dallo stesso `browser_type`; una prova per pagina di recensioni; dopo il passaggio il sito
    resta bloccato per quell'indagine; nessuna seconda pagina; struttura delle pagine vere non ancora misurata.
    Resta da controllare la soglia gratuita dello SKU Places nella console Google.
  - N4: casella solo per il selezionatore; il primo clic manda subito il `POST`; allarmi sopra il giudizio; toast e
    «Aspetta te» solo col dettaglio aperto.

## Registro di avanzamento
| Tappa | Stato | PR | Note |
|---|---|---|---|
| N0+N1 | fatta (07/12) | #250 (bozza #245) | contratti, soggetti, omonimi e vita privata, raccoglitori motori/persona/Reddit/GDELT/HN, segnali locali |
| N3 | fatta (07/12) | #250 (bozza #248) | ruolo, sintesi con `<PERSONA_1>`, fedeltà, servizio, 4 rotte, client |
| N2 | fatta (07/12) | #250 (bozza #254) | pagine dirette, passaggio al capo, Places, GLEIF e link ufficiali |
| N4 | fatta (07/12) | #250 | «Indaga su chi assume» e finestra; la prova reale è tra le cose da fare |

Blocco unito il 07/12/2026 alle 22:04; retrospettiva in `../../ottimizzazione/indagine-online.md`.

## Da fare
- [ ] Prova reale su 3 datori con il capo al PC, compresa la finestra con Chromium vero per il passaggio al capo
  (mai provata).
- [ ] Riga dell'indagine nel mockup, variante F (Carlo).
- [ ] L'avviso del CAPTCHA si vede solo con il dettaglio dell'annuncio aperto.
- [ ] La quota di Places non è condivisa sotto lo stesso lucchetto con `companies/finders/places.py`.
- [ ] Test instabile `frontend/tests/user-settings.spec.ts:190` (annotato in `ottimizzazione/instabili.md`).
