# Fase 6 — Contatti e Appunti: piano di implementazione

**Stato:** eseguito. Unito a `main` il 09/11/2026 (ultimo commit della fase: `c45f80c`, gli 8 problemi minori rinviati); retrospettiva in `docs/ottimizzazione/fase-6.md`, prove a mano in `docs/prove/fase-6.md`. Le caselle qui sotto non sono state spuntate a posteriori: fa fede questa riga (inventario del 02/12/2026, punto 9).

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Una rubrica unica dei contatti (annunci, aziende, risposte, inseriti a mano) con storico,
promemoria e blocco «Non contattare». Accanto, un bloc note per profilo con salvataggio automatico,
cronologia giornaliera e collegamenti ad annunci, candidature e contatti.

**Architecture:** Due moduli nuovi, `backend/searchjob/contacts/` e `backend/searchjob/notes/`, con
interfaccia pubblica in `service.py`.
- `JobContact` e `CompanyContact` restano dove sono (li usano l'outreach e i suggerimenti di
  candidatura) e **alimentano** `Contact` tramite `contacts.service`: i contatti vivono in un solo posto.
- Gli appunti non vanno mai all'AI.
- Si fanno prima i Contatti, perché gli Appunti si collegano anche ai contatti.

**Tech Stack:** FastAPI, SQLModel/Alembic, `phonenumbers` (già presente), `run_role` (Copywriter), React,
TanStack Query/Router e shadcn (`sheet`, `dialog`, `table`). Per l'editor: TipTap (`@tiptap/react`,
`@tiptap/starter-kit`, `@tiptap/extension-task-list`, `@tiptap/extension-task-item`, `tiptap-markdown`,
licenza MIT). Prima va controllata la mappa `docs/riuso/2026-11-08-progetti-open-source.md`.

**Spec:**
- `docs/superpowers/specs/2026-11-09-contatti-design.md` (CT)
- `docs/superpowers/specs/2026-11-09-appunti-design.md` (AP)

Mockup: l'artefatto «Anteprima UI» indicato in cima a `2026-11-08-searchjob-design.md`. La grafica
segue `docs/design/guida-stile.md`, compresa l'ombra dei pannelli sovrapposti per gli Appunti.

## Global Constraints
- Tutto ciò che l'utente vede è in italiano; gli identificatori nel codice sono in inglese.
- Nessun campo è obbligatorio, tranne «almeno uno tra `email` e `phone`» per un contatto (CT §4).
  Un valore vuoto non rompe nulla.
- Dati di terzi solo in locale. Al Copywriter non vanno mai nome, email o telefono del contatto: solo
  azienda, ruolo e annuncio, tutto passando da `run_role` (pseudonimizzazione) e con la verifica di
  fedeltà sul testo prodotto.
- Gli appunti non entrano mai in un payload AI (AP §6).
- Il link LinkedIn di un contatto non viene mai letto in automatico (CT §8).
- I test non consumano token: si usano i provider finti in `backend/tests/fakes/` e solo dati finti.
- «Oggi», le scadenze e i giorni della cronologia si calcolano in `Europe/Rome` (regola 57).
- Ogni dato appartiene a un profilo (`profile_id` con FK a cascata); ogni route usa `get_owned_profile`.
- Migrazioni con `scripts/mig.sh`: `server_default` sulle colonne NOT NULL e vincoli con nome.
- I test che condividono il DB puliscono le proprie tabelle nella fixture (regola 37).
- Il backup cifrato copre già tutto `data/`: niente lavoro in più (AP §6).

## Review Focus
1. **Contatto con il solo telefono, senza nome né azienda:** si salva e compare con il numero come
   titolo (T1, T7).
2. **Contatti e appunti di un altro utente:** ogni route risponde 404 (T5, T9).
3. **Due schede del browser sullo stesso foglio:** la seconda riceve 409, nessun testo perso (T9, T11).
4. **Destinazione cancellata** (annuncio scartato, contatto scaduto o cancellato): il collegamento
   sparisce e il testo del foglio resta (T3, T10).
5. **Promemoria «oggi» alle 23:30 UTC,** che in Italia è già domani: compare nel giorno italiano
   giusto (T6).

