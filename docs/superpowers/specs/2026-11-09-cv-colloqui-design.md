# CV e colloqui — Specifica di design

Miglioramento di CV (6.7), candidatura (8.1) e preparazione al colloquio (8.5) di
`2026-11-08-searchjob-design.md`, da integrare dopo lo sviluppo iniziale. Nasce dalla ricerca
del 2026-11-09.

## 1. Obiettivo

CV più naturali e verificabili, controlli di qualità senza token, clausola privacy gestita bene,
CV in inglese fedele all'originale, preparazione ai colloqui basata su storie riusabili.

## 2. Parole chiave senza forzature (`cv/keywords.py`)

Il mito dell'ATS che scarta in automatico è smentito; i CV riempiti di parole chiave suonano
generici.
- Il Redattore può aggiungere **al massimo 5 parole chiave** dell'annuncio (configurabile), e solo
  se corrispondono a competenze o esperienze presenti nel profilo (la verifica di fedeltà lo
  controlla già per i fatti; qui si aggiunge il conteggio).
- **Controllo di stile:** confronto locale tra CV base dell'utente e CV adattato (lunghezza media
  delle frasi, parole ripetute, percentuale di frasi riscritte). Oltre le soglie, avviso
  "Il CV adattato si allontana dal tuo stile" con il confronto affiancato. Nessun blocco.
- Ogni parola chiave aggiunta è evidenziata nell'anteprima.

## 3. Controlli di qualità senza AI (`cv/quality.py`, `cv/data/quality_rules.yaml`)

Regole deterministiche sul CV (base e adattato), con punteggio 0–100 e lista di suggerimenti:
- punti elenco senza numeri o risultati misurabili;
- parole di riempimento e cliché ("dinamico", "proattivo", "team player"…);
- frasi deboli ("mi occupavo di", "responsabile di") → suggerimento di verbo d'azione;
- punti elenco troppo lunghi; date incoerenti o sovrapposte; buchi superiori a 6 mesi non spiegati
  (solo informativo);
- email o telefono mancanti nel CV finale (controllo locale dopo la reinserzione dei dati reali).

Zero token. I suggerimenti sono informativi; l'utente può chiedere al Redattore di applicarli
(con verifica di fedeltà).

## 4. Clausola privacy facoltativa (`cv/privacy_clause.py`)

- Per legge non è necessaria per un CV inviato spontaneamente (art. 111-bis Codice Privacy) ma
  molti annunci la chiedono.
- Impostazione: "Aggiungi la clausola privacy" — **Automatica** (default: solo se l'annuncio la
  chiede), **Sempre**, **Mai**.
- Riconoscimento locale nell'annuncio di "autorizzazione al trattamento", "Reg. UE 2016/679",
  "GDPR", "D.Lgs. 196/2003".
- Testo aggiornato in `cv/templates/privacy_clause.it.md`:
  "Autorizzo il trattamento dei dati personali contenuti nel mio curriculum vitae ai sensi del
  Regolamento UE 2016/679 (GDPR) e del D.Lgs. 196/2003, come modificato dal D.Lgs. 101/2018."
  Versione inglese per i CV in inglese.

## 5. CV in inglese (`cv/translate.py`)

- Pulsante "Versione inglese" sul CV base e sui CV adattati; anche automatico quando l'annuncio è
  in inglese (rilevamento lingua locale).
- Il Redattore traduce il testo **pseudonimizzato**; formato e struttura invariati.
- **Verifica di fedeltà sul testo tradotto:** il Revisore confronta fatti, date, titoli, numeri e
  competenze tra originale e traduzione; ogni differenza blocca il file finale ("Serve intervento").
- Titoli di studio e qualifiche italiane: si mantiene il nome originale con una traduzione tra
  parentesi (es. "Diploma di perito industriale (technical high school diploma)"); glossario in
  `roles/redattore_cv/skills/traduzione.md`.
- Cache sull'hash del CV di partenza: una traduzione si paga una volta sola.

## 6. Archivio di storie STAR (`applications/stories.py`)

- Nel Profilo, sezione "Storie": 5–10 esperienze in formato **Situazione, Compito, Azione,
  Risultato, Riflessione**, ognuna con le competenze che dimostra.
- **Creazione guidata:** il Coach colloquio propone le storie a partire dalle esperienze del
  profilo e fa domande per completarle; l'utente conferma ogni storia. Nessun fatto inventato:
  i campi non confermati restano vuoti.
- **Uso:** la preparazione al colloquio associa le domande probabili alle storie più adatte;
  la simulazione in chat le suggerisce; la Banca risposte può citarle.
- **Dopo il colloquio:** scheda di riflessione (domande ricevute, cosa è andato bene, cosa
  migliorare, storie usate). Le domande nuove entrano nella Banca risposte come bozze.
- Le storie fanno parte del profilo: nessun campo obbligatorio, passano da `pseudonymize()`.

## 7. Componenti

| File | Responsabilità |
|---|---|
| `cv/keywords.py` | tetto parole chiave, evidenziazione, controllo di stile |
| `cv/quality.py` + `cv/data/quality_rules.yaml` | controlli di qualità senza AI |
| `cv/privacy_clause.py` + `cv/templates/privacy_clause.*.md` | clausola facoltativa |
| `cv/translate.py` | CV in inglese con verifica di fedeltà |
| `applications/stories.py` | storie STAR e scheda post colloquio |

Ruoli: `redattore_cv` (tetto parole chiave, skill `traduzione.md`), `revisore` (confronto
originale/traduzione), `coach_colloquio` (skill `storie.md`). Prima di scrivere le skill
controllare `docs/riuso/2026-11-08-progetti-open-source.md` (career-ops: storie STAR,
preparazione colloquio).

Nuovi dati: `Story` (profilo, titolo, S/C/A/R/Riflessione, competenze, confermata) e
`InterviewDebrief` (candidatura, domande, note, storie usate). Impostazioni: tetto parole chiave
(5), soglie di stile, clausola privacy (Automatica/Sempre/Mai).

## 8. Errori e casi limite

| Caso | Comportamento |
|---|---|
| Profilo senza esperienze | nessuna storia proposta; spiegazione |
| Annuncio senza parole chiave riconoscibili | nessuna aggiunta |
| Traduzione con differenze di fatti | "Serve intervento", file non generato |
| Clausola chiesta in una lingua non gestita | si usa la versione italiana |
| Impostazioni vuote | predefiniti |

## 9. Test

Dati finti, provider finti, nessun token.
- Parole chiave: tetto rispettato, parola non presente nel profilo rifiutata, avviso di stile.
- Qualità: un caso per ogni regola, date sovrapposte, CV vuoto.
- Clausola: le tre modalità, riconoscimento nell'annuncio, versione inglese.
- Traduzione: differenza di data o numero bloccata, titolo italiano con traduzione tra parentesi,
  cache sull'hash.
- Storie: creazione con campi non confermati vuoti, associazione domanda → storia, scheda post
  colloquio che crea bozze nella Banca risposte.
- E2E: anteprima CV con parole chiave evidenziate e punteggio qualità; sezione Storie.
