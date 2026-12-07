# R10(b) — lista del critico (prima dell'esecutore, 07/12/2026)
Base: `main` dopo l'unione di `r10-aziende-cv` (#217). Fonti: piano §R10, spec ridisegno §2.6 e righe 143-145, F65,
prototipo `P.admin` (`index.src.html` 1740-1762), mockup `specs/2026-12-05-finestra-collaudo-mockup.html` (`.mon/.ml`), spec Monitor.
Va copiata in `docs/design/migliorie/R10b-lista.md`. Ogni voce: fatto = la prova indicata passa.

## 1. Monitor (`routes/monitor.tsx`, `components/Monitor/*`): il prototipo non ha la pagina, riferimento = righe `.mon/.ml` del mockup
- M1 Testata alta 40 px su `--s2` con bordo `--line`; «Monitor SearchJob» a 13-14 px peso 600; «Pausa» pulsante 32 px. Prova: unit sulle classi.
- M2 Filtri Tutto/AI/Fonti/Errori come barra unita (`--sh-seg`/`--sh-seg-on`, stessa di Candidature), `aria-pressed` invariato. Prova: E2E `monitor.spec.ts`.
- M3 Riga = griglia 44 px | testo | esito; ora in mono 12 px `--tx3`, altezza minima 32 px, righe figlie rientrate di 16 px, esito con icona e parola (già così), durata in mono. Prova: unit `EventRow`.
- M4 Solo nomi del prototipo (`--tx/--tx2/--tx3/--line/--s2`) o alias già in `tokens.css`; poi togliere le ridefinizioni `--foreground/--card/--success…` sotto `.collaudo` in `tema.css` se le righe del Collaudo restano identiche. Prova: unit `collaudo` sulle righe + screenshot.
- M5 Stato «Mi ricollego…» e «sessione scaduta» con riquadro avviso del progetto (R3, `components/Box` o avviso), non `bg-warning-soft` a mano. Prova: unit.
- M6 A 420×600 (misura della finestra) nessun testo tagliato senza `title`; profilo vuoto e nessun evento = frase vuota chiara. Prova: E2E a 420×600.

## 2. Collaudo (`routes/collaudo.tsx`, `components/Collaudo/*`): SOLO classi e token, nessun cambio di funzione
- C1 Raggi per ruolo (guida-stile): 7 px → 6, 14 px → 10, chip 999 px restano; celle della striscia 2 px restano (eccezione scritta). Prova: grep su `tema.css`.
- C2 Nessun testo sotto 12 px: 3 `font-size: 11px` → 12 (verificare a 560 px che la riga del difetto non vada a capo). Prova: E2E a 560×820 già esistente.
- C3 Badge esito/gravità con le misure R3 (22 px, raggio 4, icona + parola); pallino «cambiata» neutro resta. Prova: unit `collaudo-migliorie`.
- C4 Non riaprire: salto da tastiera alla voce successiva e filtro che apre tutti i 16 gruppi (`collaudo.md`).
- C5 Vista dal vivo (nota della progettazione): app avviata, **Ollama spento** durante la prova poi riacceso; la fa il critico finale con memoria > 1,5 GB, non l'esecutore.