## Rulings già prese (vanno nel registro come `Ruling:`)
- `Contact` ha un `profile_id`, anche se CT §4 non lo elenca, perché tutti i dati sono per profilo.
- Contatti delle aziende: niente scadenza, perché CT §3 la prevede solo per quelli degli annunci.
- La scadenza si toglie **in modo pigro**. La pulizia giornaliera, quando trova un contatto collegato
  a un annuncio con candidatura (o con evento «email_ricevuta»), toglie la scadenza invece di
  cancellarlo. I filtri calcolano «Candidato» dai collegamenti, quindi non serve agganciare ogni punto
  in cui nasce una candidatura.
- Dentro un annuncio: un referente (`person`) più una sola email o un solo telefono formano un unico
  contatto. Altrimenti ogni email e ogni telefono è un contatto a sé. Un nome da solo e i link ai
  form non sono contatti.
- Collegamenti degli appunti senza FK, perché la destinazione può essere di tre tipi. Quelli orfani
  si scartano in lettura e la pulizia giornaliera li cancella.
- Stato di un collegamento:
  - «ok» se lo `snippet` è ancora nel foglio;
  - «modificato» se `difflib.SequenceMatcher` tra lo snippet e il testo vicino all'`anchor` dà ≥ 0,5;
  - altrimenti «rimosso».

---

## Milestone A — Contatti: dati e alimentazione (Task 1–4, una PR)

### Task 1: Modelli, deduplica e unione
**Files:**
- Create: `contacts/__init__.py`, `contacts/models.py`, `contacts/service.py`, migrazione `0055_contatti`
- Test: `tests/contacts/test_service.py`

**Interfaces:**
- Modelli (CT §4):
  - `Contact`: `profile_id`, `name`, `role`, `company_name`, `company_id` (FK SET NULL), `email`
    (minuscolo), `phone` (E.164), `linkedin_url`, `notes`, `status`
    (`normal|do_not_contact`, default `normal`), `email_bounced: bool = False`, `expires_at`,
    `created_at`, `updated_at`;
  - `ContactLink`: `contact_id` (cascata), `job_id` / `application_id` / `company_id`, tutti
    facoltativi e a cascata, `origin` (`annuncio|sito_aziendale|risposta_email|manuale`),
    `source_url`, `found_at`;
  - `ContactEvent`: `contact_id`, `kind`
    (`email_inviata|email_ricevuta|chiamata|colloquio|nota`), `at`, `summary`, `application_id`,
    `message_ref`;
  - `ContactReminder`: `contact_id`, `due_at`, `text`, `done = False`.
- `normalize_phone(value: str) -> str | None`: `phonenumbers` con regione IT, formato E.164.
- `upsert_contact(session, profile_id, data: ContactIn, link: LinkIn | None) -> Contact`:
  - stessa email (minuscola) o stesso telefono normalizzato nello stesso profilo → stesso contatto;
  - i campi vuoti si riempiono, quelli pieni non si sovrascrivono, ogni link conserva origine e data;
  - `ValueError` se mancano sia email sia telefono.
- `merge_proposals(session, profile_id) -> list[tuple[Contact, Contact]]`: stesso nome e azienda
  normalizzati, email o telefono diversi.
- `merge(session, keep, drop) -> Contact`: sposta link, eventi e promemoria; mai automatica.
- `title(contact) -> str`: il primo non vuoto tra nome, email, telefono.

- [ ] Test:
  - deduplica per email («Hr@X.it» = «hr@x.it») e per telefono («333 123 4567» = «+393331234567»);
  - nessuna deduplica tra profili diversi;
  - campi uniti senza sovrascrivere;
  - proposta di unione per nome + azienda, e nessuna unione automatica;
  - `merge` sposta link ed eventi;
  - contatto con il solo telefono e `title` = numero;
  - senza email né telefono → `ValueError`.

### Task 2: Alimentazione da annunci, aziende, risposte e invii
**Files:**
- Modify:
  - `jobs/search.py:148` (dopo `save_contacts`);
  - `jobs/manual.py` (`import_manual`, dopo il salvataggio);
  - `companies/service.py:19` (dopo il salvataggio di `CompanyContact`);
  - `mail/replies.py` (ramo con candidatura abbinata);
  - `companies/outreach.py` (invio riuscito, rimbalzo, «non contattare»).
