# Riuso per «Andamento» (T10) — 07/12/2026

Usata da `docs/superpowers/specs/2026-12-07-funzioni-prima-del-collaudo.md` §2.9 (tappe T10a e T10b).

## Prima di tutto: buona parte esiste già
- Pagina `/statistiche` (`components/Insights/InsightsView.tsx`): imbuto, tassi per gruppo, esperimenti A/B, proposte, distribuzione voti. Va estesa, non rifatta.
- «Andamento» è già il titolo di una scheda del cruscotto (`components/Dashboard/Trend.tsx`): nome da disambiguare.
- `insights/metrics.py::group_rates`: fonte, canale, fascia di voto, variante, giorno, ora, distanza, settore, contratto, tipo, età annuncio; n, risposta, positiva, colloquio, giorni medi.

## Pezzi
| Pezzo | Fonte (URL, percorso) | Licenza | Uso | Cosa fa risparmiare | Adattamento | Rischi |
|---|---|---|---|---|---|---|
| Imbuto a barre | `frontend/src/components/Dashboard/Funnel.tsx` | nostro | riuso | grafico imbuto senza librerie | aggiungere trovati, analizzati e % rispetto al passo precedente | trovati/analizzati sono annunci, candidati sono candidature (anche spontanee): non è la stessa coorte |
| Linee in SVG | `Dashboard/Trend.tsx` (`trendPoints`, `visibleDays`) | nostro | riuso | grafico nel tempo | serie diverse | nessuno |
| Confronto fra periodi | `dashboard/service.py::_totals(start,end)`, `_trend`, `Dashboard/Totals.tsx` | nostro | riuso | confronto 14 giorni | chiamata su due finestre di 14 giorni, più risposte e colloqui | risposte recenti ancora in attesa (`WAIT_DAYS=30`): confrontare le risposte entro N giorni, o solo l'attività |
| Tassi, tempi, esiti | `insights/metrics.py` | nostro | riuso | quasi tutta la richiesta «per gruppo» e i tempi | aggiungere mediana (oggi solo media); `reply_days` solo da eventi `risposta_*` | l'imbuto API conta tutte le inviate, i gruppi solo quelle concluse: dichiararlo |
| Consigli con soglie | `insights/proposals.py` (`MIN_N=15`, `_sources`, `_threshold`), `stats.py::prob_better` (>=0,9), impostazioni `exp_min_n`, `exp_cap` | nostro | riuso | motore dei consigli, con applica/annulla | nuove regole come funzioni accanto a quelle | pochi dati: «dati insufficienti» |
| Costo AI | `ai/models.py::AiCall` (`cost_eur`, `role`, `profile_id`, `auto`) | nostro | riuso | nessun tracciamento nuovo | somma per periodo e ruolo; costo per candidatura inviata | chiamate senza `profile_id`; abbonamenti con costo 0 (non verificato) |
| Fermate | evento `serve_intervento` con motivo (`applications/quick_apply.py::_stop`) | nostro | riuso | conteggio e motivi | raggruppare per motivo (testo libero) | invio email fallito passa anche da `on_fail`/`invio_non_riuscito`; per le «automatiche» non c'è un campo su `Application` (c'è solo l'impostazione `AppSettings.auto_apply`, `settings/models.py:26`): la distinzione viene dal contratto C0 della spec dell'invio (`sent_by`, `stop_code`) |
| Velocità e calibrazione: mediana e p75 per passaggio, «oltre la finestra tipica», banda sotto/dentro/sopra | https://github.com/santifer/career-ops `funnel-velocity.mjs`; non è in `third_party/` (c'è solo `modes/followup.md`) | MIT (LICENSE della copia locale) | copia adattata in Python (pochi calcoli) | definizioni e soglie: nessun confronto sotto n=20, mediane con almeno 3 misure, gli in attesa esclusi | su `ApplicationEvent` | letto tramite riassunto di WebFetch, non riga per riga |
| Regole di consiglio per canale/fonte | stesso repo, `analyze-patterns.mjs` | MIT | idea + soglie | canale: almeno 8 invii e 10 punti sotto gli altri; famiglia di ruolo: n>=20, tasso doppio; intervallo di Wilson al 95% | regole in `proposals.py` | letti i primi 100k caratteri su 107k |
| Sankey, mediana per fase, A/B con intervalli | https://github.com/ashtonmths/JAT | Apache-2.0 (file LICENSE) | solo idea | elenco di viste utili | nessuno | percorsi del codice e libreria grafica non verificati; Sankey sconsigliato (le barre bastano) |
| Imbuto, risposta per fonte, tempo in fase | https://github.com/manasmaheshwari/job-tracker `job_tracker/db.py` | MIT (dichiarata sulla pagina) | nulla da prendere | abbiamo già di più | — | percorso preso dal README |
| JobSync (cruscotto attività e obiettivi) | https://github.com/Gsync/jobsync | MIT (dichiarata sulla pagina) | idea: obiettivo settimanale di candidature | — | — | cruscotto non ispezionato |

