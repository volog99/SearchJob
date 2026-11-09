# Dashboard — Specifica di design

Nuova pagina principale, da integrare dopo lo sviluppo iniziale. Si appoggia a
`2026-11-08-searchjob-design.md` (Annunci, Candidature) e, se presenti, a
`2026-11-09-analisi-risultati-design.md` e `2026-11-09-annunci-affidabili-design.md`.

## 1. Obiettivo

Una panoramica da cui partire ogni giorno: quanti annunci, quanti pertinenti, quante candidature,
cosa fare oggi, come va la ricerca e quali mansioni il mercato chiede (con e senza requisiti).
Tutti i calcoli sono **locali e senza token**.

## 2. Navigazione

- `/` diventa la **Dashboard**; il Profilo si sposta su `/profilo` e il menu si aggiorna.
- In alto: selettore del periodo **7 / 30 / 90 giorni / tutto** (predefinito 30).
- Tutto si riferisce al profilo attivo.
- Periodo e interruttore "Solo pertinenti" si ricordano nel browser (preferenza locale).

## 3. Sezioni

1. **Totali** (tre schede): annunci rilevati, annunci pertinenti (punteggio ≥ soglia del profilo),
   candidature inviate. Ognuna con la variazione rispetto al periodo precedente di pari durata
   (assente con "tutto").
2. **Da fare oggi:** candidature in "Serve intervento", solleciti in scadenza, colloqui nei
   prossimi 7 giorni, fonti in errore o "Da aggiornare". Ogni voce porta alla pagina giusta.
   Vuoto → "Tutto in ordine".
3. **Migliori annunci nuovi:** i 5 annunci proposti con punteggio più alto non ancora aperti, con
   "Candidatura veloce".
4. **Andamento:** grafico giornaliero di annunci rilevati, pertinenti e candidature nel periodo.
5. **Imbuto:** inviate → risposte → colloqui → offerte con i tassi; link alla pagina "Risultati".
   Senza la funzione Analisi dei risultati si calcola dagli stati delle candidature.
6. **Mansioni** — interruttore "Solo pertinenti" (spento di default: tutti gli annunci rilevati):
   - **Top 10 con requisiti:** mansione, numero di annunci, i 3 requisiti più frequenti con
     percentuale e confronto con la scheda: ✓ soddisfatto, ✗ non soddisfatto, ? dato assente nel
     profilo;
   - **Top 10 senza requisiti:** mansione e numero di annunci.

   Clic su una mansione → Annunci filtrati per quella mansione e periodo.
7. **Stato del sistema:** ultima ricerca, prossima ricerca pianificata, token AI spesi nel mese
   (e costo stimato se il provider lo fornisce).

## 4. Mansioni e requisiti (senza token)

Calcolati **una volta sola**, alla normalizzazione dell'annuncio, e salvati sull'annuncio.

### 4.1 Mansione (`jobs/occupation.py`)
- Titolo → professione ESCO in italiano con `jobs/esco.py` (etichette e sinonimi).
- Non riconducibile → titolo normalizzato (minuscole, senza "m/f", "(m/f/x)", sedi e codici),
  raggruppato per testo uguale.

### 4.2 Requisiti (`jobs/requirements.py`, `jobs/data/requirements_rules.yaml`)
Regole locali sul testo:
- patente (B, C, CE, D, CQC…);
- titolo di studio (licenza media, qualifica, diploma, laurea triennale/magistrale);
- anni di esperienza ("almeno 2 anni", "esperienza pregressa");
- lingue con livello (inglese B1…);
- abilitazioni e certificazioni (HACCP, muletto, PLE, sicurezza, ecc.).

Ogni requisito: tipo, valore, obbligatorio sì/no (diciture "richiesto", "indispensabile",
"necessario" vs "preferibile", "gradito"). Se il Valutatore ha già estratto i requisiti obbligatori
(spec "Annunci affidabili"), prevale il suo risultato.

**Senza requisiti:** nessun requisito obbligatorio, oppure diciture come "nessuna esperienza
richiesta", "anche prima esperienza", "formazione a carico dell'azienda", "senza esperienza".

### 4.3 Confronto con la scheda
Per ogni requisito: ✓ se il dato è nel profilo e lo soddisfa, ✗ se c'è e non lo soddisfa,
? se il campo è vuoto.

## 5. Componenti

**Backend**
- `jobs/occupation.py`, `jobs/requirements.py` (+ regole YAML), chiamati dalla normalizzazione.
- Nuovi campi su `Job`: `occupation_code`, `occupation_label`, `requirements` (JSON),
  `no_requirements` (bool). Migrazione Alembic + comando di migrazione dati una tantum per gli
  annunci esistenti.
- Nuovo modulo `backend/searchjob/dashboard/` (solo lettura):
  - `service.py`: calcola le sezioni usando le interfacce pubbliche di `jobs`, `applications`,
    `insights` (se presente) e `ai` (registro delle chiamate per i token);
  - `api.py`: `GET /dashboard?profile_id=…&days=30&pertinent_only=false`, una sola chiamata per
    la pagina, risposta validata su schema.

**Frontend**
- `routes/_layout/index.tsx` → Dashboard; Profilo in `routes/_layout/profilo.tsx`.
- `components/Dashboard/`: `Totals`, `TodoList`, `TopJobs`, `Trend`, `Funnel`, `Occupations`,
  `SystemStatus`.
- Grafici con i componenti chart di shadcn/ui (Recharts).

## 6. Errori e casi limite

| Caso | Comportamento |
|---|---|
| Nessun profilo | invito a creare il profilo, nessun calcolo |
| Nessun annuncio o candidatura | stato vuoto per sezione con il passo successivo ("Avvia la prima ricerca") |
| Profilo senza dati sui requisiti | tutti "?", nessun errore |
| Titolo non riconducibile a ESCO | mansione = titolo normalizzato |
| Analisi dei risultati assente | imbuto dagli stati delle candidature |
| Registro token non disponibile | sezione mostra "n.d." |

## 7. Test

Dati finti, nessun token.
- Requisiti: un caso per regola, obbligatorio vs preferibile, "senza requisiti", falsi positivi
  ("esperienza" generica, "patente" in altri contesti).
- Mansioni: titoli diversi nella stessa professione ESCO; titolo non riconosciuto.
- Migrazione dati: annunci esistenti aggiornati una volta, idempotente.
- Dashboard: conteggi per periodo, variazione rispetto al periodo precedente, interruttore
  pertinenti, ✓/✗/? con profilo pieno e vuoto, database vuoto.
- E2E: `/` è la Dashboard; clic su una mansione apre Annunci filtrati; Profilo su `/profilo`.
