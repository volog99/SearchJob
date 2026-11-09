# Confronto offerte e trattativa — Specifica di design

Nuova funzione approvata il 2026-11-09. Si collega a Candidature (stato «offerta»), al calcolo del netto
(`jobs/salary.py`), ai CCNL (`jobs/ccnl.py`, `minimi.yaml`), al Tragitto reale
(`2026-11-09-tragitto-reale-design.md`) e alla legge sulla retribuzione attuale (`jobs/legal.py`).

## 1. Obiettivo

Quando arrivano una o più offerte, vederle affiancate con i numeri che contano davvero e preparare una risposta
per trattare, senza dichiarare la retribuzione attuale e senza inventare nulla.

## 2. Interfaccia

- **Pagina «Confronto offerte»,** raggiungibile:
  - da Candidature, con il pulsante «Confronta» quando ci sono almeno 2 candidature in stato «offerta»;
  - dalla scheda di una singola offerta.
- **Tabella** con 2–4 colonne, una per offerta. Righe:
  - azienda, ruolo, contratto (indeterminato, determinato con durata, somministrazione), periodo di prova, orario
    e part-time;
  - **RAL** e **netto mensile e annuo**, con il calcolo esistente (`net_monthly`, addizionali del comune) e le
    mensilità del CCNL;
  - CCNL e livello, con il confronto con i minimi («sopra», «al minimo», «sotto»);
  - benefit e welfare (buoni pasto, auto, assicurazione, smart working), inseriti a mano con valore mensile
    facoltativo;
  - **tragitto:** minuti, costo mensile e **netto reale** (dalla spec del tragitto);
  - scadenza per rispondere all'offerta.
- **Valori.** Ogni valore viene dall'annuncio o è inserito a mano, e la sua origine si vede. I campi mancanti
  mostrano «—» e si possono compilare.
- **Evidenze.** Il valore migliore di ogni riga è evidenziato. Non si calcola nessun voto complessivo: decidi tu.
- **«Prepara risposta per trattare»** su una colonna.
  - Bozza del Copywriter con la nuova skill `trattativa`. Payload:
    - RAL proposta e RAL desiderata (dalle Preferenze);
    - minimi del CCNL;
    - offerte concorrenti, solo in forma anonima (cifre e condizioni, senza nomi di aziende);
    - punti di forza dalla scheda.
  - **Mai la retribuzione attuale:** se l'azienda l'ha chiesta, la bozza applica la risposta prevista in
    `jobs/legal.py`.
  - La bozza deve passare la verifica di fedeltà ed è modificabile. Si invia con «Scrivi email» della rubrica,
    oppure si copia.
- **Mockup:** pagina nuova, da aggiungere all'«Anteprima UI» prima del codice.

## 3. Dati

- `OfferDetails` (una riga per candidatura in stato «offerta»): `application_id`, `ral`, `mensilita`,
  `contratto`, `durata_mesi`, `prova_giorni`, `orario`, `benefit` (JSON: nome e valore mensile),
  `scadenza_risposta`, `origine` (JSON: campo → annuncio o manuale).
- **Precompilazione** dai dati già estratti dall'annuncio (`salary_min`/`salary_max`, contratto, CCNL e livello).

## 4. Privacy e regole

- **Bozza:** passa da `run_role` (pseudonimizzazione) e dalla verifica di fedeltà. Non aggiunge mai esperienze,
  titoli o cifre che non siano nella scheda o nelle offerte.
- **Offerte concorrenti:** nel testo verso un'azienda le altre aziende non vengono mai nominate. Si può dire «ho
  un'altra proposta a X €» solo se l'utente spunta «posso citarla».

## 5. Casi limite

| Caso | Comportamento |
|---|---|
| Una sola offerta | Scheda singola con netto, minimi e tragitto; «Prepara risposta» disponibile |
| RAL mancante | Netto «—», invito a inserirla; la trattativa chiede la cifra prima di scrivere |
| CCNL sconosciuto | Riga «CCNL non indicato», nessun confronto con i minimi |
| Part-time | Minimi non confrontati, con la stessa regola già usata negli annunci |
| Offerta scaduta | Colonna grigia con «scaduta il …» |

## 6. Test

- **Tabella:** netto, mensilità del CCNL, confronto con i minimi e netto reale coerenti con le funzioni
  esistenti; il migliore di ogni riga è evidenziato.
- **Trattativa:**
  - il payload non contiene nomi di altre aziende né la retribuzione attuale;
  - la bozza fallisce la verifica di fedeltà se aggiunge un titolo;
  - «posso citarla» spento → nessuna cifra concorrente nel testo.
- **Precompilazione** dall'annuncio e indicazione dell'origine.
- **Proprietà:** 404 per un altro utente.
- **E2E:** due offerte → confronto → «Prepara risposta» (AI finta) → copia.
