# Piano: invio automatico avanzato (07/12/2026)

Spec: `docs/superpowers/specs/2026-12-07-invio-automatico-avanzato.md` (PR #214). Contenuto di ogni tappa: la sua
riga del §11 e le sezioni citate qui; il piano aggiunge file, ordine e stime. **Approvato da Carlo il 07/12/2026.**

## Vincoli
- Nessun invio reale: SMTP, provider e pagine finte (§13). CAPTCHA solo rilevato (§6.2). Nessuna dipendenza nuova.
- `auto_send_enabled()` resta spento fino a I11 (§6.3).
- Una PR per tappa, TDD, revisore sul diff, critico sullo stesso head. Tappe «complesse»: esecutore opus.
- Migrazioni in serie: chi unisce per secondo riallinea `down_revision` (§11). `main` ha `0114_durata_colloquio`;
  #212 e #217 ne portano altre.
- Prima di ogni tappa: `gh pr list` e file delle PR aperte.

## Tappe
Percorsi sotto `backend/searchjob/`. Stima = ore del §11 (lavoro dell'agente, CI compresa) + 0,5 per il critico.

| # | Sezioni | File principali | Dipende da (spec) | PR esterne | Ore | Complessa |
|---|---|---|---|---|---|---|
| I0 | §6.4 | `ai/runner.py`, `privacy/`, `mail/replies.py` (commit finale) | — | #206, poi #217 su `mail/replies.py` | 6,5 | sì |
| I1a | §4.1, §6.1, §6.3 | `applications/gate.py` (nuovo, `SendClaim`), `auto_apply.py`, `quick_apply.py`, `settings/models.py`, `api/routes/app_settings.py`, `profiles/delete.py`, migrazione, messaggio in `frontend/src/components/Settings/` | I0 | #212, #206, #217 | 7,5 | sì |
| I1b | §4.7, §6.1 | `roles/selezionatore/`, eval, `gate.py`, `forms/run.py`, `forms/agent.py` | I0, I1a | #217 | 8,5 | sì |
| I2 | §6.5 | `cv/fidelity.py`, aggancio in `gate.py` | I1b | — | 9,5 | no |
| I3 | §4.2, §4.6 (email), §6.4 | `applications/channel.py`, `quick_apply.py` (`deliver_email`), `jobs/models.py` (`person_email`, migrazione), `jobs/contacts.py`, `forms/run.py` (variante A/B), `jobs/data/blocked_portals.yaml` | I1a | #207 (`jobs/contacts.py`) | 6,5 | sì |
| I4a | §4.3, §5 | `forms/recipe.py`, `forms/drift.py` (impronta), `forms/locators.js`, pagine finte, `models.py`, migrazione | — | #212, #217 (migrazioni, `models.py`) | 6,5 | sì |
| I4b | §4.4, §5 | `forms/replay.py`, `forms/run.py` | I4a, I1b | — | 7,5 | sì |
| I5 | §4.8, §5 | `forms/drift.py`, `roles/mappatore_campi/`, eval, `forms/recipe.py` | I4b | — | 7,5 | sì |
| I6 | §5 «Widget» | `forms/widgets.py`, `forms/fields.py` (`_pick`), pagine finte | I4b | — | 5,5 | no |
| I7 | §4.5 | `profiles/answers.py`, `forms/fields.py`, `applications/letter.py`, migrazione | I2 | — | 5,5 | sì |
| I8 | §4.6, §6.2 | `forms/outcome.py`, `forms/agent.py` (`_blocker`), `forms/run.py`, `applications/models.py` (`outcome`, migrazione), periodico | I4b | — | 5,5 | sì |
| I9 | §7 | `insights/experiments.py`, `applications/followup.py`, esportazione, `auto_apply.py` | I3, I8 | — | 6,5 | no |
| I10 | §8 | `frontend/src/{pages,components}`, `api/routes/` | I1a–I9 | ridisegno (#206, #211, #212, #217) | 5,5 | no |
| I11 | §6.3 | `gate.py`, Impostazioni, E2E con provider finti | I1b, I2, I4b–I8 | — | 1,5 | sì |

Totale: **90 ore** (83 del §11 + 7 di critico).

## Ordine e parallelismo
Regola (ok di Carlo): appena le dipendenze **di codice** ci sono, la tappa si sviluppa (su file disgiunti) e
aspetta solo per unire; le **unioni** seguono sempre le dipendenze del §11.

| Onda | In parallelo | Si apre quando | Si unisce |
|---|---|---|---|
| 0 | I0 (partita 07/12 10:50) | subito | dopo #206 |
| 1 | I1a, I4a | subito I4a; I1a appena unite #212 e #206 | I4a quando è verde; I1a dopo I0 |
| 2 | I1b; I3 (solo `channel.py`, email) ; I2 (solo `provenance` in `cv/fidelity.py`) | I1a unita (I2 subito dopo I4a) | I1b, poi I2 (con l'aggancio) e I3 (riallinea `forms/run.py`) |
| 3 | I4b; I7; I6 (solo `widgets.py`) | I1b unita; I7 dopo I2 | I4b, poi I6 e I7 (I7 riallinea `forms/fields.py`) |
| 4 | I5, I8 | I4b unita | I5, I8 (disgiunti: `drift`/`recipe` contro `outcome`/`agent`/`run`) |
| 5 | I9 | I3 e I8 unite | — |
| 6 | I10, poi I11 | I9 unita | — |

Cammino critico: I0 → I1a → I1b → I4b → I8 → I9 → I10 → I11 = **49 ore**. Con I1a sviluppata insieme a I0 (file
disgiunti) scende a circa **42 ore**. Le attese di #212, #206 e #217 non sono comprese.

**Fine prevista: 09/12/2026 alle 12:00**, se #206, #212 e #217 si uniscono entro il 07/12 alle 18:00 e gli agenti
lavorano senza pause (stima del 07/12; si aggiorna a ogni unione).

## Contratti e nuovo cammino critico (Carlo, 07/12)
Questa sezione sostituisce le onde e le stime sopra per lo **sviluppo**; le unioni restano nell'ordine del §11.

**C0 «Contratti dell'invio»** (2,5 ore): tipi, firme senza logica e test di contratto di gate, canale, esito,
riesecuzione, widget, banca delle risposte e provenienza. La ricetta è il contratto di I4a.

| Dipendenza | Tipo | Effetto |
|---|---|---|
| I1b su I1a; I2 su I1b; I3 su I1a; I7 su I2; I4b su I1b; I5, I6, I8 su I4b; I9 su I3 e I8 | interfaccia | si sviluppa su C0 |
| I4b, I5 su I4a (tabelle e impronta) | codice | si parte dal branch di I4a |
| I1a su #212 e #206 (file); I11 su tutte | codice | si aspetta |
| `forms/run.py` (I1b, I3, I4b, I8), `forms/fields.py` (I6, I7), `auto_apply.py` (I1a, I9) | stessi file | si riallinea all'unione |

Modello: opus per C0, I0, I1a, I1b, I3, I4a, I4b, I8, I11 (privacy, invio, sicurezza); sonnet per I2, I5, I6, I7,
I9, I10 (I5 e I7 restano sotto revisore opus).

**Cammino critico: circa 22 ore** = C0 2,5 + tappa più lunga (I2) 9,5 + unioni in serie su `forms/run.py` 5 + coda di
I9 e I10 3,5 + I11 1,5. **Fine prevista: 08/12/2026 alle 18:00**, se #206, #212 e #217 sono unite entro il 07/12 alle
18:00. Rischio: un contratto sbagliato costa rifacimenti nelle tappe che lo usano.

### I1c «Aziende preferite» (aggiunta il 07/12)
Spec §6.6. File: `companies/preferred.py` (nuovo), `companies/models.py` (migrazione), `applications/gate.py`, API in
`api/routes/companies.py`, `profiles/delete.py`; tasti in I10. Dipende da I1a (codice: `gate.py`) e da #217 (file).
Opus (invio). **3,5 ore** con il critico; in parallelo a I1b, fuori dal cammino critico. I11 dipende anche da I1c.

## Dipendenze verso altre spec e PR
- **Spec #216** (funzioni prima del collaudo) dipende da I0: a unione avvenuta, avviso a «funzioni» e a Carlo.
- #217 tocca `quick_apply.py`, `forms/run.py`, `models.py`, `profiles/delete.py` e `mail/replies.py`: non è nel §11,
  è una dipendenza in più rispetto al §11: I1a, I1b e il commit di mail di I0 si uniscono dopo di lei.

## Chiusura
`check.sh` in CI, prova con provider finti, roadmap, architettura, registro errori (`riunisci_errori.py`),
retrospettiva, nessun branch o worktree rimasto.

## Registro di avanzamento
| Tappa | PR | Stato |
|---|---|---|
| I0 | — | in esecuzione |
| I4a | — | in esecuzione |
