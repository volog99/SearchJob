# Analisi dei risultati — Specifica di design

Nuova funzione da integrare dopo lo sviluppo iniziale. Si appoggia a
`2026-11-08-searchjob-design.md` (7.5 apprendimento, 8.5 Candidature e riepilogo settimanale) e a
`2026-11-09-candidature-spontanee-design.md`.

## 1. Obiettivo

Capire quali scelte portano più risposte e colloqui (fonte, canale, punteggio, CV, lettera,
orario…), provare varianti in modo controllato e proporre modifiche concrete che l'utente applica
con un clic.

Principi:
- **Il calcolo decide, l'utente approva:** nessuna modifica automatica; ogni proposta si applica
  con un clic e si può annullare.
- **Niente conclusioni su pochi dati:** regole statistiche esplicite (§ 3.3).
- **Zero token per i calcoli;** l'AI scrive solo un commento settimanale sui numeri aggregati.

## 2. Misure

Per ogni gruppo, tre tassi mostrati separatamente:
1. **qualsiasi risposta** (anche rifiuto);
2. **risposta positiva** (colloquio, richiesta documenti o informazioni) — base delle proposte;
3. **colloquio**.

Più il **tempo medio di risposta**. Una candidatura senza esito dopo 30 giorni conta come
"nessuna risposta"; una correzione manuale dell'esito aggiorna i calcoli.

