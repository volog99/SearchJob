# Invio automatico avanzato delle candidature — spec (07/12/2026)

Stato: **bozza, da approvare dal capo** (le 4 scelte del §12). Richiesta del capo del 07/12/2026; decisioni tecniche di
Carlo dello stesso giorno. Riuso e prove: `docs/riuso/2026-12-07-ricerca-invio-automatico.md` (citata come «ricerca»).
Spec collegate: principale §8 (8.1–8.5), `2026-12-05-ridisegno-variante-f.md` §5.0 (F20, F21, F22, F56, E11).

## 1. Scopo
La catena intera, senza intervento del capo:
1. SearchJob trova le fonti da sé, oppure le aggiunge il capo;
2. analizza gli annunci;
3. esporta i risultati;
4. invia in automatico le candidature agli annunci migliori e più pertinenti.

Il capo vuole un invio «perfetto e a livello avanzato». In «Da solo» la candidatura parte subito, senza finestra per
annullare: questa decisione del 07/12 **sostituisce F22** (10 minuti di Annulla) per la modalità «Da solo». Il clic su
«Candidatura veloce» resta com'è (§8.1: anteprima e «Conferma»).
SearchJob compila qualunque modulo: schede, popup, percorsi a più pagine, iframe. Impara ogni sito una volta sola e lo
reimpara solo quando cambiano la grafica o la disposizione delle scritte.

**Principio (Carlo, 07/12).** Un flusso deterministico, con l'LLM solo dove serve giudizio. Niente agente libero che
«clicca ovunque»: i prodotti commerciali falliscono proprio lì (ricerca §2 e «Consiglio»). Si costruisce sopra il codice
che c'è (`applications/forms/`, `quick_apply`, `auto_apply` della PR #212, `followup`, `insights/experiments`). Nessuna
dipendenza nuova.

**Cosa non promette (onestà).** Nessuno strumento compila il 100% dei moduli: CAPTCHA, accesso con account e verifiche
via email passano al capo. Il vantaggio non sta nel volume: i dati dicono che vincono **meno candidature e migliori**
(Huntr Q1 2026: 9,25% di colloqui con 11–20 candidature, 2,58% oltre 100; ricerca §3).

## 2. Cosa esiste e cosa manca
Percorsi in `backend/searchjob/`; verificati con grep il 07/12/2026 su `main` (75966ad3) e sulla PR #212.

