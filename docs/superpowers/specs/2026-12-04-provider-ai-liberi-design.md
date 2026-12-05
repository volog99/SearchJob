# Provider AI liberi — design

**Stato:** in attesa di approvazione dell'utente (04/12/2026). Decisioni prese dall'utente il 04/12/2026 e il
05/12/2026 (§2), da non ridiscutere. Piano: [`../plans/2026-12-04-provider-ai-liberi.md`](../plans/2026-12-04-provider-ai-liberi.md).
Si appoggia allo [spec principale](2026-11-08-searchjob-design.md) (§8.3 documenti d'identità, pseudonimizzazione) e a
[Estrazione locale](2026-12-03-estrazione-locale-design.md) (scelta per sito, tetto del modello locale).

## 1. Obiettivo
Nessuna funzione obbliga più a usare un modello sul PC: l'utente sceglie il provider (locale o cloud) per ogni
funzione. La privacy non si decide più con `local_only` sparsi nel codice ma in **un punto solo**, una politica
«dove può andare questo dato» (§4), testata cella per cella.

## 2. Decisioni dell'utente (04/12/2026)
| # | Decisione |
|---|---|
| 1 | Ogni funzione oggi «solo locale» può usare qualunque provider, cloud compreso. |
| 2 | La pseudonimizzazione (`privacy.pseudonymize()`) verso i provider cloud **resta**. |
| 3 | Documenti d'identità: a un provider cloud **solo con conferma esplicita dell'utente, ogni volta**. |
| 4 | Documenti sanitari (categoria Salute, GDPR art. 9): liberi come il resto, nessuna conferma. Scelta dell'utente contro il consiglio; costo: il testo pseudonimizzato toglie nome e recapiti, **non la diagnosi**, che arriva al provider cloud. |
| 5 | Immagini dei documenti dell'utente con un provider cloud: prima OCR sul PC (Tesseract) e pseudonimizzazione, al cloud va solo il testo; l'immagine intera solo con conferma dell'utente. Le locandine degli annunci (pubbliche) vanno al cloud come immagine, senza conferma. |
| 6 | Alla prima volta l'app chiede quale provider usare per ogni funzione oggi solo locale, lo ricorda; si cambia nelle impostazioni. |

### Decisioni del 05/12/2026 (chiudono le domande aperte)
| # | Decisione |
|---|---|
| 7 | **Una scelta di provider per ruolo**, anche per l'Estrattore: vale sia per le pagine lette con la ricetta sia per quelle lette senza (il ruolo è uno, nessuna scelta separata). |
| 8 | **Documenti d'identità fuori dai ruoli automatici** (Analista all'arrivo, Revisore): al cloud solo dopo un clic dell'utente più la conferma, ogni volta. |
| 9 | Per l'immagine intera di un documento **non** d'identità la conferma offre anche «sempre per questo documento»; per l'identità mai. |

