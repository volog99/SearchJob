# Profilo a mano, gestione profili, bozza offerta, scartati — piano

Spec: `docs/superpowers/specs/2026-11-10-profilo-a-mano-e-gestione.md`.
Riuso: `docs/riuso/2026-11-10-profilo-a-mano.md`.
**Stato:** approvato ed eseguito (#99 annunci scartati e bozza offerta, #101 gestione profili, #102 profilo a mano).

## Vincoli
- **Sessione cloud parallela** (PR #92 «studio Crea CV», branch `ccr-c386e9c0-gq46gy`):
  - tocca `profiles/models.py`, `api/main.py`, `cv/*`, i file `*.gen.ts`, `AppSidebar.tsx` e `routeTree.gen.ts`;
  - aggiunge la migrazione `0082` e `PUT /profiles/{id}/sheet/{section}`;
  - per questo M2 (migrazione), M4 e M5 (scheda) partono **dopo che la #92 è in main**.
- **Migrazioni:** il numero è quello libero quando la si scrive (`scripts/mig.sh`), non uno fissato qui.
- **Prima di ogni merge:** `git fetch && git merge origin/main` nel branch, poi `scripts/client.sh` se le API sono
  cambiate (il client generato non si unisce a mano), poi `scripts/quick.sh`.
- **Correzioni in corso: non si ripetono.**
  - `fix/interfaccia-telefono` porta `ProfileSelect`, i nomi lunghi nel selettore e le aree tattili.
  - `fix/impostazioni-e-messaggi` porta le impostazioni che si salvano.
  - M3 parte da `ProfileSelect` **dopo** il merge di `fix/interfaccia-telefono`.
- **Regole di sempre:** TDD; dati e provider finti; E2E con `page.route`; `scripts/check.sh` una volta a fine
  milestone; revisione leggera del diff (sicurezza tra utenti, privacy); prova reale via API; a fine blocco
  `docs/ottimizzazione/<fase>.md` ed `errori.md`.

## Milestone e PR
Cinque milestone in tre PR: le milestone piccole vanno insieme, perché ogni PR costa circa 12k token di notifiche.

| PR | Milestone | Parte | Stima |
|---|---|---|---|
| A | M1 Scartati + M2 Bozza offerta | dopo la #92 (per la migrazione di M2) | 1 giornata |
| B | M3 Gestisci profili | dopo `fix/interfaccia-telefono` | 1 giornata |
| C | M4 Scheda: backend e Dati personali + M5 Moduli degli elenchi e documenti illeggibili | dopo la #92 | 2–2,5 giornate |

Se la #92 tarda, M1 può partire da sola, in una PR propria e senza migrazione.

---

### M1. Annunci scartati: «Annulla» e filtro «Scartati» (PR A)
**File:** `frontend/src/routes/_layout/annunci.tsx`, `frontend/src/components/Jobs/JobCard.tsx`, test in
`backend/tests/` (route dei job) e un nuovo `frontend/tests/annunci-scartati.spec.ts`.

1. **Test backend:**
   - scarto, poi `status=nuovo`: `Profile.learned` torna uguale a prima;
   - scarto, poi `status=salvato` («Annulla» da salvato);
   - due ripristini di fila sono idempotenti;
   - 404 con un annuncio di un altro utente.
2. **Test E2E** con le API simulate:
   - lo scarto mostra l'avviso «Annuncio scartato» con «Annulla», che manda lo stato precedente;
   - «Scartati (N)» mostra «Ripristina» e «Scartato: <motivo> · <quando>»;
   - con l'elenco vuoto compare `EmptyState`.
3. **Codice:**
   - `FILTERS.Scartati`; `shown` filtra lo stato solo fuori da «Scartati»;
   - `JobCard` riceve `discarded` e mostra solo «Ripristina»;
   - `toast()` di sonner con `action`, 8 s; lo stato precedente si legge prima della mutazione;
   - l'errore della mutazione resta in pagina (`meta: { errorToast: false }`, regola 95).

**Fatto quando:** i test sono verdi e «Annulla»/«Ripristina» riportano `learned` com'era, anche con il doppio clic.

### M2. Bozza della risposta a un'offerta, anche senza AI (PR A)
**File:**
- `backend/searchjob/offers/models.py`, `offers/service.py` (`EDITABLE`, esclusione da `origine`)
- `api/routes/offers.py` (`OfferIn.bozza`, max 5.000) e la migrazione `00NN_bozza_offerta`
- `frontend/src/components/Offers/Negotiate.tsx`, `routes/_layout/offerte.tsx` (passa `details`)
- un hook `useAutosave`, sullo schema di `Notes/useNoteSync.ts`

1. **Test backend:**
   - `PUT /applications/{id}/offer {bozza}` salva e rilegge; `""` diventa `null`; nessuna voce in `origine`;
   - 5.001 caratteri → 422; 404 con un altro utente;
   - il payload di `draft` non contiene la bozza (provider finto);
   - la migrazione regge up → down → up e `alembic check`.
2. **Codice backend:** `scripts/mig.sh 00NN bozza_offerta` (`bozza` Text nullable, `bozza_at`), campi nel modello,
   in `EDITABLE` e in `OfferIn`, poi `scripts/client.sh`.
3. **Test frontend** (unità ed E2E):
   - campo sempre visibile; senza connessioni AI c'è «Nessuna AI collegata…» e il pulsante AI è nascosto;
   - «Salvataggio…» e poi «Salvato»; riaprendo il pannello il testo c'è ancora;
   - «Scrivi con l'AI» chiede conferma se c'è già testo; «Copia» funziona.
4. **Codice frontend:** textarea con il valore iniziale `details.bozza`; `useAutosave` (1 s, alla chiusura invia ciò
   che è in attesa); `AiService.listConnections`; `useConfirm` prima di sostituire.

**Fatto quando:** la bozza sopravvive alla chiusura e al ricaricamento; senza AI si scrive, si copia e si invia;
la prova reale via API va a buon fine.

### M3. Finestra «Gestisci profili» (PR B)
**File:**
- `api/routes/profiles.py` e il nuovo `profiles/delete.py` (riepilogo, controlli, cancellazione di task e file)
- `frontend/src/components/Common/ProfileSelect.tsx` e `ProfileSwitcher.tsx`
- i nuovi `Common/ManageProfilesDialog.tsx` e `Common/DeleteProfileDialog.tsx`

1. **Test backend:**
   - `GET /profiles/{id}/delete-summary` conta annunci, candidature, documenti e contatti finti;
   - DELETE senza `confirm` o con il nome sbagliato → 422; unico profilo → 409; task `running` → 409;
   - i task `queued` del profilo e dei suoi documenti vengono rimossi;
   - si cancellano `data/files/<id>/` e `forms|screenshots/<app>/` (cartella temporanea, monkeypatch di
     `files.FILES_DIR`), mentre i file di un altro profilo restano;
   - 404 con un altro utente; nome doppio in POST o PATCH → 409, senza distinguere maiuscole;
   - mutazione del controllo «unico profilo» con `scripts/mutate.sh`.
2. **Codice backend:** i controlli prima del `session.delete`; i file si cancellano dopo il `commit()`, «best
   effort»; si aggiornano i test che oggi chiamano il DELETE senza `confirm`; poi `scripts/client.sh`.
3. **Test frontend:**
   - «Gestisci profili…» apre la finestra e il selettore resta sul profilo attivo;
   - creazione (il nuovo profilo diventa attivo); rinomina con Invio, annulla con Esc;
   - «Elimina per sempre» resta spento finché il nome non coincide;
   - eliminando il profilo attivo si passa al primo rimasto e compare «Profilo «X» eliminato»;
   - con l'ultimo profilo «Elimina» è spento, con la spiegazione;
   - un test di unità controlla che `window.prompt` non compaia in `src/`.
4. **Codice frontend:** Dialog con l'elenco e la rinomina in riga; AlertDialog con i conteggi (zeri nascosti) e il
   campo di conferma; `removeQueries` del profilo eliminato; un 404 sul secondo DELETE vale «già eliminato».

**Fatto quando:** crea, rinomina ed elimina funzionano; non restano file orfani; nessun `window.prompt`; la
revisione di sicurezza tra utenti è fatta.

### M4. Scheda a mano: backend, Dati personali, procedura guidata (PR C)
**File:**
- nuovi `profiles/manual.py` e `api/routes/sheet_items.py` (registrato in `api/main.py`)
- `profiles/sheet.py` (`Basics.manual_fields`)
- `api/routes/cv_studio.py`: la logica di `PUT …/sheet/{section}` va in `manual.py`, più `disponibilita`
- `profiles/models.py` (`ProfileCreate.full_name`), `routes/profiles.py`
- `profiles/completeness.py` (link `?modifica=`) e `documents/` (`needs_manual` nell'output)
- `Onboarding/Wizard.tsx`, `Profile/SheetDetails.tsx`, il nuovo `Profile/BasicsForm.tsx`,
  `routes/_layout/profilo.tsx` (parametro `modifica`)

1. **Test backend:**
   - `update_basics` scrive i campi e `manual_fields`; un campo svuotato esce dall'elenco;
   - `source` inviato dal client viene ignorato; email non valida → 422;
   - `disponibilita` via `PUT …/sheet/disponibilita`;
   - `full_name` nel POST → `basics.name`, e la completezza non chiede più «nome»;
   - `needs_manual` è vero solo con `MANUAL_MESSAGE`;
   - 404 con un altro utente; nessuna chiamata AI (`fake.calls` vuoto);
   - i test della #92 su `PUT …/sheet/{section}` restano verdi.
2. **Codice backend:** `manual.py` (spazi tolti, vuoto = `null`, limiti 200/2.000/30), le route, poi
   `scripts/client.sh`.
3. **Test frontend:**
   - «Modifica» dei Dati personali salva e mostra «inserito da te» accanto al campo;
   - «Usa "<nome del profilo>"» compare solo con il nome vuoto;
   - `/profilo?modifica=basics` apre il modulo; la procedura guidata invia `full_name`.
4. **Codice frontend:** `BasicsForm` (react-hook-form + zod), lo stesso modulo per Disponibilità, l'invio di
   `full_name` dalla procedura guidata.

**Fatto quando:** dopo la procedura guidata un utente nuovo non vede più «Mancano: nome»; Dati personali e
Disponibilità si modificano a mano.

### M5. Moduli delle sezioni a elenco e documenti illeggibili (PR C)
**File:**
- `api/routes/sheet_items.py` (POST `items`, PUT `items/{index}`, POST `items/{index}/remove`) e
  `profiles/manual.py`
- il nuovo `Profile/SectionItemForm.tsx` guidato da `Profile/sheetFields.ts` (struttura adattata da
  `Resume-Matcher/.../builder/forms/*`, con il commento in testa)
- `Profile/SheetDetails.tsx`, `Profile/Archive.tsx` e il nuovo `Profile/ManualEntryChooser.tsx`
- il mockup: un riquadro «Profilo → Aggiungi esperienza» nell'«Anteprima UI» (spec, sezione Mockup)

1. **Test backend** (parametrico sulle 7 sezioni):
   - aggiunta con `manual: true`; modifica con `before` giusto;
   - una voce da documento, modificata, perde `document_id` e resta dopo `delete_document(keep_data=False)`;
   - `before` diverso o indice fuori → 409 con il testo dello spec; voce vuota → 422;
   - rimozione; due rimozioni di fila → la seconda riceve 409;
   - sezione sconosciuta → 404; 404 con un altro utente;
   - mutazione del controllo `before` con `scripts/mutate.sh`.
2. **Codice backend:** le tre route e `add_item`/`update_item`/`remove_item` su `apply_patch` (la rimozione è una
   funzione nuova in `manual.py`), poi `scripts/client.sh`.
3. **Test frontend** (unità ed E2E):
   - «+ Aggiungi» di un'esperienza con due punti e «Lavoro qui ancora»;
   - modifica ed eliminazione di una voce (con conferma); con un 409 il messaggio compare e il modulo resta aperto;
   - patenti con caselle e CQC;
   - nell'Archivio «Inserisci i dati a mano» apre la scelta e poi il modulo giusto;
   - al telefono il modulo è a tutto schermo.
4. **Codice frontend:** `sheetFields.ts` (tipo, etichetta e limite per campo); `SectionItemForm` con
   `useFieldArray` per `highlights` e `keywords`; i pulsanti nei titoli delle sezioni; `ManualEntryChooser`; il
   consiglio su Tesseract in `<Technical>`.

**Fatto quando:** tutte le sezioni si aggiungono, modificano ed eliminano; da un documento illeggibile si arriva
al modulo in due clic; il mockup è aggiornato; `scripts/check.sh` è verde.

## Rischi
- **Conflitti con la #92** su `cv_studio.py` e sul client generato: merge di `origin/main` prima di iniziare M4 e
  prima del merge.
- **Scrittura contemporanea di `auto_accept`:** è coperta dal controllo `before` (409). Dati personali e
  Disponibilità uniscono i campi inviati a quelli presenti, senza sostituire la sezione.
- **Test esistenti sul DELETE dei profili senza `confirm`:** si aggiornano in M3, con il motivo scritto nella PR.