| Anello | Esiste | Manca |
|---|---|---|
| Fonti | `jobs/find_sources.py`, `jobs/site_survey.py`, `jobs/recipe_learn.py` (ricette di **lettura**), ruoli cacciatore, esploratore, estrattore | Nulla per questa spec |
| Analisi e punteggio | `jobs/score.py`, `affinity/`, `jobs/vote.py` (`min_score_for_vote`), `jobs/scam.py`, `jobs/freshness.py` | Priorità agli annunci freschi nella coda di invio |
| Esportazione | `jobs/export.py::export_jobs` (annunci, xlsx/csv) | Esportazione delle **candidature** con gli esiti |
| CV e lettera | `cv/tailor.py`, `applications/letter.py::write_letter` (con `check_fidelity`), varianti A/B in `insights/experiments.py` | Provenienza per frase; giudizio di qualità prima dell'invio |
| Risposte | `profiles/answers.py` (`find_answer`, `add_pending_question`, campo `origin`), `letter.py::answer_questions` (solo dalla banca) | Provenienza fino al campo del profilo; risposte aperte composte con la fedeltà |
| «Da solo» | Impostazioni `auto_apply`, `auto_apply_daily_cap=3`, `auto_apply_min_vote=8` (`settings/models.py`); PR #212: `applications/auto_apply.py::send_due` prepara con `quick_apply` e invia con `send.send_preview`, documenti d'identità mai | Cancello unico prima dell'invio; scelta del canale; ritmo per sito |
| Email | `quick_apply.py::deliver_email`, `mailer.py`, `accounts.pick_account` | Email al referente quando `JobContact` lo dà |
| Modulo web | `forms/run.py` (`run_form`, `open_and_fill`), `forms/agent.py::fill_form`, `forms/fields.py::plan_fill`, `forms/snapshot.py::read_fields` (`aria_snapshot(mode="ai")`, riferimenti `[ref=eN]`) | **Ricetta per sito** dei moduli, impronta e deriva, iframe e shadow DOM, combobox, date, file nascosti, popup |
| Esito | `agent.py::CONFIRMED` (regex sul testo nuovo dopo il clic), `mail/replies.py` (categoria `conferma`) | Tre segnali combinati; stato «inviata, non confermata» (F24) |
| CAPTCHA | `agent.py::_blocker` (reCAPTCHA, hCaptcha, testo) | Cloudflare Turnstile, «Just a moment»; passaggio al capo con la finestra visibile |
| Doppioni ed esclusioni | `jobs/dedup.py` (`canonical_key`, `simhash`), `companies/exclusions.py::excluded` (con attesa per le spontanee, `spont_recontact_months`) | Attesa per azienda anche sugli annunci, tra portali diversi |
| Annuncio vivo | `quick_apply.py::link_alive` | Nulla: entra nel cancello |
| Portali vietati | `jobs/limits.py::blocked_portals`, `catalog/portals.py` | Nulla (decisione B del 06/12: spenti di serie, con l'etichetta del rischio) |
| Esiti e solleciti | `mail/replies.py` (`classify_reply`, `match_application`, `poll_replies`), `applications/followup.py` | Esiti che regolano soglia e bersaglio; sollecito unico automatico in «Da solo» |
| Limiti di serie | `daily_apply_cap`, `min_apply_score` valgono `None` (F21) | Valori di serie (§6.3) |

La PR #212 è aperta: invia già in modo diretto (ultimo commit «“Da solo” invia direttamente»). Questa spec parte dopo la
sua unione e la estende; nessuna tappa riscrive `send_due`, gli si mette davanti il cancello.

## 3. Flusso completo
```
ricerca (manuale o pianificata) ─► punteggio e voto ─► esportazione degli annunci (se accesa)
        │
        ▼ dopo ogni ricerca, se «Da solo» è acceso (auto_apply.schedule)
coda di invio: voto ≥ minimo, non scartati, non già candidati, ordinati per freschezza e poi per voto
        │  tetto del giorno, ritmo per sito, tetto della spesa AI
        ▼
quick_apply: CV su misura + lettera (variante A/B) + risposte dalla banca ─► fedeltà con provenienza
        │
        ▼
CANCELLO (§6): vivo · truffa · esclusa · doppione/attesa azienda · identità · selezionatore severo
        │ no ─► «Serve intervento» con il motivo + notifica (nulla parte)
        ▼ sì
canale (§4.2): email al referente ──────────────► SMTP ─► esito
               altrimenti modulo web ─► ricetta del sito? 
                    ├ impronta stretta uguale ─► riesecuzione senza LLM
                    ├ impronta morbida ≥ soglia ─► riparazione locale del passo
                    └ altrimenti o passo fallito ─► reimpara il passo (LLM) ─► nuova versione
                    CAPTCHA / accesso / domanda senza risposta ─► passa al capo
        │
        ▼
esito a 3 segnali (§4.6) ─► «inviata» confermata, oppure «inviata, non confermata»
        │
        ▼
registro + notifica ─► lettura delle risposte (IMAP) ─► sollecito unico ─► apprendimento (§7)
```

## 4. Componenti e contratti
Ogni componente ha un'interfaccia piccola e tipizzata; gli altri moduli usano solo quella (regola «Estendibile per
costruzione»). Nomi in inglese nel codice; i nomi qui sotto sono proposte che il piano fissa.

### 4.1 Coda di invio (`applications/auto_apply.py`, esteso)
`send_due(session, profile) -> list[Application]` resta l'ingresso. Cambiano l'ordine (prima gli annunci pubblicati
nelle ultime 48 ore, poi il voto) e i limiti, letti da un solo punto: `limits_for(session) -> SendLimits`
(`min_vote`, `daily_cap`, `per_site_gap_min`, `company_wait_days`).

