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

## Registro di avanzamento
| Tappa | Stato | PR | Note |
|---|---|---|---|
| N0 | in corso (12:07) | — | |
| N1 | da fare | | |
| N2 | da fare | | |
| N3 | da fare | | |
| N4 | da fare | | |
