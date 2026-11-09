# Candidature spontanee — Specifica di design

Nuova funzione da integrare dopo lo sviluppo iniziale. Si appoggia a
`2026-11-08-searchjob-design.md` (sezioni 6, 8, 10) e a `2026-11-09-fonti-intelligenti-design.md`
(contatti, reputazione, interruttori dei limiti).

## 1. Obiettivo

Raggiungere le aziende che **non hanno annunci aperti**: molte assunzioni in Italia, soprattutto
nelle PMI, passano da candidature spontanee. SearchJob trova le aziende del settore e della zona
dell'utente, ne cerca i contatti per le candidature, prepara una lettera personalizzata e la invia
(o la prepara per il contatto a mano), poi segue risposte e solleciti.

Criteri di successo:
- una ricerca propone aziende pertinenti per settore e distanza, già filtrate dalle esclusioni;
- nessuna lettera parte senza aver superato la verifica di fedeltà;
- nessuna azienda riceve più di un invio in 6 mesi; chi chiede di non essere contattato è bloccato
  per sempre;
- nessun token speso senza conferma (salvo interruttore spento).

## 2. Flusso

### 2.1 Trova aziende (pulsante, o automatico ogni 30 giorni se attivo)
1. **Settori** dai ruoli del profilo, via ESCO e mappa settore → tag OpenStreetMap / categorie
   Places (nessun token).
2. **Ricerca** entro il raggio in km (predefinito: quello delle preferenze):
   - OpenStreetMap tramite Overpass API (gratuita, senza chiave);
   - ricerca web "aziende <settore> <città>" (backend esistente);
   - Google Places, **solo se** la chiave è nella Cassaforte, entro la quota gratuita;
   - inserimento manuale (elenco incollato o siti).

   Esclusi: Pagine Gialle (termini) e Registro Imprese (a pagamento).
3. **Deduplica** (nome normalizzato, dominio, indirizzo).
4. **Esclusioni:** contattate negli ultimi 6 mesi, blacklist, già candidato a un loro annuncio,
   ex datori di lavoro (dal profilo), aziende bloccate.
5. **Contatti** con `contacts.py` della funzione Fonti: email per le candidature, referenti HR
   pubblicati, modulo di contatto, telefono.
6. **Conferma costo** e **reputazione** (voto 1–10, cache 30 giorni, "n.d." con meno di 5
   recensioni) con `reputation.py` della funzione Fonti.
7. Tabella (§ 3, scheda 1).

### 2.2 Preparazione e invio
- **Lettera:** modello di settore + 2–3 frasi specifiche ricavate dalla home e dalla pagina
  "Chi siamo" del sito aziendale (Copywriter). Senza sito: solo modello di settore.
- **CV:** adattato al settore (Redattore).
- **Verifica di fedeltà** (Revisore) obbligatoria; se fallisce → "Serve intervento".
- **Piè di pagina fisso:** "Se preferisce non essere ricontattata, basta rispondere a questa email."
- **Modalità per profilo:**
  - **B — approvazione a gruppi:** elenco con anteprima e modifica, "Invia selezionate";
  - **C — automatica:** invio dei selezionati con intervalli casuali.
- **Tetto giornaliero sempre attivo** (predefinito 15), in entrambe le modalità.
- **Canali:**
  - email via `mail` (SMTP del profilo);
  - modulo di contatto: l'Agente candidature (Playwright) lo compila dopo conferma; carica il CV
    se c'è un campo allegato, altrimenti un testo breve che chiede di ricevere il CV via email
    con l'indirizzo per le candidature; con CAPTCHA o campi non riconosciuti → contatto a mano;
  - solo telefono → contatto a mano.

### 2.3 Dopo l'invio
- La candidatura compare in **Candidature** con etichetta "Spontanea", stessi stati e stessa
  lettura risposte IMAP (8.5 dello spec principale).
- **Sollecito:** uno solo, proposto dopo 14 giorni senza risposta.
- **Ricontatto:** consentito dopo 6 mesi dall'ultimo invio senza risposta o con rifiuto.
- **Risposta "non contattare"** (riconosciuta via IMAP o segnata a mano) → blocco permanente.

## 3. Interfaccia

Nuova pagina **"Aziende"** nel menu, accanto ad Annunci e Candidature.

1. **Trova aziende:** pulsante e tabella con azienda, settore, distanza, voto (pulsante
   "Recensioni" con le ultime 50), tipo di contatto (email / modulo / solo telefono), casella.
   "Prepara selezionate" passa alla scheda 2.
2. **Da inviare:** lettere pronte con anteprima, modifica, stato della verifica; "Invia
   selezionate" (modalità B) o coda con prossimo invio previsto (modalità C); contatore del
   tetto giornaliero.
3. **Da contattare a mano:** telefono, indirizzo con link alla mappa, link al modulo, lettera
   da copiare o stampare; pulsante "Fatto" con esito (contattata / non interessata /
   da richiamare / non contattare).