### 4.2 Canale (`applications/channel.py`, nuovo)
`choose_channel(posting, contacts: list[JobContact]) -> Channel`, con
`Channel = Literal["email_referente", "email_annuncio", "modulo", "a_mano"]`.
Ordine: email di una persona (referente o selezionatore, da `JobContact` o dall'annuncio) → indirizzo dell'annuncio →
modulo web dell'ATS → «a mano» (portale spento, accesso con account non salvato, Workday senza accesso; §12 scelta 3).
Le API ATS di invio (Greenhouse, Lever, Ashby, SmartRecruiters) chiedono la chiave **dell'azienda**: per un candidato
non esistono (ricerca §1). Il messaggio al referente resta breve (meno di 100 parole più la lettera allegata).

### 4.3 Ricetta del modulo (`applications/forms/recipe.py`, nuova tabella `FormRecipe`)
```python
class Locator(BaseModel):        # in ordine di preferenza
    by: Literal["role", "label", "text", "css"]
    value: str                   # ruolo+nome accessibile, etichetta, testo vicino o selettore CSS
class FieldRule(BaseModel):
    canonical: str               # nome, email, cv, lettera, disponibilita, domanda:<hash>…
    role: str; name: str; kind: str; required: bool
    options: list[str] = []
    locators: list[Locator]
    frame: list[str] = []        # percorso degli iframe (selettori), vuoto = pagina
class RecipeStep(BaseModel):
    fields: list[FieldRule]
    advance: Locator             # «Avanti» o «Invia»
    end_signal: str              # titolo o testo atteso del passo successivo
    fp_strict: str               # impronta stretta del passo
    fp_items: list[str]          # elementi per l'impronta morbida
class FormRecipe(SQLModel, table=True):
    ats: str                     # da jobs/sources/ats/detect.py::detect_ats, «generico» se assente
    host: str                    # vuoto = vale per tutto l'ATS
    version: int; steps: list[RecipeStep]   # JSON
    ok_runs: int; status: Literal["nuova", "fidata", "da_reimparare"]
```
Nella ricetta **non entra mai un valore**: solo struttura (come le variabili di Stagehand). I valori arrivano al
momento dal profilo, dalla banca e dai file. I riferimenti `[ref=eN]` di `read_fields` cambiano a ogni snapshot e non
si salvano.

### 4.4 Esecutore (`applications/forms/replay.py`, nuovo)
`replay(page, recipe, values, files) -> ReplayResult`, con
`ReplayResult.status: Literal["pronta", "inviata", "deriva", "passa_al_capo"]`, più il passo, il motivo, le schermate e
i campi compilati (`FormResult` di oggi si estende, non si duplica). Per ogni campo prova i localizzatori in ordine
(ruolo ARIA ed etichetta → testo → CSS) e dentro il `frame_locator` salvato; i localizzatori di Playwright attraversano
lo shadow DOM per ruolo e CSS, non per XPath (quindi niente XPath). Il limite di passi e di tempo di `fill_form` resta.

### 4.5 Banca delle risposte (`profiles/answers.py`, esteso)
`resolve(session, profile, question, kind) -> Resolved | Missing`, con
`Resolved(text, source: Literal["profilo", "banca", "lettera"], ref: str)`: `ref` indica il campo del profilo, l'id
della risposta o il paragrafo della lettera.
Ordine:
1. campo del profilo (`fields.py::_profile_values`);
2. banca, prima la formulazione esatta e poi quella simile (affinità locale di `affinity/`, soglia da tarare nei test);
3. solo per le domande aperte di motivazione: testo composto dal Copywriter **con i soli fatti della lettera già
   verificata**, che supera `check_fidelity`.

Se nulla regge, `Missing`: l'invio si ferma, la domanda va tra quelle da rispondere (`add_pending_question`) con una
notifica, e la risposta del capo si ricorda per la volta dopo. Campi sensibili (stipendio attuale, salute, nazionalità,
diversità): sempre al capo, oppure «preferisco non rispondere» se l'opzione esiste. La RAL attuale non si compila mai
(D.Lgs. 96/2026, già in `plan_fill`).

### 4.6 Esito (`applications/forms/outcome.py`, nuovo)
`Evidence(page: bool, http_2xx: bool, email: bool | None)`; `verdict(e) -> Literal["confermata", "non_confermata"]`.
- **Pagina:** testo nuovo che corrisponde a `CONFIRMED`, URL con `thank|success|grazie|confirm`, il modulo sparito.
- **Rete:** la richiesta di invio risponde 2xx (`page.expect_response`).
- **Email:** conferma dell'azienda entro 30 minuti (`mail/replies.py`, categoria `conferma`).

Confermata = pagina **e** 2xx, oppure email. Mai dal solo clic. Senza segnali resta «inviata, non confermata» (F24) con
un avviso, e **nessun secondo invio automatico** (niente doppioni). Le schermate dell'ultimo passo vanno nel registro.
Per l'email il segnale è l'accettazione SMTP più l'assenza di un rimbalzo (`mail/signals.py`).

### 4.7 Selezionatore severo (ruolo nuovo `roles/selezionatore/`)
Riceve l'annuncio e il materiale (CV, lettera, risposte), pseudonimizzati verso il cloud. Uscita tipizzata:
`{voto: 1-10, debolezze: list[str], blocca: bool}`.
- Blocca sotto 7, oppure con una debolezza grave: lettera generica, requisito obbligatorio mancante non dichiarato,
  tono sbagliato.
- Al primo blocco il materiale si rifà **una volta** con le debolezze come istruzione; se blocca ancora, la
  candidatura va in «Serve intervento».
- Il revisore attuale non basta: controlla il profilo, non la forza di una candidatura (`roles/revisore/role.yaml`).

## 5. Ricette e deriva
**Chiave.** Tipo di ATS (`detect_ats`) più host. Una ricetta con l'host vuoto vale per tutte le aziende dello stesso ATS
(Greenhouse, Lever, Ashby…); una ricetta con l'host la sostituisce per quel sito.

**Impronta del passo,** calcolata sullo snapshot ARIA del passo (frame compresi):
- **stretta:** hash dell'insieme ordinato `(ruolo, nome normalizzato, tipo, obbligatorio)` dei campi e dei pulsanti.
  Se è uguale, la riesecuzione avviene senza LLM;
- **morbida:** somiglianza di Jaccard tra gli insiemi. Sopra 0,9 e senza campi obbligatori nuovi si fa la riparazione
  locale, senza LLM, come `jobs/recipe_repair.py` per le ricette di lettura: si ritrova ogni campo per ruolo e nome
  simile e si riscrivono i localizzatori. Sotto 0,9 si reimpara.

Le parole che si cercano nello snapshot sono le etichette e la loro disposizione: un cambio di colori o di CSS non
cambia l'impronta. Il capo ha chiesto proprio questo: reimparare solo quando cambiano grafica o scritte.

**Reimparare.** Lo fanno ripartire un passo fallito (campo non trovato dopo tutti i localizzatori, errore di validazione
del sito, «Avanti» assente, segnale di fine passo mancato) oppure l'impronta cambiata.
- Si reimpara **solo quel passo**: `plan_fill` per i campi noti, l'LLM (prima il modello locale, poi il cloud
  pseudonimizzato) solo per collegare le etichette sconosciute a un campo canonico.
