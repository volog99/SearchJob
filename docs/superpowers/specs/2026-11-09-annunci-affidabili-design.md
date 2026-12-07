# Annunci affidabili — Specifica di design

Miglioramento di punteggio e filtro anti-truffa (7.3–7.4 di `2026-11-08-searchjob-design.md`),
da integrare dopo lo sviluppo iniziale. Nasce dalla ricerca del 2026-11-09.
I punti marcati **(da verificare)** vanno confermati in implementazione.

## 1. Obiettivo

Mostrare meno annunci inutili o pericolosi e dare più informazioni economiche utili:
truffe recenti, annunci fantasma, requisiti bloccanti, trasparenza salariale, netto, CCNL e minimi.
Tutti i controlli di questa spec sono **deterministici e senza token**, salvo dove indicato.

## 2. Anti-truffa: nuove regole (`jobs/scam.py`, `jobs/data/scam_rules.yaml`)

Nuove segnalazioni "⚠ Possibile truffa":
- lavori "metti Mi Piace", recensioni o visualizzazioni pagate ("task scam");
- richieste di commissioni o depositi per "sbloccare i guadagni"; wallet o pagamenti in crypto;
- primo contatto via WhatsApp/Telegram da numero estero (prefisso diverso da +39);
- recruiter che usano marchi noti (es. Amazon, TikTok) con email o dominio non ufficiale;
- messaggi che si presentano come INPS, SIISL, ANPAL, Ministero del Lavoro da domini diversi da
  `inps.it`, `lavoro.gov.it` e loro sottodomini (anche nella lettura IMAP delle risposte).

Le regole stanno in YAML (parole chiave, pattern, domini ufficiali) per aggiornarle senza codice.
Ogni annuncio o email segnalati mostrano il link alla pagina di segnalazione della Polizia Postale
(commissariatodips.it).

## 3. Annunci fantasma (`jobs/staleness.py`)

- **Età:** annuncio pubblicato da oltre 45 giorni (configurabile) → etichetta "Probabilmente non
  più attivo", malus di punteggio (default −10).
- **Ripubblicazione:** stesso annuncio (chiave di deduplica esistente) ricomparso 3 o più volte in
  90 giorni → etichetta "Ripubblicato spesso", malus (default −5).
- Data assente → nessun malus.
- Le soglie stanno nelle impostazioni; l'analisi dei risultati (spec dedicata) aggiunge il gruppo
  "età dell'annuncio all'invio".

## 4. Requisiti bloccanti e origine dei motivi (`jobs/score.py`)

- Il Valutatore restituisce, oltre a motivi e lacune, i **requisiti obbligatori** dell'annuncio
  (patente, titolo di studio, abilitazione, permesso di lavoro, lingua con livello) marcati
  `obbligatorio: sì/no`. Nessuna chiamata in più: è un campo dell'output esistente.
- Un requisito obbligatorio **non soddisfatto** secondo la scheda personale limita il punteggio a
  massimo 50 (configurabile) e mostra "✗ Requisito mancante: …".
- Se il dato nel profilo manca (campo vuoto), il requisito diventa "? Da verificare", senza limite.
- Ogni motivo e lacuna indica l'**origine**: "dall'annuncio" (testo esplicito) o "stima".
  Le preferenze morbide non possono dare il massimo bonus su motivi solo stimati.
- Schema validato; un solo nuovo tentativo in caso di output non valido (regola esistente).

## 5. Trasparenza salariale (D.Lgs. 96/2026)

In vigore dal 07/06/2026 (recepisce la direttiva UE 2023/970).
- **Divieto di chiedere la retribuzione attuale** al candidato: se un form, un'email o una domanda
  di colloquio la chiede, il software lo segnala ("Richiesta non consentita dal D.Lgs. 96/2026")
  e propone una risposta cortese che indica invece la RAL desiderata (dalle preferenze, se
  presente). La Banca risposte non compila mai in automatico la retribuzione attuale.
- **Preparazione colloquio:** sezione "Parlare di stipendio" con domande sul range retributivo,
  che l'azienda deve fornire.