## 3. Admin (`routes/_layout/admin.tsx`, `errori.tsx`, `components/Admin/*`, `AgentErrors/*`, `UserSettings/*`, `lib/pendingDelete.ts`)
- A1 `/admin` con linguette **Utenti** ed **Errori** (numeri in mono sulle linguette, `?tab=`), titolo «Admin», sottotitolo come il prototipo (N utenti · N errori aperti). Griglia 7fr/5fr: a destra le due note (Manutenzione → Impostazioni, «Più utenti» → Sicurezza).
- A2 **Trappola da evitare:** oggi `/admin` rinvia a `/` senza `multi_user`, ma `/errori` lo vedono tutti e due notifiche puntano lì (`dashboard/avvisi.py:92`, `actions/service.py:247` con `?azione=`). Regola: linguetta Utenti solo se `is_superuser && multi_user`; Errori sempre (le azioni sulle regole solo admin, come oggi). `/errori` rinvia a `/admin?tab=errori` **tenendo `azione`**. Prova: E2E utente unico, utente non admin, link della notifica.
- A3 Menu (`Sidebar/AppSidebar.tsx`): voce «Admin» al posto di «Utenti», visibile anche in utente unico all'amministratore; `Settings/SettingsSections.tsx:39` e `Dashboard/Errors.tsx:30` aggiornati. Prova: `menu.spec.ts`, `utente-unico.spec.ts`.
- A4 Tabella utenti come il prototipo: Nome (nome + email in `--tx3`, «· tu»), Ruolo a parole, Stato badge, Azioni 176 px «Modifica»/«Elimina»; `DataTable` del progetto. Prova: E2E `admin.spec.ts`.
- A5 **F65:** «Modifica» apre la riga sotto (non un dialog); ogni campo si salva quando si lascia (`PATCH /users/{id}`), riga «Ultima modifica alle HH:MM: <cosa> · Annulla» che rimanda i valori precedenti. La password NON è annullabile: dirlo nella riga. Email non valida o doppia (409) = messaggio sul campo, nulla salvato. «Le mie azioni» è per profilo: niente riga lì (scritto in migliorie). Prova: unit + E2E «Admin con Annulla» (richiesto dal piano).
- A6 «Aggiungi utente» come modulo in linea (Crea utente/Annulla) e «Elimina» con conferma in riga + Annulla di 8 s (`scheduleDelete`, riuso). Non posso togliere admin/attivo a me stesso (disabilitati). Prova: E2E.
- A7 Errori come `errRow`: badge livello 64 px, titolo, dettaglio, «ruolo · quando»; Aperti/Risolti/Tutti con numeri; «Proponi soluzione» → attesa con testo → textarea + Applica/Annulla; il `select` nativo del livello diventa il `Select` del progetto; «Sviluppo» resta dietro «Tecnico» (miglioria da scrivere). Prova: E2E.
- A8 `UserSettings/*`: solo grafica (kv, Box, campi R3), nessun flusso nuovo. `components/Pending/*` del piano non esiste: è `lib/pendingDelete.ts`.