- Si salva la versione nuova e si tiene la precedente per il confronto (idea di Skyvern, modo b).
- La ricetta torna «nuova» e diventa «fidata» dopo 2 invii confermati.

**Riuso di F56.** Stato ed eventi dell'apprendimento in `jobs/site_learning.py` (stessa tabella o una gemella per i
moduli: lo decide il piano). Finestra visibile e cookie in cassaforte da `jobs/site_learn_run.py` e
`jobs/site_session.py`, per i siti con accesso (§12 scelta 3).

**Widget.** Ognuno ha un test su una pagina finta prima di dichiararlo supportato.
- `<select>`: `select_option`.
- Combobox personalizzati (React-Select e simili): apri, scrivi, scegli `role=option`, rileggi il valore.
- Date: si scrive nel formato del segnaposto; se il widget blocca la scrittura, passa al capo.
- File: `set_input_files`, oppure `expect_file_chooser` se l'input è nascosto. Il caricamento si verifica dal nome del
  file nello snapshot. La lettera si allega solo se il modulo la chiede.
- Iframe: `frame_locator`.
- Popup e nuove finestre: `context.expect_page`.
- Più pagine: si attende il segnale di fine passo.

## 6. Controlli
### 6.1 Cancello prima dell'invio (`applications/gate.py`, nuovo)
`check(session, profile, app, shown) -> GateVerdict(ok: bool, reasons: list[str])`. Un solo punto, chiamato da `send_due`
prima di `send_preview` e prima dell'ultimo clic del modulo. Controlli in ordine di costo:
1. annuncio ancora vivo (`link_alive`);
2. sospetto di truffa (`scam_flags`): in «Da solo» blocca sempre;
3. azienda esclusa (`companies/exclusions.py::excluded`);
4. doppione tra portali (stessa azienda normalizzata e titolo simile, `dedup.simhash`) e attesa per azienda: una
   candidatura per azienda ogni `company_wait_days` giorni (di serie 30), su qualunque portale;