## Cosa mostrano i prodotti
- Huntr (https://help.huntr.co/en/articles/10042709-maps-and-metrics): imbuto salvati→candidature→colloqui→offerte con percentuali, filtro per date, annunci salvati per giorno/settimana/mese.
- Simplify (https://help.simplify.jobs/articles/6486416-flow-chart-insights): diagramma di flusso con candidato, screening, colloquio, offerta, rifiuto, senza risposta; istantanee, esportazione PNG.
- Teal: widget «Job Search Pipeline»; la pagina ha risposto 403, contenuto solo da ricerca.

## Soglie citabili (utenti Huntr, dati autodichiarati, non Italia: riferimenti, non obiettivi)
| Dato | Valore | Fonte |
|---|---|---|
| Candidatura→colloquio, siti aziendali / pagine ATS / portali | 6,0% / 4,8% / 3,4% (T3 2026) | https://huntr.co/research/job-search-trends-q3-2026 |
| Giorni candidatura→colloquio (mediana) / colloquio→offerta | 5 / 7 (T3 2026) | stessa |
| Candidature ripetute alla stessa azienda | 5,9% la prima, 2,4% per invio oltre 8 | stessa |
| CV su misura contro generico | 5,71% contro 3,09% (10/2024–06/2026; il divario si riduce a parità di persona) | https://huntr.co/research/job-search-trends-q2-2026 |
| Volume per utente | 8,0% con 11–20 invii, 2,4% oltre 100 (associazione, non causa) | T3 2026 |

`templates/benchmarks.yml` di career-ops (risposta 2–13%, tipico 3%; prima risposta 5–14 giorni) cita fonti deboli senza URL, e i 5–14 giorni sono una loro stima: non citarli come benchmark.

Regole proposte (nostre, da approvare): confronto con i benchmark solo da n>=20; «in ritardo» dopo 14 giorni (stima), «senza risposta» a 30 (già nello spec); gruppi confrontati solo con n>=15 e `prob_better`>=0,9.

## Non verificato
- Nessun benchmark italiano affidabile su risposta o tempi (una sola ricerca).
- Cifre Huntr lette tramite riassunto di WebFetch: ricontrollare sulla pagina prima di metterle nell'interfaccia.
- Teal (403); eventuali statistiche di Simplify oltre al diagramma.
- Come distinguere una candidatura automatica da una manuale nei dati: oggi solo `profile.apply_mode` e `AppSettings.auto_apply` (`settings/models.py:26`), impostazioni e non dati della candidatura; risolto dal contratto C0 (`Application.sent_by`).
- Niente codice eseguito né test.

## Consiglio
1. Estendere `/statistiche` con `metrics`, `proposals`, `Funnel`, `Trend` e `AiCall`: nessuna dipendenza né libreria grafica.
2. Da fuori prendere solo da career-ops (MIT): mediana per passaggio, soglie di campione minimo, regola per canale.
3. Benchmark Huntr come nota con fonte e anno, mai come voto; niente Sankey.