**Impostazioni → Candidature spontanee:** modalità (B/C), tetto giornaliero (15), giorni del
sollecito (14), numero di solleciti (1), mesi prima del ricontatto (6), raggio in km, ricerca
automatica ogni 30 giorni (accesa/spenta). Nessun valore è obbligatorio: se vuoto vale il
predefinito.

## 4. Componenti

Nuovo modulo `backend/searchjob/companies/`; usa solo interfacce pubbliche degli altri moduli.

| File | Responsabilità |
|---|---|
| `sectors.py` | ruoli → settori → tag OSM / categorie Places (ESCO, senza AI) |
| `finders/osm.py` | Overpass API entro un raggio dal comune dell'utente |
| `finders/places.py` | Google Places con chiave; controllo quota |
| `finders/websearch.py` | query web sul backend di ricerca esistente |
| `finders/manual.py` | elenco incollato o siti |
| `dedup.py` | unione della stessa azienda da fonti diverse |
| `exclusions.py` | 6 mesi, blacklist, ex datori, già candidato, blocchi |
| `letter.py` | modello di settore + frasi dal sito (via Copywriter) |
| `outreach.py` | coda di invio, modalità B/C, tetto, intervalli casuali, consegna a `mail` o Agente form |
| `manual_queue.py` | elenco "Da contattare a mano" ed esiti |

Dipendenze: `jobs` (contatti, reputazione, `geo`), `cv` (Redattore, Revisore), `mail` (SMTP,
IMAP), `applications` (Agente form, stati, follow-up), `privacy`, `settings`.

Ruolo AI: skill `roles/copywriter/skills/spontanea.md`; modelli in
`roles/copywriter/templates/spontanea/<settore>.md`. Prima di scriverli controllare
`docs/riuso/2026-11-08-progetti-open-source.md` (prompt in italiano di career-ops).

## 5. Modello dati (SQLModel + migrazione Alembic)

- `Company`: `name`, `domain`, `address`, `municipality`, `lat`, `lon`, `sector`,
  `found_by` (osm / places / web / manual, lista), `size` (facoltativo).
- `CompanyContact`: stesso schema di `JobContact` (tipo, valore, origine, `source_url`,
  `found_at`).
- `Outreach`: `company_id`, `profile_id`, `channel` (email / form / manual), `letter`,
  `status`, `sent_at`, `followup_at`, `outcome`.
- `CompanyBlock`: `company_id`, `reason` (do_not_contact / blacklist), senza scadenza.
- `Application` (esistente): nuovo campo `kind` (job / spontaneous) e riferimento a `Outreach`.

## 6. Privacy e correttezza

- Il testo del profilo verso il provider cloud passa da `privacy.pseudonymize()`; il sito
  aziendale è pubblico ma passa comunque dalla stessa funzione.
- Si usano solo contatti pubblicati dall'azienda per candidature o come contatti generali.
- I dati dei referenti restano in locale e si cancellano quando l'azienda non è più seguita.
- Rispetto di `robots.txt` per i siti aziendali; valgono gli interruttori della funzione Fonti
  (§ 8 di quello spec).
- Sempre attivi, senza interruttore: tetto giornaliero, un invio per azienda ogni 6 mesi,
  blocco permanente "non contattare".

## 7. Errori

| Caso | Comportamento |
|---|---|
| Overpass / Places / ricerca web non disponibili | si continua con le altre fonti, avviso |
| Quota gratuita Places esaurita | Places sospeso fino al mese successivo, avviso, nessuna spesa |
| Email rimbalzata | contatto non valido; azienda in "Da contattare a mano" |
| SMTP rifiuta o limiti del provider email | coda in pausa, avviso, ripresa il giorno dopo |
| Verifica di fedeltà fallita | "Serve intervento", nessun invio |
| Azienda senza sito | lettera solo dal modello di settore |
| Modulo con CAPTCHA o campi ignoti | "Da contattare a mano" |
| Profilo senza ruoli o zona | all'avvio si chiedono un settore e un comune; nulla si rompe |

## 8. Test

Provider finti (`backend/tests/fakes/`), dati finti, nessun token.
- Risposte salvate di Overpass, Places e ricerca web; deduplica della stessa azienda da tre fonti.
- Esclusioni: 6 mesi, blacklist, ex datori, già candidato, blocco permanente.
- Lettera con e senza sito; verifica di fedeltà fallita.
- Coda: tetto giornaliero, intervalli casuali, pausa dopo errore SMTP, modalità B e C.
- Email rimbalzata; risposta "non contattare" riconosciuta via IMAP.
- Profilo e impostazioni vuoti.
- E2E: le tre schede, "Invia selezionate", "Fatto" con esito, etichetta "Spontanea" in
  Candidature.
- Prova manuale documentata con 3 aziende finte (indirizzi email di test) prima di abilitare
  la funzione.

## 9. Fuori ambito
- Pagine Gialle e Registro Imprese.
- Lettere scritte da zero per ogni azienda.
- Contatto via LinkedIn o social.
- Più di un sollecito per invio.