5. documento d'identità richiesto o tra gli allegati: blocca sempre, con un test dedicato che prova ogni percorso
   (email, modulo, riprova);
6. fedeltà con la provenienza: ogni frase di CV, lettera e risposte collegata a un fatto del profilo
   (`check_fidelity` esteso con il riferimento); una frase senza origine blocca;
7. selezionatore severo (§4.7), l'unico controllo che costa token, per ultimo.

### 6.2 CAPTCHA, accesso, verifiche
- Rilevamento: reCAPTCHA, hCaptcha, Cloudflare Turnstile (iframe `challenges.cloudflare.com`), titolo «Just a moment»,
  campo password.
- Azione: la candidatura passa al capo con una notifica; dalla notifica si apre la finestra visibile sul passo, con lo
  stato conservato quando possibile.
- Nessuno strumento di evasione: niente CapSolver, stealth o impronte finte (decisione del quaderno).
- Link di verifica via email: mai cliccati in automatico.

### 6.3 Limiti di serie
Chiudono F21. Voto minimo 8 e tetto di 3 al giorno, già presenti per «Da solo». Si aggiungono:
- ritmo per sito: almeno 20 minuti tra due invii allo stesso host;
- l'attesa per azienda del §6.1;
- invio solo nei giorni feriali tra le 8 e le 19 (ora di Roma), con la priorità agli annunci freschi.

`daily_apply_cap` e `min_apply_score` del clic manuale prendono 3 e il minimo di serie solo se il capo lo conferma
(§12 scelta 2). LinkedIn e gli altri portali che vietano l'automazione restano spenti di serie, con l'etichetta del
rischio.

### 6.4 Privacy
- Testo verso il cloud sempre da `privacy.pseudonymize()`, già nel runner.
- Nessuna formula di consenso nel CV. Al primo contatto si usa un'informativa breve (art. 13 GDPR, art. 111-bis del
  Codice): una riga in fondo all'email con il link al testo, che il capo può modificare in Impostazioni.
- Stato **«da confermare»**: le fonti sono secondarie (ricerca §3) e il testo di legge va verificato prima di dichiarare
  la conformità.

## 7. Apprendimento
- **Esiti:** `mail/replies.py` dà già colloquio, rifiuto, documenti, conferma. Si aggiunge il conteggio per fonte, per
  fascia di voto, per canale e per variante.
- **Soglia e bersaglio:** dopo almeno 30 esiti chiusi, il voto minimo si sposta di 1 (verso l'alto se i voti bassi non
  rispondono, verso il basso se il tetto non si riempie e i voti alti rispondono). I ruoli e le città su cui puntare si
  ordinano per tasso di risposta. Tutto resta **entro i limiti fissati dal capo** (§12 scelta 2), e ogni spostamento va
  nel registro con il motivo.
- **A/B:** `insights/experiments.py` c'è già (una variante 50/50, ripetibile). Si aggiungono le varianti del CV (una
  colonna e due colonne: Kickresume, ricerca §3). Nessuna conclusione prima di 30 invii per variante, e l'interfaccia lo
  dice.
- **Sollecito unico:** in «Da solo» parte da sé dopo 7 giorni lavorativi senza risposta (`followup.py`, con la sua
  fedeltà), breve e con un fatto nuovo. Non ce n'è mai un secondo.
- **Freschezza:** prima gli annunci delle ultime 48 ore (ricerca §3, «Tempo di invio»).

## 8. Interfaccia: cosa vede il capo
Il mockup è l'artefatto dello spec principale e qui non si ridisegna.