## 4. Chiusura
- K1 Colori: unico residuo `Notes/NotesPanel.tsx:71` (`rgba` nell'ombra) → token `--sh3` o `--shadow-win`; `colori-base.txt` vuoto; `check.sh:33` senza `--conta`; `colori.test.ts` aggiornato. Prova: `node scripts/design/colori.mjs` esce 0.
- K2 Spec principale: testo delle sezioni 6-12 riscritto con le righe del §17 (E1-E26) e le decisioni dopo R0 (Da solo «invio diretto» 07/12, formato date per utente, Admin a linguette); §17 ridotto a un indice. Prova: nessuna riga del §17 senza sezione.
- K3 `docs/design/migliorie.md`: riunisce R1…R10 e `collaudo.md`, ordinato per pagina (regola 4 del capo).
- K4 Errori: `errori-ridisegno.md` + `errori-r10-azcv.md` con `py -3 -I scripts/riunisci_errori.py`. Attenzione: lo script prende TUTTI gli `errori-*.md` (anche pulizia, fonti…): prima `gh pr list` e lancio solo se nessuna PR aperta li tocca, altrimenti riunire a mano solo i due file.
- K5 Roadmap (riga 179-186: «Prossimo passo: R1» è vecchia), registro del piano (R5, R7, R7b, R8b, R9b, R9c, R9d, R10 ancora «—»), orari R10 con causa del ritardo, `docs/architettura.md` (Admin a linguette, `agency_enrollment`, `auto_apply`).
- K6 Retrospettiva `docs/ottimizzazione/ridisegno.md` con `token_audit.py`: token per tappa, giri di CI, ritardi.
- K7 Immagini a 1366×768 **scala 1** (R1 punto 9), tema scuro, `document.fonts.ready`: tutte le pagine + R9b, R9c, R9d rimaste; un solo giro di `scripts/design/scatti.mjs` con un backend e Vite. `pixelmatch` copiato (ISC, `third_party/pixelmatch/SOURCE.md`, `docs/riuso/2026-12-06-confronto-visivo.md`), script `scripts/design/confronta.mjs`: % pixel diversi per pagina contro la rotta del prototipo (Admin `#admin`; Collaudo contro il mockup; Monitor senza riferimento, solo prima/dopo) in `docs/prove/ridisegno/R10.md`. R1 punto 7 (preload Geist Mono) deciso con `misure.sh`.
- K8 Voto del critico ≥ 9 su grafica, profondità, comodità; `check.sh` completo in CI; prova reale del capo sulla sua copia.

## 5. Triage di «R10 — da chiudere» in `rifinitura.md` (dopo l'unione: righe di main e del branch insieme)
| Voce | Esito | Motivo / dove |
|---|---|---|
| 8 «Da solo» F20-F22 | già chiusa | `applications/auto_apply.py` (#212, invio diretto); riga ancora su main: toglierla |
| 9 F24 chiusura con l'email | già chiusa | `mail/replies.py::_confirm_outside` (#206) |
| 22/23 riga di main «restano: elenco a due colonne…» | già chiusa | `GET .../companies/overview` (`routes/companies.py:190`), `agency_enrollment` (#217) |
| 24 Contatti a due colonne | già chiusa | `Contacts/contactRows.ts:34` `SPLIT_FROM = 1360` (#209) |
| 25 grafica del Registro | già chiusa | `RegistroSection.tsx` con `Select`, «Modifiche», `LOG_DAYS` (#209) |
| R9b Cassaforte «Aperta dalle…» | già chiusa | `api/routes/vault.py:23` `unlocked_at` (#212) |
| R9d fuso orario F58 | già chiusa (limite) | dato solo da Himalayas: va nei limiti dello spec, non in rifinitura |
| Agenda con il blocco largo (sez. R9b) | già chiusa | `DashboardView.tsx:198` agenda a tutta larghezza |
| 22 «Candidatura spontanea» nella scheda azienda | fare ora (PR1) | pulsante che riusa `prepareOutreach` (`FindTab.tsx:86`); solo con `company_id`, non esclusa, con email; E2E senza email = nessun pulsante |
| R9d `domains.py` SHARED_HOSTING | fare ora (PR1) | aggiungere `wordpress.com`, `pythonanywhere.com` e simili dalla Public Suffix List (sezione privata, MPL-2.0, annotata); test |
| R9d `_http` userinfo in `sources_learn.py:47` | fare ora (PR1) | `urlsplit`: rifiutare `username/password` (`https://ditta.it@evil.com`); test. Sistemare anche la riga unita con `||` |
| R9b/R9c/R9d immagini | fare ora (PR2) | K7 |
| 23 mappe ATS per sistema e Zucchetti | rinviare | funzione nuova con prove reali per sistema (AGENTS.md: niente funzioni fuori percorso) |
| CSV LinkedIn F46 | rinviare | spec propria della pagina Contatti con ok del capo |
| R9c «Riprova adesso» / orario / «Riprova dopo» | rinviare | serve `source_id` in `run_search`, coda ed esito: backend nuovo |
| R9c Frequenza e Limite richieste per fonte | rinviare | campi nuovi in `Source.config`, scheduler e controlli |
| R9b F50 «Molto grande» come ridisposizione | rinviare | cambia barra laterale e liste di tutte le pagine; oggi zoom 1,15/1,3 dichiarato |
| R6 contatori sulle schede del CV | rinviare/verificare | nel prototipo non c'è il testo «Fedeltà ai fatti» (grep 0): chiuderla come non richiesta se il critico R6 conferma |
Le rinviate passano nella roadmap («Debiti noti») e la sezione «R10 — da chiudere» si svuota.

## 6. Divisione (file disgiunti, al massimo 2 PR)
- **PR1 codice (~170 min, 2 giri di CI):** sezioni 1-3 + le tre «fare ora» di codice. File: `routes/monitor.tsx`, `collaudo.tsx`, `_layout/admin.tsx`, `errori.tsx`, `components/{Monitor,Collaudo,Admin,AgentErrors,UserSettings}/*`, `Sidebar/AppSidebar.tsx`, `Settings/SettingsSections.tsx`, `Dashboard/Errors.tsx`, `Companies/*` (spontanea), `backend/.../jobs/domains.py`, `api/routes/sources_learn.py`, i loro test, `routeTree.gen.ts`.
- **PR2 chiusura (~130 min):** K1-K7. File: `Notes/NotesPanel.tsx`, `scripts/design/{colori-base.txt,confronta.mjs}`, `scripts/check.sh`, `frontend/tests/unit/colori.test.ts`, `third_party/pixelmatch/`, tutti i `docs/` (spec, roadmap, architettura, piano, migliorie, rifinitura, errori, prove, ottimizzazione). Parte in parallelo per i documenti; immagini, pixelmatch e voto finale dopo l'unione di PR1.