- Create: `contacts/ingest.py`
- Test: `tests/contacts/test_ingest.py`

**Interfaces:**
- `ingest_job(session, job, found: list[JobContact]) -> list[Contact]`: regola di raggruppamento
  descritta nelle rulings; `expires_at = found_at + 90 giorni`; origine `annuncio`.
- `ingest_company(session, company, found) -> list[Contact]`: senza scadenza; `company_id` e
  `company_name` dal record dell'azienda.
- `record_reply(session, profile, app, sender: str, subject: str, at: datetime) -> Contact`: crea o
  aggiorna il contatto, toglie la scadenza, aggiunge l'evento `email_ricevuta` con `application_id`.
- `record_sent(session, profile_id, email, summary, application_id=None)`: evento `email_inviata`,
  chiamato dall'outreach dopo l'invio.
- `mark_bounced(session, profile_id, email)` e `mark_do_not_contact(session, profile_id, email)`:
  chiamate da `outreach.handle_reply`.

- [ ] Test:
  - annuncio con «Referente: Mario Finto, hr@ditta-finta.it» → un solo contatto con nome ed email,
    scadenza a +90 giorni;
  - annuncio con due email → due contatti;
  - azienda → contatto senza scadenza;
  - risposta IMAP abbinata → evento ed eliminazione della scadenza;
  - invio spontaneo → evento `email_inviata`;
  - rimbalzo → `email_bounced`;
  - «non contattare» → `status = do_not_contact`;
  - il payload del provider finto in una valutazione non contiene i contatti.

### Task 3: Conservazione e pulizia giornaliera
**Files:**
- Create: `contacts/cleanup.py`
- Modify: `jobs/learning.py:84` (accanto a `forget_contacts`), registrazione del compito periodico
  (come `poll_outreach` in `companies/outreach.py`)
- Test: `tests/contacts/test_cleanup.py`

**Interfaces:**
- `forget_job(session, job_id)`: cancella i contatti con scadenza collegati **solo** a quell'annuncio.
- `cleanup(session, now) -> int`:
  - contatti scaduti cancellati, insieme a link, eventi e promemoria;
  - se invece il contatto ha un annuncio con candidatura o un evento `email_ricevuta`, si toglie la
    scadenza;
  - gira al massimo una volta al giorno, come `poll_replies`.

- [ ] Test:
  - 89 giorni → resta, 91 → cancellato;
  - scarto dell'annuncio → cancellato subito;
  - annuncio con candidatura → scadenza tolta e contatto conservato;
  - contatto collegato anche a un'azienda → non cancellato da `forget_job`;
  - contatto inserito a mano → mai cancellato.

### Task 4: Blocco «Non contattare»
**Files:**
- Modify: `contacts/service.py`, `companies/outreach.py` (`_email` scarta gli indirizzi bloccati),
  `companies/exclusions.py`
- Test: `tests/contacts/test_block.py`

**Interfaces:**
- `set_status(session, profile, contact, status)`: con `do_not_contact` e `company_id`, chiama anche
  `companies.exclusions.block(..., "do_not_contact")`.
- `blocked_reason(session, profile_id, email=None, phone=None) -> str | None`: motivo per
  l'interfaccia, oppure None.

- [ ] Test:
  - blocco del contatto → anche l'azienda risulta bloccata e l'outreach la salta;
  - indirizzo bloccato senza azienda → `_email` non lo sceglie;
  - risposta «non contattare» via IMAP → contatto bloccato (con il test di T2).

---

## Milestone B — Contatti: API e pagina (Task 5–8, una PR)

### Task 5: API della rubrica
**Files:**
- Create: `api/routes/contacts.py` (modelli con prefisso `Contact…`, regola 53), registrazione in
  `api/main.py`
- Test: `tests/contacts/test_api.py`

**Interfaces:**
- `GET /profiles/{pid}/contacts?q=&filter=`, con `filter` tra
  `candidato|risposta|solo_annuncio|non_contattare|promemoria`. Restituisce `ContactRow`: titolo,
  ruolo, azienda, email, telefono, ultimo contatto (`max(ContactEvent.at)`), scadenza.