**Restano come sono:** affinità con model2vec (non è un provider AI, già facoltativa), OCR con Tesseract, obblighi
NASpI/ADI (mai all'AI), riserva «Solo modelli locali» (`solo_locali`) come scelta facoltativa per ruolo.

## 3. Oggi: dove il codice obbliga il locale (verificato il 04/12/2026)
Percorsi relativi a `backend/searchjob/`.

| Punto | Oggi | Comportamento nuovo |
|---|---|---|
| `ai/runner.py:296-310` `run_role(local_only=, images=)`; `_only_local` (182); errore «Serve un modello AI locale» (310) | `local_only` o `images` tolgono dalla catena ogni modello cloud | La catena si filtra con la politica (§4) per ogni modello: decide se inviare, inviare senza immagine, chiedere conferma o mai. `local_only` sparisce dal percorso della privacy (§4.4) |
| `ai/runner.py:344` difesa extra «un'immagine non lascia mai il PC» | salta ogni modello cloud con immagini | Sostituita dalla politica: l'immagine va al cloud solo se la politica lo dice (locandine; immagine personale con conferma) |
| `ai/runner.py:338-339, 389` pseudonimizzazione e ripristino | testo e regole apprese pseudonimizzati per i modelli cloud | **Invariata** (decisione 2); per il testo di un documento d'identità si tolgono prima anche le righe MRZ (§5.3) |
| `ai/runner.py:40-43` `is_local` | locale = provider locale con host di questa macchina | Invariata: è l'ingresso della politica |
| `ai/runner.py:188, 200` `local_vision_ready`, `first_model(local_only=)` | visione solo sul PC; primo modello filtrato sul locale | `vision_ready(role, data)`: c'è un modello con la visione ammesso dalla politica; `first_model` filtra sul locale solo finché la scelta iniziale manca (§6) |
| `ai/providers/anthropic.py:32` | i messaggi passano così come sono: le parti `image_url` (formato OpenAI) non sono valide per Anthropic | L'adattatore converte le immagini nel blocco `image` di Anthropic; `claude_cli` (abbonamento) dichiarava che non accetta immagini (dal 05/12/2026 le accetta, §8). Contratto: ogni provider dichiara `accepts_images` |
| `documents/vision.py:51-60` `read_image(local_only=True)`; `:58` cattura `AllModelsFailed` | foto e scansioni lette solo da un modello sul PC con la visione; ogni errore diventa «nessuna AI» | Il chiamante dice che dato è (`Data`, §4): locandina = immagine pubblica; foto di un documento = immagine personale o d'identità. La politica fa il resto. `ConsentRequired` **non** si cattura: `read_image` la rilancia, e `ingest` mette il documento in `da_confermare`. Un `data` mancante per un'immagine è un errore (§4.3) |
| `roles/lettore_foto/role.yaml:5` | «solo con un modello AI sul PC, con la visione» | Descrizione nuova; procedura `solo_testo` per quando riceve solo il testo dell'OCR: corregge gli errori evidenti, non aggiunge nulla |
| `documents/ingest.py:129-132, 136-137, 145-176` `_read_with_local_ai`, `_read_pages_with_local_ai`; `document.analyze` lanciato da solo con `testo_estratto` | AI locale per foto e PDF scansionati; l'analisi parte da sola | Stessa logica con il provider scelto; con un provider cloud al cloud va il testo dell'OCR pseudonimizzato. Se il documento è o può essere d'identità `run_extract` imposta lo stato `da_confermare` (`Document.status` è lungo 20, basta) e **non** inoltra `document.analyze` (§5.3). `read_method` `ai_locale` → anche `ai_testo`/`ai_immagine` |
| `jobs/sources/recipe_page.py:114, 125` `_with_local_model` | lettura per sito con `local_only=True` fisso | Lettura con l'Estrattore e il suo provider; solo locale finché la scelta iniziale manca (§6) |
| `jobs/sources/extract_ai.py:107, 126, 213-233` | `local_turn(local_only=)`; `_read_local` a finestre con `local_only=True`; ripiego vietato con la scelta per sito | `local_turn` usa la scelta iniziale **solo per le fonti con `modello_locale` attivo** (§6); `_read_local` resta sui modelli del PC per una ragione **tecnica** (formato a finestre di NuExtract con `previous_output`), con parametro rinominato `local_models_only` (§4.4); ripiego con la catena normale anche per la scelta per sito |
| `jobs/find_sources.py:307` | `local_only` dalla chiave `modello_locale` della fonte (`local_only=False` per le fonti senza scelta per sito: l'Estrattore usa già il cloud) | Come `recipe_page` per le fonti con `modello_locale`; le altre letture dell'Estrattore restano come oggi (§6) |
| `jobs/manual.py:187`, `jobs/sources/extract_ai.py:174` `scan_reader` | locandine e PDF scansionati degli annunci solo con la visione sul PC | Immagine pubblica: va anche al cloud, senza conferma (decisione 5) |
| `api/routes/sources.py:89-92` + `frontend/src/components/Sources/LocalReadingSwitch.tsx` | interruttore «Leggi con il modello locale» | «Leggi con l'AI invece della ricetta», con il provider dell'Estrattore scritto accanto e un link alle impostazioni. Campo API `local_reading` → `ai_reading`; la chiave salvata `modello_locale` resta (nessuna migrazione dei dati), costante rinominata `AI_READING` |
| `documents/models.py:9` `SENSITIVE = ("identita", "salute")` | identità e salute mai all'AI | `SENSITIVE = ("identita",)`: la salute è libera (decisione 4) |
| `checks/rules.py:109-110` Revisore | filtra solo `d.category`, escludendo identità e salute | Prende solo i documenti con `status == "analizzato"` e `category != "identita"`, scartando anche i testi con `detect_identity` vero: una categoria vuota non basta a dire «non è identità» (ruolo automatico: non può chiedere conferma, §5.2) |
| `profiles/proposals.py:71-82` `analyze_document` | `detect_identity` (solo testo), poi l'Analista; la categoria scelta dall'utente è ignorata; documento sanitario: nessuna AI | Salta l'AI se `doc.category == "identita"` (scelta dall'utente) o se il documento è nel dubbio (§5.3), senza conferma in mano; la Salute è analizzata come gli altri; nessuna rianalisi automatica dei documenti già caricati (pulsante «Analizza di nuovo») |
| `documents/identity.py`, `documents/classify.py` | identità riconosciuta sul PC (MRZ, parole), mai all'AI | Il riconoscimento resta sul PC e **viene prima** di qualunque invio (§5.3); `classify.sensitive` (da `tipi.yaml`) resta come etichetta, non blocca più |
| `frontend/src/components/Profile/documentKind.ts:36` | «Salute (solo sul PC)» | «Salute» |
| `frontend/src/components/Profile/UploadSummaryDialog.tsx:46-48` | «Letto con l'AI locale» | Nome del provider e «solo testo» o «immagine» |
| `ai/reserve.py`, `ai/models.py:28` `RoleSetting`, `api/routes/ai_settings.py:173`, `Settings/RoleModelRow.tsx` | riserva per ruolo, `solo_locali` facoltativo | Invariati; `RoleSetting` guadagna `chosen_at` (§6). `ai/configs.py:127-145` `activate` riscrive il `RoleSetting` di ogni ruolo: azzera `chosen_at` dei `FREED_ROLES` quando ne cambia il modello |
| `.claude/skills/searchjob-dev/SKILL.md:52, 242`, `.claude/agents/esecutore-tappa.md:33`, `.claude/agents/revisore-pr.md:13-14` | «immagini solo `local_only`», «lettura locale mai nel ripiego cloud» | Regola nuova: «ogni dato verso l'AI passa da `privacy.destination.route`; nessun `local_only` per la privacy» |
| `docs/architettura.md:79, 147-151`, spec principale §8.3 e riga 163 | identità «mai al cloud», finestre solo locali | Allineati a questo spec |

## 4. Contratto: la politica «dove può andare questo dato»
### 4.1 Interfaccia (`privacy/destination.py`, nuovo, funzione pura)
```python
class Data(StrEnum):              # che cosa si manda
    PUBLIC_TEXT      # annunci, pagine dei siti, testo delle locandine
    PERSONAL_TEXT    # profilo, CV, risposte, documenti dell'utente (Salute compresa)
    IDENTITY_TEXT    # testo di un documento d'identità
    PUBLIC_IMAGE     # locandine, pagine scansionate degli annunci
    PERSONAL_IMAGE   # foto o scansione di un documento dell'utente
    IDENTITY_IMAGE   # foto o scansione di un documento d'identità
    OBLIGATIONS      # obblighi NASpI/ADI

class Verdict(StrEnum): SEND, SEND_TEXT_ONLY, ASK, NEVER

@dataclass(frozen=True)
class Consent:                    # data dall'utente con un clic, mai salvata per l'identità
    kind: Literal["identita", "immagine"]
    document_id: uuid.UUID        # il runner scarta le conferme di un altro documento (§4.3)

@dataclass(frozen=True)
class Route:
    verdict: Verdict
    pseudonymize: bool            # sempre True verso il cloud
    ask: Literal["identita", "immagine"] | None = None   # cosa chiedere se verdict == ASK

def route(data: Data, *, local: bool, consents: frozenset[str] = frozenset(),
          remembered_image: bool = False) -> Route
```

### 4.2 Tabella (l'unica fonte della regola)
| Dato | Modello sul PC | Provider cloud |
|---|---|---|
| `PUBLIC_TEXT`, `PERSONAL_TEXT` | invia | invia, pseudonimizzato |
| `IDENTITY_TEXT` | invia | con `Consent("identita")` invia, pseudonimizzato e senza MRZ; senza: `ASK identita` |
| `PUBLIC_IMAGE` | invia | invia l'immagine (il testo che la accompagna resta pseudonimizzato) |
| `PERSONAL_IMAGE` | invia | con `Consent("immagine")` o `remembered_image`: immagine; senza: `SEND_TEXT_ONLY` (testo dell'OCR pseudonimizzato) |
| `IDENTITY_IMAGE` | invia | con `"identita"` in `consents`: `SEND_TEXT_ONLY`; con `"identita"` e `"immagine"` nella stessa richiesta: immagine; senza `"identita"`: `ASK identita`, anche con `"immagine"` o `remembered_image=True` (il ricordo non vale mai per l'identità) |
| `OBLIGATIONS` | mai | mai |

`consents` è l'insieme dei tipi di conferma **già filtrati per documento**: `route` non conosce l'id del documento, lo filtra il
runner (§4.3). `route` non legge il database né l'ora: riceve tutto come argomenti, così i test coprono ogni cella.

### 4.3 Uso nel runner
`run_role(..., data: Data | None = None, consents: tuple[Consent, ...] = (), document_id: uuid.UUID | None = None,
remembered_image: bool = False, images=...)`. `data=None` vale `PERSONAL_TEXT` solo senza immagini: con `images` non vuote
e `data` assente o di tipo testo `run_role` lancia `ValueError` prima di chiamare qualunque modello (un chiamante che
dimentica `data=` non manda mai un'immagine al cloud; `images=[]` conta come nessuna immagine). Il runner tiene solo le
conferme con `document_id` uguale al proprio e passa a `route` l'insieme dei loro `kind`: per ogni modello della catena
`route(data, local=is_local(conn), consents=..., remembered_image=...)`. Per i `FREED_ROLES` applica da sé
`first_choice.still_local(session, role)` (§6): è il runner, non i chiamanti, a tenere sul PC la catena finché la scelta
manca.
- `NEVER` o `ASK` → il modello si salta con il motivo («serve la tua conferma per mandare il documento d'identità a
  <provider>»); se nessun modello resta e almeno uno chiedeva conferma, `ConsentRequired(ask, provider)` (sottoclasse di
  `AllModelsFailed`, così i chiamanti di oggi non si rompono).
- `SEND_TEXT_ONLY` → il messaggio parte senza immagini; il ruolo riceve la procedura `solo_testo`.
- Con immagini, un modello che le riceve deve avere `vision` nel catalogo e il provider `accepts_images`, altrimenti
  si salta.
- Pseudonimizzazione: invariata, decisa da `provider.is_local` come oggi; `route` la conferma (`pseudonymize=True`
  verso il cloud) e un test incrocia le due cose.

### 4.4 Cosa sparisce e cosa resta di `local_only`
- `run_role(local_only=)` e `first_model(local_only=)` non esistono più come scelta di privacy.
- Resta `run_role(local_models_only=True)` solo in `extract_ai._read_local`: le finestre di NuExtract hanno un formato
  che un modello di chat non capisce; non è privacy. Un test di contratto (AST) verifica che sia l'unico chiamante.
- La riserva `solo_locali` di `ai/reserve.py` resta una scelta dell'utente per ruolo, indipendente dalla politica.
- Il filtro «finché manca la scelta solo sul PC» (§6) sta **dentro** `run_role`, `first_model` e `vision_ready`, per i
  `FREED_ROLES`: nessun chiamante deve passare un parametro, quindi il test AST non lo vieta.

## 5. Conferme
### 5.1 Dove si chiede
Solo dopo un clic dell'utente, mai da un lavoro in background:
- **Documenti** (Profilo → Documenti): pulsante «Leggi con l'AI» sul documento letto male o non analizzato. Se il
  provider del Lettore di foto (o dell'Analista) è sul PC parte subito; se è cloud si apre la finestra di conferma.
- **Rotta:** `POST /documents/{id}/analyze` accetta un corpo facoltativo `{"consent": ["identita"|"immagine"],
  "remember_image": bool}`; senza conferma necessaria il corpo vuoto funziona come oggi. `"remember_image": true` senza
  `"immagine"` in `consent` non fa nulla (nessun ricordo scritto), e con un documento d'identità è sempre ignorato.
  La rotta (`def`, resta tale) **non fa OCR**: risponde 409 `{"ask": "identita"|"immagine", "provider": "<nome>"}` solo
  dallo stato già salvato (`status == "da_confermare"` e la domanda scritta dal lavoro precedente in `status_message`),
  senza lavoro avviato; altrimenti avvia il lavoro, che se serve si ferma in `da_confermare` (`reanalyze` oggi lancia
  `document.extract`, `api/routes/documents.py:141-147`, e l'OCR sta lì).
- **La conferma non entra mai nel `Task.payload`**: il payload è una colonna JSON nel database (`core/tasks.py:36`) e si
  riusa identico dopo un riavvio (`recover_interrupted`, `:153-160`), con «Riprova» (`requeue`, `:124-131`) e nei nuovi
  tentativi su `TransportError` (`:237-240`). La conferma è un **gettone monouso in memoria** (`privacy/consent_tokens.py`,
  chiave l'id del documento, scade in 10 minuti): la rotta lo crea prima di `tasks.submit`, il lavoro lo consuma alla
  **prima** lettura (`take`) all'avvio e lo passa come argomento fino alla fine di quell'esecuzione (con la conferma
  `run_extract` chiama l'analisi nello stesso giro, senza un secondo lavoro). Un riavvio, `requeue` o un nuovo tentativo
  non lo trovano: nessun invio al cloud e il documento torna a «da confermare». Il gettone non è mai scritto su disco.

### 5.2 Cosa si ricorda
| Conferma | Opzioni nella finestra | Ricordo |
|---|---|---|
| Documento d'identità (testo o immagine) | «Annulla» · «Invia solo il testo, questa volta» · «Invia anche l'immagine, questa volta» | **Mai**: nessun «ricorda», nessun campo salvato; ogni lettura chiede di nuovo |
| Immagine intera di un altro documento | «Solo il testo (consigliato)» · «Immagine, solo questa volta» · «Immagine, sempre per questo documento» | Solo per quel documento: `Document.cloud_image_ok` (colonna nuova); si toglie dal menu del documento |

La finestra dice in chiaro cosa parte e verso chi: «Il testo della carta d'identità, senza nome, codici e righe MRZ,
andrà a Claude (Anthropic, cloud)». Per l'immagine intera: «L'immagine contiene i tuoi dati in chiaro: la
pseudonimizzazione vale solo per il testo».

I ruoli automatici (Analista documenti all'arrivo, Revisore del profilo) non chiedono mai e non ricevono mai un documento
d'identità o dubbio: l'identità è fuori da loro (decisione 8), non «filtrata» alla fine. Così la decisione 3 resta vera
anche quando nessuno guarda lo schermo. Una `ConsentRequired` non è mai inghiottita: nessun `except AllModelsFailed`
della catena documenti la trasforma in «nessuna AI».

### 5.3 Prima di ogni invio di un documento dell'utente
1. OCR sul PC come oggi (Tesseract).
2. **Riconoscimento d'identità sul PC prima dell'AI:** categoria scelta dall'utente (`doc.category == "identita"`, oggi
   ignorata da `analyze_document`), `detect_identity`, MRZ, tipi d'identità di `tipi.yaml`. **Oggi `tipi.yaml` non ne ha**
   (nessuna riga `categoria: identita`: solo formazione, impiego, lavoro, previdenza, salute): P4 aggiunge carta d'identità,
   passaporto, patente, permesso di soggiorno, con il test. **Nel dubbio è identità:** se l'OCR è troppo incerto per
   escluderlo (testo sotto la soglia di `vision.needs_help` e nessun tipo riconosciuto) o la categoria è vuota con OCR
   vuoto, con un provider cloud non parte nulla in automatico: il documento va in `da_confermare` e `document.analyze` non
   è inoltrato (§3). La categoria «identita» scelta dall'utente vale sempre, anche con testo chiarissimo.
   **Nel dubbio la finestra chiede anche «È un documento d'identità?» (Sì / No)** (decisione dell'utente, 05/12/2026,
   P4-bis). Il dubbio si riconosce dallo stato salvato (messaggio «Si legge male e può essere…», `consent.asks_identity`;
   la rotta risponde 409 con `in_doubt: true`), perché il testo di un documento d'identità in attesa è già tolto e
   sembrerebbe nel dubbio. **No** (`is_identity: false` nel corpo, solo per un documento nel dubbio): si salva
   `Document.identity_user_says_no` (migrazione 0102) e il documento diventa normale: la conferma «identita» si scarta,
   il testo va al cloud pseudonimizzato come `PERSONAL_TEXT` (anche nelle analisi dopo), categoria dell'Analista o
   «altro» se vuota (anche se l'analisi non riesce), il Revisore lo legge anche con `detect_identity` vero.
   L'immagine resta `PERSONAL_IMAGE`: parte solo con «immagine» nel gettone monouso della stessa richiesta, mai per il
   «No» da solo. Il «No» non vale contro la MRZ né contro la categoria «identita» scelta dall'utente. **Sì, nessuna
   risposta o finestra chiusa:** come prima (sotto). La risposta vale solo per quel documento; un «No» su un
   documento riconosciuto d'identità è ignorato.
   **Dopo una conferma** su un documento nel dubbio (senza «No») o d'identità (testo o «Invia anche l'immagine, questa volta») si
   chiama sempre `_archive_identity` (`profiles/proposals.py:116`): categoria `identita` e `doc.text = None`, qualunque
   sia la risposta dell'Analista (`proposals.py:91` altrimenti userebbe la sua `category`, anche vuota, e lascerebbe il testo in
   chiaro). Etichetta da passare a `_archive_identity(..., identity)`: il valore di `detect_identity`; se torna `None`
   (documento nel dubbio confermato), `result.get("doc_type") or "Documento d'identità"`. `_archive_identity` sovrascrive
   `doc.extracted` con `{"mrz", "len"}`: la risposta dell'Analista non si conserva, ed è voluto (niente dati
   d'identità in chiaro). Il Revisore scarta anche i testi con `detect_identity(d.text)` (`documents/identity.py:46`) vero.
3. Per `IDENTITY_TEXT`: righe MRZ tolte (`documents/mrz`) e poi `pseudonymize` come per ogni testo.
4. Al cloud il testo; l'immagine solo con la conferma della tabella §5.2.

## 6. Scelta iniziale del provider (decisione 6)
- **Funzioni oggi solo locali** e ruolo che le serve: lettura di foto e scansioni (documenti, locandine, PDF
  scansionati degli annunci) → `lettore_foto`; lettura dei siti con l'AI invece della ricetta → `estrattore`.
  Costante `FREED_ROLES = ("lettore_foto", "estrattore")` in `ai/first_choice.py` (nuovo).
- **Dove si sceglie:** nel giro iniziale (`Onboarding/Wizard.tsx`) un passo «Con quale AI leggere foto e siti»; per chi
  ha già finito il giro, una scheda in Impostazioni → AI e una notifica una volta sola. Le opzioni sono i modelli
  collegati (con la visione per il Lettore di foto), con il locale indicato «sul PC» e il cloud «cloud,
  pseudonimizzato»; consigliato: il modello locale se c'è, altrimenti il consigliato del ruolo.
- **Chi la vede:** `PUT /roles/{role}` richiede l'amministratore (`api/routes/ai_settings.py:173`). Il passo del giro
  iniziale, la scheda e la notifica compaiono **solo al superuser**; `GET /ai/first-choice` è vuoto per gli altri (un
  utente normale non resta con una scelta in sospeso che non può fare).
- **Cosa si ricorda:** la scelta scrive il `RoleSetting` del ruolo (stesso `PUT /roles/{role}` di oggi, nessuna rotta
  nuova per salvare) e `RoleSetting.chosen_at` (colonna nuova). Se il modello scelto è locale il passo scrive anche
  `fallback="solo_locali"` (la riserva predefinita «consigliato», `ai/models.py:35`, ripiegherebbe sul cloud se il locale
  fallisce: la scelta «sul PC» sarebbe tradita); per un modello cloud resta la riserva normale. Si cambia in
  Impostazioni → AI (`RoleModelRow`), come ogni ruolo; un'attivazione di configurazione con nome (`ai/configs.py`
  `activate`) che cambia il modello di un `FREED_ROLE` azzera `chosen_at`. Per l'Estrattore la scelta vale per tutte le
  pagine, con o senza ricetta (decisione 7).
- **«Da scegliere» = `chosen_at IS NULL`**, non l'assenza della riga: `reserve.mark` (`ai/reserve.py:56`) crea da solo i
  `RoleSetting`, e quelli già presenti alla migrazione non ricevono un `chosen_at`.
- **Finché non si sceglie:** resta il comportamento di oggi (solo modelli sul PC, stesso errore con un testo nuovo:
  «Scegli con quale AI leggere le foto: Impostazioni → AI»). Nessuna funzione passa al cloud senza la scelta.
  `still_local` vale **solo** per il Lettore di foto e per le fonti con `modello_locale` attivo; le altre letture
  dell'Estrattore (fonti senza scelta per sito, che oggi usano già il cloud, `find_sources.py:307`) restano come oggi e
  non regrediscono al solo PC.
- `GET /ai/first-choice` → `[{role, label, functions, chosen: bool, recommended}]`; vuoto = niente da chiedere.

## 7. Cosa resta vietato
- Testo verso un provider cloud senza `privacy.pseudonymize()` (regola non negoziabile, decisione 2).
- Documento d'identità al cloud senza la conferma di quella volta; qualunque «ricorda» per l'identità.
- Immagine di un documento dell'utente al cloud senza conferma (le locandine pubbliche sì).
- Obblighi NASpI/ADI all'AI, locale o cloud.
- Documenti d'identità allegati a una candidatura senza conferma (invariato, `applications/quick_apply.py`).
- Conferme date da un lavoro in background o da un agente: solo da un clic dell'utente.
- Provider veri nei test.

## 8. Casi limite
- **Nessun provider collegato:** come oggi («Nessun provider AI collegato»); la scelta iniziale non mostra nulla da
  scegliere e non blocca il giro iniziale.
- **Campi vuoti:** `RoleSetting` assente, `chosen_at` vuoto, `Document.category` vuota, testo OCR vuoto,
  `Source.config` senza chiave: nessun errore; categoria vuota + OCR vuoto = «nel dubbio è identità» con il cloud.
- **Corpo della rotta anomalo:** `{"consent": [], "remember_image": true}` senza «immagine»: nessun ricordo; `images=[]`:
  come nessuna immagine; conferma di un altro documento: ignorata.
- **Catena mista** (locale + cloud): la politica decide modello per modello; il locale può ricevere ciò che il cloud
  non riceve senza conferma.
- **Modello cloud senza visione** per il Lettore di foto: con `SEND_TEXT_ONLY` va bene; per una locandina si salta.
- **Abbonamento Claude (CLI):** testo e, dal 05/12/2026 (decisione del capo, tappa N2), immagini
  (`accepts_images = True`, `--input-format stream-json` con i blocchi `image`). È cloud: le immagini seguono la
  stessa tabella §4.2 degli altri cloud (identità solo con conferma), decisa da `privacy/destination.py`.
- **Budget mensile esaurito:** come oggi, il modello si salta; le locandine al cloud contano nel budget.

## 9. Test (TDD, provider finti in `backend/tests/fakes/`, nessun token)
- `tests/privacy/test_destination.py`: ogni cella della tabella §4.2 (7 dati × locale/cloud × con/senza conferma);
  `OBLIGATIONS` mai; `pseudonymize=True` per ogni verdetto cloud diverso da `NEVER`; `IDENTITY_IMAGE` con solo «immagine»
  → ASK; con `remembered_image=True` senza «identita» → ASK; conferma di un altro documento → ignorata dal runner.
- Gettone di conferma: task con conferma → riavvio simulato (`recover_interrupted`), `requeue` e nuovo tentativo su
  `TransportError` → nessun invio al cloud; il gettone si legge una volta sola; mai nel `Task.payload`.
- `run_role(images=[...])` senza `data` o con `data` di tipo testo → `ValueError`, nessuna chiamata cloud; `images=[]` ok.
- `lettore_foto` senza `chosen_at` con catena locale+cloud → il cloud non riceve nulla; scelta locale + locale fermo →
  nessuna chiamata cloud (`fallback="solo_locali"`); `activate` azzera `chosen_at`; utente normale: `first-choice` vuoto.
- Migrazione: `Document.cloud_image_ok` NULL nelle righe esistenti non esiste (`server_default` false); `chosen_at` non
  riempito per i `RoleSetting` già presenti; `pending` basato su `chosen_at IS NULL`.
- Runner con il provider finto che **registra** testo e immagini ricevuti: catena locale+cloud con `IDENTITY_TEXT`
  senza conferma → il cloud non riceve nulla, `ConsentRequired`; con conferma → riceve testo senza nome, senza MRZ;
  `PERSONAL_IMAGE` cloud senza conferma → nessuna immagine nel messaggio; `PUBLIC_IMAGE` → immagine presente.
- Contratto dei provider: ogni adattatore dichiara `accepts_images`; Anthropic converte `image_url` nel blocco `image`
  (test sul corpo della richiesta con `httpx.MockTransport`).
- Contratto AST: nessun chiamante passa `local_models_only` tranne `extract_ai._read_local`; nessun `local_only=` rimasto.
- Documenti: caricamento di una foto d'identità finta con il Lettore di foto su un cloud finto → zero chiamate,
  documento «da confermare»; foto di un attestato finto → al cloud solo testo; Salute → analizzata; Revisore → niente
  identità (anche per `detect_identity`); rotta `analyze` con 409 dallo stato salvato (nessun OCR nella richiesta) e lavoro avviato con conferma;
  `cloud_image_ok` ricordato solo per i documenti non d'identità; con categoria vuota e con OCR vuoto: stato
  `da_confermare`, `document.analyze` non inoltrato, Analista e Revisore non chiamati; categoria «identita» scelta
  dall'utente rispettata; `ConsentRequired` non inghiottita da `vision.read_image`; documento nel dubbio + conferma + Analista finto con
  `category: null` (e con una categoria diversa da `identita`) → stato `identita`, `doc.text` vuoto, Revisore senza
  input; testo analizzato con `detect_identity` vero e categoria vuota → scartato dal Revisore.
- «È un documento d'identità?» (P4-bis, `tests/documents/test_identity_answer.py`): Sì e nessuna risposta →
  identità, testo tolto; No → categoria dell'Analista o «altro», testo pseudonimizzato al cloud e conservato,
  proposte create; No senza «immagine» → nessuna immagine, con «immagine» una volta sola; No su un documento con la
  MRZ → ignorato; No senza la conferma d'invio → 409, nulla salvato; la risposta di un documento non vale per un
  altro; Revisore con «non identità» → testo letto, senza → scartato; migrazione 0102 con le righe esistenti a falso.
- Scelta iniziale: `GET /ai/first-choice` vuoto senza provider; scelta salvata → `chosen_at`; senza scelta il
  Lettore di foto resta sul PC.
- Fonti: scelta per sito con l'Estrattore su un cloud finto (scelta fatta) → la pagina va al cloud pseudonimizzata;
  senza scelta → solo locale come oggi; non regressione: fonte senza `modello_locale` e senza scelta iniziale → legge con
  il cloud come oggi.
- Ogni test di comportamento ha la variante con i campi vuoti (§8).
- E2E: un caso nella pagina Documenti (finestra di conferma, «Annulla» non avvia nulla) con il provider finto.

## 10. Riuso
Nulla di esterno: non serve. Tutto c'è già nel progetto:
- `privacy/pseudonymize.py` e `privacy/recognizers.py` (pseudonimizzazione), `documents/identity.py` e
  `documents/mrz/` (riconoscimento e righe MRZ), `documents/classify.py` + `tipi.yaml`;
- `ai/catalog.py` (`vision`), `ai/reserve.py`, `RoleSetting` + `PUT /roles/{role}` + `RoleModelRow.tsx` (scelta e
  modifica del provider), `Onboarding/Wizard.tsx` (passo del giro iniziale);
- schema della conferma già usato per gli allegati d'identità (`applications/quick_apply.py:201`: stop con motivo,
  poi richiesta con gli id confermati);
- formato immagine dei messaggi di Anthropic: documentazione ufficiale, da rileggere nella tappa (mai a memoria).

## 11. Rischi
- **Salute al cloud (decisione 4):** la diagnosi arriva al provider; la pseudonimizzazione toglie solo chi è.
- **Identità non riconosciuta:** un'immagine d'identità letta male potrebbe passare per «documento qualunque»;
  difesa: §5.3 «nel dubbio è identità» e test con documenti finti fotografati male.
- **Testo dell'OCR al cloud senza immagine:** il Lettore di foto può solo correggere, non vedere; il guadagno è
  piccolo e c'è il rischio di «correzioni» inventate: procedura `solo_testo` con controllo che il testo non si allunghi
  oltre una soglia rispetto all'OCR.
- **Costo:** locandine e foto al cloud consumano credito; il freno è il budget mensile del collegamento (esistente).
- **Migrazione:** una colonna in `role_setting` e una in `document`, in una sola tappa (P2). L'ultima è la `0099`
  (`backend/searchjob/alembic/versions/0099_tetto_pagine_browser.py`) e J5 del piano JS e formati ha già prenotato la
  `0100`: **J5 tiene la `0100`, P2 prende la `0101`** (`0101_provider_liberi.py`) e parte dopo l'unione di J5; il
  `down_revision` è la testa del momento. `cloud_image_ok` ha `server_default` false (nessun NULL nelle righe
  esistenti); `chosen_at` resta NULL per i `RoleSetting` esistenti.