**Impostazioni › Candidature,** gruppo «Da solo» (esiste dalla PR #212). Si aggiungono:
- ritmo per sito e attesa per azienda;
- i limiti entro cui può muoversi l'apprendimento;
- il testo dell'informativa;
- «Esporta anche le candidature dopo ogni giro».

**Candidature:**
- colonna «Esito» (confermata, non confermata, in attesa della conferma via email);
- filtro «Inviate da solo»;
- nel dettaglio: canale, ricetta usata (versione), segnali dell'esito, schermate, voto del selezionatore e motivi.

**Fonti › «Moduli imparati»:** un elenco con ATS o host, versione, stato (nuova, fidata, da reimparare), ultimo invio e
«Dimentica la ricetta».

**Notifiche,** solo quando serve il capo: CAPTCHA, accesso, domanda senza risposta, blocco del selezionatore,
candidatura non confermata. Più un riepilogo del giorno: inviate, ferme, risposte.

**Esportazione** (Excel e CSV): annuncio, azienda, data, canale, stato, esito, voto, variante, risposte ricevute.

## 9. Rischi e limiti
| Rischio | Contromisura |
|---|---|
| Invio sbagliato senza annullo (scelta del capo) | Cancello completo, tetto basso, prima volta su un sito come da §12 scelta 1 |
| Candidatura doppia | Blocco allo stesso annuncio (già attivo), doppioni tra portali, nessun secondo invio se l'esito manca |
| Selezionatori che scartano i testi «da AI» (Greenhouse 2026: 90% dei datori; ricerca §3) | Selezionatore severo, lettera breve e con fatti, volume basso |
| Account email segnalato come spam | Volumi bassi, niente tracciatori, ritmo; SPF e DKIM del provider (Gmail, ricerca §3) |
| Portali che vietano i bot | Spenti di serie, etichetta del rischio |
| Siti con un flusso lungo o con un account (Workday) | «A mano» o accesso salvato (§12 scelta 3) |
| Costo AI | Riesecuzione senza LLM; l'LLM solo per reimparare un passo, il selezionatore e le risposte aperte; tetto della spesa automatica (`auto_cap_reached`) |
| Informativa non conforme | Stato «da confermare» finché il testo di legge non è verificato |

## 10. Riuso con licenze
Tutti i GPL/AGPL in modo (a) o (b): nessuna copia (c) proposta.

| Pezzo | Licenza | Come | Cosa |
|---|---|---|---|
| Skyvern | AGPL-3.0 | (b) idea | «Registra e riesegui», con la cache che si rigenera al cambio di layout; il motore è troppo pesante come processo esterno |
| ApplyPilot | AGPL-3.0 | (b) idea | Pipeline a fasi, prova a vuoto (`--dry-run`), elenco dei siti bloccati |
| Stagehand | MIT | (b) idea | Chiave di cache sull'albero di accessibilità, variabili al posto dei valori (TypeScript, non portabile) |
| Scrapling, anansi | già annotati in `recipe_repair.py` | riuso interno | Riparazione locale per somiglianza |
| AIHawk | MIT | già copiato | Banca delle risposte con provenienza, agente dei moduli |
| growthbook-python | MIT | già copiato | `insights/experiments.py` |
| TagDig, ApplyTrail | nessuna / MIT | (b) idea | Classi delle risposte, prefiltro a parole chiave |
| Playwright healer, arXiv 2603.20358 | — | (b) idea | Ritrovare un elemento per ruolo e nome con una soglia |
| browser-use | MIT | no | Dipendenza nuova, non serve |

## 11. Tappe proposte
Una PR per tappa. Si parte dopo l'unione della PR #212. Le ore sono di lavoro dell'agente, con la CI compresa.

| # | Tappa | Contenuto | Dipende da | Ore |
|---|---|---|---|---|
| I1 | Cancello e limiti | `gate.py` con i controlli 1–5 e 7 del §6.1, ruolo `selezionatore`, limiti di serie (§6.3), test sui documenti d'identità | #212 | 6 |
| I2 | Fedeltà con provenienza | `check_fidelity` con il riferimento per frase, su CV, lettera e risposte; controllo 6 del cancello | I1 | 4 |
| I3 | Canale e coda | `channel.py`, email al referente, coda per freschezza e voto, ritmo per sito, orari | I1 | 4 |
| I4 | Ricette dei moduli: archivio e riesecuzione | `FormRecipe`, migrazione, `replay.py`, impronta stretta, «fidata» dopo 2; pagine finte Greenhouse, Lever, Ashby | — | 8 |
| I5 | Deriva e reimparare | impronta morbida, riparazione locale, reimparare un passo con l'LLM, versioni, eventi come F56 | I4 | 6 |
| I6 | Widget e flussi | iframe, shadow DOM, combobox, date, file nascosti, popup, più pagine; una pagina finta per ognuno | I4 | 8 |
| I7 | Banca delle risposte | `resolve` con la provenienza, somiglianza locale, risposte aperte dalla lettera, stop e domanda con la memoria | I2 | 4 |
| I8 | Esito e passaggio al capo | `outcome.py` a 3 segnali, «non confermata» senza un secondo invio, Turnstile e «Just a moment», notifica e finestra visibile | I4 | 5 |
| I9 | Apprendimento ed esportazione | conteggi per esito, soglia entro i limiti, A/B del CV, sollecito unico automatico, esportazione delle candidature | I3, I8 | 6 |
| I10 | Interfaccia e privacy | campi in Impostazioni, colonna «Esito», «Moduli imparati», informativa | I1–I9 | 6 |

Totale stimato: **57 ore**. Si possono fare in parallelo I1 con I4 e, dopo I4, I5 con I6 (file disgiunti).

## 12. Scelte del capo
1. **Primo invio su un sito mai visto.**
   - A: la prima volta chiede una conferma, una sola volta per ATS o host.
   - B: parte da solo anche la prima volta.
   - **C (consigliata):** parte da solo se tutti i campi obbligatori vengono dal profilo o dalla banca e il passo finale
     è riconosciuto; altrimenti chiede una volta. Rispetta il «senza intervento» senza indovinare su siti nuovi.
2. **Limiti entro cui l'apprendimento regola le cose.**
   - **A (consigliata):** voto minimo tra 7 e 9, tetto tra 1 e 5 al giorno, e gli stessi valori di serie (3 e voto 8)
     anche per il clic manuale.
   - B: limiti più larghi (voto da 6, tetto fino a 10).
   - C: l'apprendimento propone e basta, non cambia nulla da sé.
3. **Siti che chiedono un account (Workday, InfoJobs…).**
   - **A (consigliata):** «a mano», con il materiale pronto e la pagina aperta.
   - B: il capo accede una volta (cookie in cassaforte, come F56) e poi SearchJob invia da solo. Più invii, ma account
     per azienda e flussi lunghi: più rotture.
4. **Informativa privacy nell'email.**
   - **A (consigliata):** una riga in fondo con il link all'informativa breve, «da confermare» finché il testo di legge
     non è verificato.
   - B: nessuna riga.
   - C: la formula di consenso classica (non serve, secondo le fonti).

## 13. Test
- **TDD:** prima il test, poi il codice, in ogni tappa.
- **Nessun invio reale.** SMTP finto, provider AI finti (`backend/tests/fakes/`), pagine HTML finte servite in locale per
  ogni ATS e ogni widget, risposte di rete finte per il segnale 2xx. Nessun sito reale in CI.
- **Test di contratto** per `choose_channel`, `replay`, `resolve`, `verdict` e `gate.check`: chi aggiunge un ATS o un
  widget scrive solo la pagina finta e la ricetta attesa.
- **Profilo vuoto:** ogni componente con un profilo senza campi. Il risultato atteso è «Serve intervento» o «a mano»,
  mai un errore e mai un valore inventato.
- **Documenti d'identità:** un test per ogni percorso di invio, che fallisce se un file di identità arriva ad
  `deliver_email` o a `set_input_files`.
- **Deriva:** la stessa pagina finta con un CSS diverso (stessa impronta), un'etichetta spostata (impronta morbida) e un
  campo obbligatorio nuovo (reimparare).
- **Doppioni:** lo stesso annuncio su due portali dà un solo invio; senza segnali d'esito non c'è un secondo invio.
- **Ricetta:** un controllo che fallisce se nel JSON di una `FormRecipe` compare un valore del profilo finto.
