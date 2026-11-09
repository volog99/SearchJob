# Obblighi del disoccupato (NASpI e ADI) — Specifica di design

Nuova funzione approvata il 2026-11-09. Si collega a SIISL e SFL (`2026-11-09-fonti-pubbliche-agenzie-design.md`,
promemoria in `applications/sfl.py`) e alla Dashboard («Da fare oggi»).

## 1. Obiettivo

Non perdere il sostegno per una scadenza dimenticata. SearchJob tiene il calendario degli obblighi di **NASpI** e
**ADI (Assegno di inclusione)**, ricorda le scadenze e conserva un **registro delle attività di ricerca** da mostrare
al Centro per l'impiego.

## 2. Regole (dati, non codice)

- **`jobs/data/obblighi.yaml`**: una voce per obbligo con questi campi:
  - `sostegno` (naspi|adi), `chiave`, `titolo`;
  - `da` (evento di partenza: domanda, inizio prestazione, rinnovo, convocazione);
  - `giorni` (termine), `dove` (CPI, SIISL, servizi sociali, INPS);
  - `fonte` (URL ufficiale INPS o Ministero del Lavoro) e `verificato_il`.
- **Fonti in conflitto.** Le fonti trovate non concordano. Per esempio sul Patto di attivazione digitale ADI
  alcune indicano 30 giorni, altre 60 per il patto individuale.
  - Il piano verifica ogni valore su circolari INPS e pagine di lavoro.gov.it.
  - Un valore non confermato entra con `incerto: true` e compare come «verifica con il CPI o il CAF».
- **Voci iniziali, da confermare nel piano:**
  - NASpI:
    - DID (vale la domanda NASpI);
    - attivazione su SIISL;
    - Patto di servizio personalizzato al CPI entro 15 giorni;
    - percorso GOL;
    - convocazioni del CPI.
  - ADI:
    - Patto di attivazione digitale (PAD) su SIISL;
    - Patto di inclusione con i servizi sociali;
    - Patto di servizio al CPI per i componenti attivabili;
    - incontri dopo il rinnovo;
    - convocazioni.
- **Senza codice nuovo:** le regole si aggiornano modificando il file.

## 3. Interfaccia

- **Pagina «Obblighi»** (voce di menu sotto Contatti), visibile solo se un sostegno è attivo nelle Preferenze.
  - **Sostegni attivi** (NASpI, ADI) con la data di partenza: domanda o inizio della prestazione.
  - **Calendario:** per ogni obbligo mostra scadenza calcolata, dove farlo, link ufficiale e stato (da fare,
    fatto il …, in ritardo). Si può segnare «fatto», con la data.
  - **«Aggiungi convocazione»:** data, ora, luogo (CPI, servizi sociali), nota. Diventa un promemoria e una
    voce del registro.
- **Promemoria** in «Da fare oggi» della Dashboard e nelle notifiche: 7 giorni prima, 1 giorno prima e il giorno
  stesso. È lo stesso schema del promemoria SFL, che passa a questa pagina.
- **Registro delle attività di ricerca:**
  - **contenuto:** elenco per data di candidature inviate, colloqui, corsi seguiti, convocazioni e obblighi
    svolti, presi da Candidature, Corsi e dalla pagina Obblighi;
  - **export:** PDF e CSV con intestazione (nome dalla scheda, periodo), da portare al CPI;
  - **filtri:** per periodo, con l'ultimo mese come predefinito.

## 4. Dati

- `Obligation`: `profile_id`, `sostegno`, `chiave`, `due_on`, `done_on`, `nota`.
- `Summons` (convocazione): `profile_id`, `at`, `dove`, `nota`, `done`.
- **Sostegni attivi e date di partenza** nelle Preferenze tra i campi `PRIVATE`: non vanno mai all'AI e restano
  in locale.
- **Migrazione.** Il promemoria SFL esistente resta compatibile e viene mostrato nella stessa pagina.

## 5. Privacy

- Sostegni, date e convocazioni sono dati sensibili. Restano in locale, non entrano mai nei payload AI e sono
  inclusi nel backup cifrato.
- L'export del registro avviene solo su richiesta dell'utente.

## 6. Casi limite

| Caso | Comportamento |
|---|---|
| Nessun sostegno attivo | Pagina nascosta dal menu, raggiungibile dalle Preferenze; registro sempre disponibile |
| Regola `incerto` | Scadenza mostrata con «stima: verifica con il CPI o il CAF» |
| Data di partenza mancante | Calendario vuoto con l'invito a inserirla |
| Obbligo segnato «fatto» per errore | Si può annullare |
| Fine del sostegno | «Sostegno terminato»: niente più promemoria, registro conservato |

## 7. Test

- **Calcolo delle scadenze** da YAML (15 giorni dal Patto e altri valori del file) e voce `incerto` con
  l'avviso.
- **Promemoria:** a 7 giorni, a 1 giorno e il giorno stesso, in ora italiana; nessun doppione.
- **Registro:** contiene candidature, colloqui, convocazioni e obblighi del periodo; export CSV e PDF con nome e
  periodo.
- **Privacy:** sostegni e date non compaiono in nessun payload del provider finto.
- **Proprietà:** il profilo di un altro utente dà 404.
- **E2E:** attivazione NASpI → calendario → «fatto» → registro esportato.

## Fonti consultate (da verificare su testi ufficiali nel piano)
- https://www.money.it/se-prendi-naspi-devi-passare-centro-impiego-quando-per-fare-cosa
- https://www.investireoggi.it/naspi-inps-bloccata-mancata-sottoscrizione-did-gol-o-gestione-separata/
- https://lavoro.gov.it/adi/siisl-e-patto-di-attivazione-digitale/siisl
- https://lavoro.gov.it/adi/percorsi-di-attivazione/obblighi-di-attivazione
- https://www.investireoggi.it/rinnovo-assegno-inclusione-servizi-sociali-e-siisl-i-120-giorni-che-valgono-il-sussidio/