- **Annunci senza retribuzione:** etichetta informativa "Retribuzione non indicata"
  **(da verificare: se il decreto obbliga a indicarla nell'annuncio o solo prima del colloquio;
  la formulazione dell'etichetta segue la verifica)**.
- Il testo della norma usato dal software è in `jobs/data/legal_it.yaml` con data di verifica.

## 6. Stipendio, netto e CCNL (`jobs/salary.py`, `jobs/ccnl.py`)

### 6.1 RAL → netto mensile, offline
- IRPEF a scaglioni, contributi a carico del dipendente (circa 9,19%; ridotti per apprendistato),
  addizionali regionale e comunale ricavate dal comune ISTAT dell'annuncio, detrazioni da lavoro
  dipendente; 13 o 14 mensilità dal CCNL se noto, altrimenti 13.
- Tabelle in `jobs/data/fisco_<anno>.yaml` con fonte e data **(da verificare: regole 2026)**.
- Partita IVA: stima con regime forfettario (coefficiente per codice ATECO, aliquota 15% o 5%,
  contributi INPS gestione separata o artigiani/commercianti), mostrata come "stima indicativa".
  (Tolta il 07/12/2026: mai collegata a una schermata e nessuna tappa aperta la usa.)
- Mostrato accanto alla RAL: "≈ 1.540 € netti al mese (stima)". Senza RAL nessun calcolo.

### 6.2 CCNL e minimi
- Riconoscimento locale del CCNL citato nell'annuncio (nome e livello) contro un elenco con
  codice CNEL in `jobs/data/ccnl.yaml`.
- Etichette: "CCNL non indicato"; "CCNL non presente nell'archivio CNEL" (possibile contratto
  "pirata", segnalazione informativa, non di truffa).
- **Minimi:** tabella ricavata a mano dalle tabelle ministeriali del costo del lavoro per i settori
  principali (metalmeccanici, commercio, logistica, pulizie, turismo, call center), in
  `jobs/data/minimi.yaml` con fonte e data. Se la RAL dichiarata è sotto il minimo del livello:
  "⚠ Sotto i minimi contrattuali" (malus default −15).
- Settori non in tabella → nessun controllo.

## 7. Componenti

| File (`backend/searchjob/jobs/`) | Responsabilità |
|---|---|
| `scam.py` + `data/scam_rules.yaml` | nuove regole e domini ufficiali |
| `staleness.py` | età e ripubblicazioni |
| `score.py` | requisiti bloccanti, origine dei motivi, malus |
| `salary.py` + `data/fisco_<anno>.yaml` | netto offline |
| `ccnl.py` + `data/ccnl.yaml`, `data/minimi.yaml` | CCNL e minimi |
| `data/legal_it.yaml` | riferimenti normativi con data di verifica |

Altri moduli: `roles/valutatore*/` (campo requisiti obbligatori nello schema di output),
`applications` (segnalazione richiesta retribuzione attuale nei form e nelle email, sezione
stipendio nella preparazione colloquio), `mail` (controllo domini ufficiali nelle email lette).

## 8. Interfaccia

- Scheda annuncio: etichette (fantasma, ripubblicato, requisito mancante, CCNL, sotto i minimi,
  retribuzione non indicata), netto stimato, origine di ogni motivo.
- Impostazioni → Annunci: soglia di età, numero di ripubblicazioni, malus, limite per requisito
  mancante, bonus/malus attivabili singolarmente. Valori vuoti → predefiniti.

## 9. Errori e casi limite

| Caso | Comportamento |
|---|---|
| Data, RAL, comune o CCNL assenti | il controllo corrispondente non si applica |
| Profilo vuoto | requisiti "? Da verificare", nessun limite |
| Tabelle fiscali dell'anno mancanti | si usa l'ultimo anno disponibile con avviso "tabelle {anno}" |
| Output del Valutatore senza requisiti | punteggio come oggi |

## 10. Test

Dati finti, provider finti, nessun token.
- Anti-truffa: un caso positivo e uno negativo per ogni nuova regola; domini ufficiali e
  sottodomini; dominio simile ingannevole.
- Fantasma: soglia di età, 3 ripubblicazioni, data assente.
- Requisiti: mancante, soddisfatto, profilo vuoto, origine "stima".
- Trasparenza: domanda sulla retribuzione attuale in form ed email; Banca risposte non la compila.
- Netto: casi calcolati a mano per dipendente, apprendista, forfettario; comune senza addizionale.
- CCNL e minimi: riconosciuto, non indicato, non in archivio, sotto i minimi, settore non in tabella.