Gruppi: fonte (o "spontanea" + fonte dell'azienda), canale (email / modulo / portale), fascia di
punteggio (70–79, 80–89, 90+), variante di CV e lettera, giorno e fascia oraria di invio,
distanza, settore, tipo di contratto, tipo di candidatura (annuncio / spontanea).

## 3. Esperimenti

### 3.1 Catalogo iniziale (`insights/data/experiments.yaml`)
| Elemento | Variante A | Variante B |
|---|---|---|
| Lunghezza lettera | breve | lunga |
| Oggetto email | ruolo | ruolo + punto di forza |
| CV | senza sommario | con sommario iniziale |
| Fascia di invio | mattina | pomeriggio |

### 3.2 Funzionamento
- **Un solo esperimento attivo alla volta.**
- Alla preparazione di una candidatura la variante si assegna a caso (50/50) e si mostra con
  un'etichetta ("Esperimento: lettera breve").
- L'utente può cambiarla: la candidatura resta valida ma **esce dall'esperimento**.
- Fascia di invio: in modalità automatica la coda rispetta la fascia; in manuale è solo un
  suggerimento, e conta la fascia reale di invio.
- Esperimenti in pausa o spenti dalle impostazioni.

### 3.3 Regole statistiche (`insights/stats.py`, in locale)
- Modello Beta-Binomiale (prior Beta(1,1)) sul tasso di risposta positiva: probabilità che una
  variante superi l'altra.
- **Minimo 15** candidature per variante prima di qualsiasi conclusione o proposta.
- **Vincitore** se la probabilità è **≥ 90%**.
- **Chiusura a 40** per variante: senza vincitore → "nessuna differenza"; si passa
  all'esperimento successivo del catalogo.
- Sotto il minimo, ogni gruppo o esperimento mostra "dati ancora insufficienti".
- Valori modificabili nelle impostazioni.

## 4. Proposte (`insights/proposals.py`)

Generate dal calcolo, mai dall'AI. Ogni proposta mostra il dato che la giustifica e ha
"Applica" / "Ignora"; quelle applicate hanno "Annulla" (si salva il valore precedente).

| Tipo | Condizione |
|---|---|
| Variante vincente come predefinita | esperimento concluso con vincitore |
| Disattiva fonte | ≥ 15 candidature dalla fonte e zero risposte positive |
| Alza soglia del punteggio | una fascia con ≥ 15 candidature ha tasso positivo inferiore di oltre il 90% di probabilità rispetto alle fasce superiori |
| Fascia oraria predefinita | esperimento "fascia di invio" concluso con vincitore |

Una proposta che riguarda una fonte o un'impostazione non più esistente si scarta.
Le proposte si applicano solo tramite le interfacce pubbliche di `settings`, `jobs` e `cv`.

## 5. Interfaccia

Nuova pagina **"Risultati"** nel menu:
- **Imbuto:** inviate → risposte → positive → colloqui → offerte.
- **Tabelle per gruppo** con i tre tassi, ordinabili; gruppi sotto il minimo con
  "dati ancora insufficienti".
- **Esperimenti:** quello in corso con avanzamento (es. 9/15 per variante), storico con vincitore
  o "nessuna differenza".
- **Proposte:** schede con dato, "Applica", "Ignora", "Annulla".
- **Stato vuoto** senza candidature: spiegazione di come si popola la pagina.

**Riepilogo settimanale** (8.5 dello spec principale): aggiunge 2–3 osservazioni scritte
dall'Assistente.

**Impostazioni → Risultati:** minimo per variante (15), soglia di sicurezza (90%), tetto per
variante (40), esperimenti accesi/spenti, commento AI acceso/spento. Valori vuoti → predefiniti.

## 6. Commento AI settimanale (`insights/weekly.py`)

- Input: solo numeri aggregati per gruppo ed esperimenti; niente nomi di aziende, testi di
  lettere o dati personali. Passa comunque da `privacy.pseudonymize()`.
- Ruolo Assistente, skill `roles/assistente/skills/risultati.md` (nessun prompt nel codice).
- Una chiamata a settimana; se non disponibile il riepilogo esce senza commento.
- Le osservazioni non generano proposte: sono solo testo.

## 7. Componenti

Nuovo modulo `backend/searchjob/insights/`:

| File | Responsabilità |
|---|---|
| `metrics.py` | tassi e tempi per gruppo |
| `stats.py` | confronto Beta-Binomiale e regole 15 / 90% / 40 |
| `experiments.py` | catalogo, esperimento attivo, assegnazione casuale, chiusura |
| `proposals.py` | generazione, applicazione, annullamento |
| `weekly.py` | aggregati e commento per il riepilogo |
| `data/experiments.yaml` | elementi e varianti |

Modifiche ad altri moduli (via interfacce pubbliche):
- `cv`: Redattore e Copywriter accettano il parametro di variante; i testi delle varianti stanno
  nei file dei ruoli.
- `applications`: ogni candidatura registra variante, fascia oraria, variante cambiata a mano.
- `companies.outreach`: la coda automatica rispetta la fascia oraria dell'esperimento.

## 8. Modello dati (SQLModel + migrazione Alembic)

- `Experiment`: `element`, `variants`, `status` (running / done / paused), `started_at`,
  `ended_at`, `result` (variante vincente o "no_difference").
- `ApplicationVariant`: `application_id`, `experiment_id`, `variant`, `overridden` (bool).
- `Proposal`: `kind`, `evidence` (JSON), `status` (new / applied / ignored / reverted),
  `previous_value` (JSON), `created_at`.
- Impostazioni: i cinque valori di § 5.

## 9. Errori e casi limite

| Caso | Comportamento |
|---|---|
| Nessuna candidatura / profilo vuoto | stato vuoto con spiegazione, nulla si rompe |
| Esito sconosciuto dopo 30 giorni | "nessuna risposta" |
| Esito corretto a mano | ricalcolo |
| Variante cambiata a mano | candidatura esclusa dall'esperimento |
| Proposta su elemento non più esistente | scartata |
| Commento AI non disponibile | riepilogo senza commento |

## 10. Test

Dati finti, provider finti, nessun token.
- `stats.py`: casi con probabilità note; soglie 15 / 90% / 40; "nessuna differenza".
- `experiments.py`: assegnazione casuale ripetibile (seme fisso), esclusione delle varianti
  cambiate a mano, un solo esperimento attivo, passaggio al successivo.
- `metrics.py`: tre tassi, 30 giorni senza esito, correzione manuale.
- `proposals.py`: ogni tipo, applica e annulla, proposta scartata.
- `weekly.py`: input solo aggregato (nessun nome o testo), assenza del provider.
- Impostazioni vuote → predefiniti.
- E2E: pagina "Risultati", stato vuoto, esperimento in corso, scheda proposta con
  "Applica" e "Annulla".

## 11. Fuori ambito
- Modifiche automatiche senza approvazione.
- Esperimenti su più elementi insieme.
- Proposte generate dall'AI.