- `GET /contacts/{id}`: dettaglio con dati, link (titolo dell'annuncio o stato della candidatura),
  eventi, promemoria, origine di ogni dato e `blocked_reason`.
- `POST /profiles/{pid}/contacts` (manuale: senza scadenza; email non valida → 422 «Email non valida»);
  `PATCH /contacts/{id}`;
  `DELETE /contacts/{id}`.
- `GET /profiles/{pid}/contacts/merge-proposals` e `POST /contacts/merge {keep_id, drop_id}`.
- Dopo questo task: `scripts/client.sh`.

- [ ] Test:
  - ogni filtro con un contatto che deve comparire e uno che non deve;
  - ricerca libera su nome, azienda ed email;
  - profilo di un altro utente → 404;
  - PATCH con valori vuoti → 200;
  - PATCH che toglie sia email sia telefono → 422 con messaggio in italiano.

### Task 6: Scrivi email, Segna chiamata, promemoria in dashboard
**Files:**
- Create: `contacts/actions.py`, `roles/copywriter/skills/contatto.md`
- Modify: `api/routes/contacts.py`, `dashboard/service.py` (`_todo`)
- Test: `tests/contacts/test_actions.py`

**Interfaces:**
- `draft_email(session, profile, contact, motivo: str) -> str`:
  - `run_role("copywriter", {"compito": "email_contatto", "azienda", "ruolo", "annuncio", "motivo", "profilo"}, skills=["contatto"])`;
  - il saluto con il nome del contatto si aggiunge in locale, dopo la risposta;
  - `check_fidelity` sul testo; se fallisce, `ValueError`.
- `send_email(session, profile, contact, subject, body)`:
  - rifiuta con 409 e il motivo se `blocked_reason`;
  - invia con l'account del profilo, come `followup.send_followup`;
  - evento `email_inviata`.
- `log_call(session, contact, esito: str)`: evento `chiamata`.
- Promemoria: `POST/PATCH/DELETE /contacts/{id}/reminders`.
- `_todo` aggiunge `TodoItem(kind="promemoria", text=…, link="/contatti?c=<id>")` per i promemoria non
  fatti con scadenza entro la fine della giornata italiana.
- Route: `POST /contacts/{id}/draft`, `POST /contacts/{id}/email`, `POST /contacts/{id}/call`.

- [ ] Test:
  - il payload del provider finto non contiene nome, email né telefono del contatto, e la bozza
    inizia con «Gentile <nome>»;
  - contatto bloccato → 409 con il motivo e nessun invio (mailer finto);
  - email rimbalzata → invio permesso, con `email_bounced` nel dettaglio;
  - chiamata → evento;
  - promemoria alle 23:30 UTC del 9 novembre non è in «Da fare oggi» del 9 (in Italia è già il
    10) ma lo è in quello del 10;
  - promemoria fatto → sparisce.

### Task 7: Pagina «Contatti»
**Files:**
- Create: `frontend/src/routes/_layout/contatti.tsx` (`validateSearch` per `c` e `filter`),
  `components/Contacts/{ContactsTable,ContactFilters,AddContactDialog}.tsx`
- Modify: `components/Sidebar/AppSidebar.tsx`: voce «Contatti» subito dopo Candidature (CT §7: «tra
  Candidature e Risultati»; Aziende resta prima di Risultati)
- Test: `frontend/tests/contacts.spec.ts`

- [ ] Prima: leggi il mockup. Se la pagina Contatti non è disegnata, segui la guida di stile e annota
  la ruling.
- [ ] Dopo aver creato la route: `bunx vite build` una volta (regola 54).
- [ ] E2E:
  - voce nel menu → pagina;
  - «Aggiungi contatto» con il solo telefono → riga con il numero come titolo;
  - filtro «Non contattare» → mostra solo il contatto bloccato.

### Task 8: Scheda contatto e azioni rapide
**Files:**
- Create: `components/Contacts/{ContactSheet,WriteEmailDialog,CallDialog,Reminders,MergeProposals}.tsx`
- Test: `frontend/tests/contacts.spec.ts`

- [ ] Scheda (pannello laterale `sheet`):
  - dati modificabili e origine di ogni valore;
  - candidature e annunci collegati;
  - storico, promemoria, note;
  - «Copia» e link `tel:`;
  - con il blocco: «Scrivi email» disattivato con il motivo; con email rimbalzata: un avviso;
  - promemoria con le scelte rapide «Richiama il…» (data) e «Scrivi tra 2 settimane».
- [ ] I pulsanti che inviano hanno il blocco sincrono con `useRef` (regola 51).
- [ ] E2E:
  - apri la scheda;
  - «Scrivi email» → «Bozza» (provider finto lato server) → «Invia»: la richiesta parte una volta
    sola e compare l'evento;
  - «Segna chiamata» con esito → evento nello storico;
  - promemoria per oggi → compare nella Dashboard.

---

## Milestone C — Appunti: dati e API (Task 9–10, una PR)

### Task 9: Foglio, versione, cronologia
**Files:**
- Create: `notes/__init__.py`, `notes/models.py`, `notes/service.py`, `notes/api.py`, migrazione
  `0056_appunti`
- Test: `tests/notes/test_service.py`, `tests/notes/test_api.py`

**Interfaces:**
- Modelli (AP §3): `Note` (`profile_id` unico, `content = ""`, `version = 0`, `updated_at`),
  `NoteVersion` (`note_id`, `day: date`, `content`; vincolo unico `(note_id, day)`).
- `save(session, profile_id, content, version, now) -> Note`:
  - versione vecchia → `VersionConflict(current: Note)`;
  - al primo salvataggio di un nuovo giorno italiano, il contenuto precedente (se non vuoto) va in
    `NoteVersion` con il giorno del vecchio `updated_at`;
  - `version += 1`.
- `versions(session, note) -> list[NoteVersion]` (ultimi 30 giorni);
  `prune(session, now)` cancella le versioni più vecchie di 30 giorni.
- `restore(session, note, day, now) -> Note`: prima salva il contenuto attuale come versione di oggi,
  poi sostituisce.
- API:
  - `GET /notes/{pid}`, che crea il foglio vuoto se manca;
  - `PUT /notes/{pid} {content, version}` → 200, oppure 409 con `{"detail", "current": {content, version}}`;
  - `GET /notes/{pid}/versions`;
  - `POST /notes/{pid}/versions/{day}/restore`.

- [ ] Test:
  - salvataggio e incremento della versione;
  - 409 con il contenuto attuale, che resta intatto;
  - una versione al giorno (due salvataggi nello stesso giorno → una sola);
  - foglio vuoto → nessuna versione;
  - pulizia oltre i 30 giorni;
  - il ripristino salva prima la versione attuale;
  - il cambio di giorno è in ora italiana (23:30 UTC);
  - profilo altrui → 404;
  - nessuna chiamata AI: `run_role` finto mai invocato.

### Task 10: Collegamenti
**Files:**
- Modify: `notes/models.py` (`NoteLink`), `notes/service.py`, `notes/api.py`, migrazione nella stessa
  `0056`
- Test: `tests/notes/test_links.py`

**Interfaces:**
- `NoteLink`: `note_id`, `target_kind` (`job|application|contact`), `target_id`, `snippet`, `anchor`,
  `created_at`.
- `link(session, note, kind, target_id, snippet, anchor) -> NoteLink`: verifica che la destinazione
  esista nello stesso profilo, altrimenti 404.
- `links_for(session, profile_id, kind, target_id) -> list[LinkView]`: `status` ok, modificato o
  rimosso (vedi rulings); i collegamenti orfani si saltano.
- `drop_orphans(session) -> int`: questo task la aggiunge alla pulizia giornaliera di T3
  (`contacts/cleanup.py`), senza che `contacts` importi gli interni di `notes`: si usa
  `notes.service.drop_orphans`.
- `targets(session, profile_id, q) -> list[{kind, id, label}]`: annunci per titolo, candidature per
  titolo dell'annuncio, contatti per `title`; al massimo 20.
- API:
  - `POST /notes/{pid}/links`;
  - `GET /notes/{pid}/links?kind=&target_id=`;
  - `DELETE /notes/links/{id}`;
  - `GET /notes/{pid}/targets?q=`.

- [ ] Test:
  - collegamento a un contatto e lettura dalla parte del contatto;
  - testo modificato → «modificato»;
  - testo cancellato → «rimosso»;
  - contatto cancellato → collegamento sparito e foglio intatto;
  - annuncio scartato e contatto cancellato da `forget_job` → collegamento sparito;
  - destinazione di un altro profilo → 404;
  - ricerca delle destinazioni.

---

## Milestone D — Appunti: pannello (Task 11–12, una PR)

### Task 11: Pulsante, pannello, editor e salvataggio automatico
**Files:**
- Create: `components/Notes/{NotesButton,NotesPanel,NotesEditor,useNoteSync}.ts(x)`
- Modify: `routes/_layout.tsx` (icona con `aria-label="Appunti"` nell'intestazione accanto a `Bell`,
  pannello montato nel layout così resta aperto cambiando pagina; si chiude con lo stesso pulsante o ✕)
- Test: `frontend/tests/notes.spec.ts`

**Interfaces:**
- Editor TipTap: solo grassetto ed elenchi di controllo, serializzati in Markdown ridotto con
  `tiptap-markdown` (`**…**`, `- [ ]`, `- [x]`). Le altre estensioni di StarterKit sono spente.
- `useNoteSync(profileId)`:
  - `PUT` dopo 1 secondo di pausa e alla chiusura del pannello;
  - stato «Salvato», «Salvataggio…» oppure «Non salvato: nuovo tentativo»;
  - se il backend non risponde, la bozza resta in `localStorage` (`searchjob.notes.<pid>`, in
    try/catch) con un nuovo tentativo ogni 10 s e all'evento `online`;
  - con il 409 ricarica `current` e mostra il riquadro «Testo non salvato» con «Copia».

- [ ] E2E:
  - l'icona apre il pannello, che resta aperto passando da Annunci a Candidature;
  - si scrive, si aspetta «Salvato» e si ricarica: il testo c'è;
  - si spunta un elemento della lista e si ricarica: resta spuntato;
  - si apre una seconda scheda e si salva da entrambe: compare «Testo non salvato»;
  - con la rete bloccata (`page.route` che interrompe `/notes`) compare «Non salvato: nuovo
    tentativo»; sbloccando, si salva.

### Task 12: «Collega a…», «Dagli appunti» e «Cronologia»
**Files:**
- Create: `components/Notes/{LinkDialog,FromNotes,History}.tsx`
- Modify: `components/Jobs/JobCard.tsx` (dettaglio), `components/Applications/ApplicationDetail.tsx`,
  `components/Contacts/ContactSheet.tsx` (riquadro `FromNotes`)
- Test: `frontend/tests/notes.spec.ts`

- [ ] «Collega a…» si attiva con del testo selezionato e cerca su `/targets`.
- [ ] I pezzi collegati con stato «ok» sono evidenziati nel foglio con una decorazione, senza cambiare
  il contenuto.
- [ ] Riquadro `FromNotes`:
  - testo e link «Apri negli appunti»;
  - etichetta «modificato negli appunti» oppure «rimosso dagli appunti», con «Elimina collegamento».
- [ ] «Cronologia»: elenco dei giorni, anteprima e «Ripristina» con conferma.
- [ ] E2E: si seleziona del testo, «Collega a…» un contatto, poi si apre la scheda del contatto →
  riquadro «Dagli appunti»; si ripristina una versione dalla cronologia.

---

## Milestone E — Chiusura (Task 13, PR finale)

### Task 13: Documentazione, prova reale, revisione finale
- [ ] `docs/avvio.md`, nuove sezioni «Contatti» e «Appunti»: cosa entra nella rubrica, la scadenza dei
  90 giorni, il blocco, la privacy degli appunti.
- [ ] `roles/assistente/skills/guida.md`: dove si trovano le due funzioni.
- [ ] Prova reale via API sul server avviato:
  - importazione manuale di un annuncio con email → contatto creato;
  - appunto collegato al contatto;
  - promemoria per oggi in dashboard.
  Risultati in `docs/prove/fase-6.md`.
- [ ] Retrospettiva in `docs/ottimizzazione/fase-6.md`; ogni errore nuovo va in `errori.md` con la
  sua regola.
- [ ] Revisione finale: un revisore indipendente sul pacchetto della fase, diviso per modulo se il
  diff supera circa 300 KB.
- [ ] `scripts/check.sh` completo, poi PR finale, unione a `main` e riallineamento del branch con
  fast-forward.
