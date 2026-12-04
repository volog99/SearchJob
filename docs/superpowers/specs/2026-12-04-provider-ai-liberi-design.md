# Provider AI liberi — design

**Stato:** in attesa di approvazione dell'utente (04/12/2026). Decisioni prese dall'utente il 04/12/2026 (§2), da non
ridiscutere. Piano: [`../plans/2026-12-04-provider-ai-liberi.md`](../plans/2026-12-04-provider-ai-liberi.md).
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
| `ai/providers/anthropic.py:32` | i messaggi passano così come sono: le parti `image_url` (formato OpenAI) non sono valide per Anthropic | L'adattatore converte le immagini nel blocco `image` di Anthropic; `claude_cli` (abbonamento) dichiara che non accetta immagini. Contratto: ogni provider dichiara `accepts_images` |
| `documents/vision.py:51-60` `read_image(local_only=True)` | foto e scansioni lette solo da un modello sul PC con la visione | Il chiamante dice che dato è (`Data`, §4): locandina = immagine pubblica; foto di un documento = immagine personale o d'identità. La politica fa il resto |
| `roles/lettore_foto/role.yaml:5` | «solo con un modello AI sul PC, con la visione» | Descrizione nuova; procedura `solo_testo` per quando riceve solo il testo dell'OCR: corregge gli errori evidenti, non aggiunge nulla |
| `documents/ingest.py:129-132, 145-176` `_read_with_local_ai`, `_read_pages_with_local_ai` | AI locale per foto e PDF scansionati | Stessa logica con il provider scelto; con un provider cloud al cloud va il testo dell'OCR pseudonimizzato; se il documento può essere d'identità non parte nulla in automatico (§5.3). `read_method` `ai_locale` → anche `ai_testo`/`ai_immagine` |
| `jobs/sources/recipe_page.py:114, 125` `_with_local_model` | lettura per sito con `local_only=True` fisso | Lettura con l'Estrattore e il suo provider; solo locale finché la scelta iniziale manca (§6) |
| `jobs/sources/extract_ai.py:107, 126, 213-233` | `local_turn(local_only=)`; `_read_local` a finestre con `local_only=True`; ripiego vietato con la scelta per sito | `local_turn` usa la scelta iniziale; `_read_local` resta sui modelli del PC per una ragione **tecnica** (formato a finestre di NuExtract con `previous_output`), con parametro rinominato `local_models_only` (§4.4); ripiego con la catena normale anche per la scelta per sito |
| `jobs/find_sources.py:307` | `local_only` dalla chiave `modello_locale` della fonte | Come `recipe_page` |
| `jobs/manual.py:187`, `jobs/sources/extract_ai.py:174` `scan_reader` | locandine e PDF scansionati degli annunci solo con la visione sul PC | Immagine pubblica: va anche al cloud, senza conferma (decisione 5) |
| `api/routes/sources.py:89-92` + `frontend/src/components/Sources/LocalReadingSwitch.tsx` | interruttore «Leggi con il modello locale» | «Leggi con l'AI invece della ricetta», con il provider dell'Estrattore scritto accanto e un link alle impostazioni. Campo API `local_reading` → `ai_reading`; la chiave salvata `modello_locale` resta (nessuna migrazione dei dati), costante rinominata `AI_READING` |
| `documents/models.py:9` `SENSITIVE = ("identita", "salute")` | identità e salute mai all'AI | `SENSITIVE = ("identita",)`: la salute è libera (decisione 4) |
| `checks/rules.py:110` Revisore | esclude identità e salute | Esclude solo l'identità (ruolo automatico: non può chiedere conferma, §5.2) |
| `profiles/proposals.py:76` `analyze_document` | documento sanitario: nessuna AI | Analizzato come gli altri; nessuna rianalisi automatica dei documenti già caricati (pulsante «Analizza di nuovo») |
| `documents/identity.py`, `documents/classify.py` | identità riconosciuta sul PC (MRZ, parole), mai all'AI | Il riconoscimento resta sul PC e **viene prima** di qualunque invio (§5.3); `classify.sensitive` (da `tipi.yaml`) resta come etichetta, non blocca più |
| `frontend/src/components/Profile/documentKind.ts:36` | «Salute (solo sul PC)» | «Salute» |
| `frontend/src/components/Profile/UploadSummaryDialog.tsx:46-48` | «Letto con l'AI locale» | Nome del provider e «solo testo» o «immagine» |
| `ai/reserve.py`, `ai/models.py:28` `RoleSetting`, `api/routes/ai_settings.py:173`, `Settings/RoleModelRow.tsx` | riserva per ruolo, `solo_locali` facoltativo | Invariati; `RoleSetting` guadagna `chosen_at` (§6) |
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
    document_id: uuid.UUID

@dataclass(frozen=True)
class Route:
    verdict: Verdict
    pseudonymize: bool            # sempre True verso il cloud
    ask: Literal["identita", "immagine"] | None = None   # cosa chiedere se verdict == ASK

def route(data: Data, *, local: bool, consent: Consent | None = None,
          remembered_image: bool = False) -> Route
```

### 4.2 Tabella (l'unica fonte della regola)
| Dato | Modello sul PC | Provider cloud |
|---|---|---|
| `PUBLIC_TEXT`, `PERSONAL_TEXT` | invia | invia, pseudonimizzato |
| `IDENTITY_TEXT` | invia | con `Consent("identita")` invia, pseudonimizzato e senza MRZ; senza: `ASK identita` |
| `PUBLIC_IMAGE` | invia | invia l'immagine (il testo che la accompagna resta pseudonimizzato) |
| `PERSONAL_IMAGE` | invia | con `Consent("immagine")` o `remembered_image`: immagine; senza: `SEND_TEXT_ONLY` (testo dell'OCR pseudonimizzato) |
| `IDENTITY_IMAGE` | invia | con `Consent("identita")`: `SEND_TEXT_ONLY`; con `Consent("identita")` + `Consent("immagine")` nella stessa richiesta: immagine; senza: `ASK identita` |
| `OBLIGATIONS` | mai | mai |

`route` non legge il database né l'ora: riceve tutto come argomenti, così i test coprono ogni cella.

### 4.3 Uso nel runner
`run_role(..., data: Data = Data.PERSONAL_TEXT, consent: tuple[Consent, ...] = (), remembered_image: bool = False,
images=...)`. Per ogni modello della catena: `route(data, local=is_local(conn), ...)`.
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

## 5. Conferme
### 5.1 Dove si chiede
Solo dopo un clic dell'utente, mai da un lavoro in background:
- **Documenti** (Profilo → Documenti): pulsante «Leggi con l'AI» sul documento letto male o non analizzato. Se il
  provider del Lettore di foto (o dell'Analista) è sul PC parte subito; se è cloud si apre la finestra di conferma.
- **Rotta:** `POST /documents/{id}/analyze` accetta un corpo facoltativo `{"consent": ["identita"|"immagine"],
  "remember_image": bool}`; senza conferma necessaria il corpo vuoto funziona come oggi. La rotta risponde 409
  `{"ask": "identita"|"immagine", "provider": "<nome>"}` se serve una conferma e non c'è (nessun lavoro avviato).
- La conferma viaggia nel `payload` del lavoro (`tasks.submit`) e vale solo per quella esecuzione: un nuovo tentativo
  automatico dopo un riavvio la perde e il documento torna a «da confermare».

### 5.2 Cosa si ricorda
| Conferma | Opzioni nella finestra | Ricordo |
|---|---|---|
| Documento d'identità (testo o immagine) | «Annulla» · «Invia solo questa volta» | **Mai**: nessun «ricorda», nessun campo salvato; ogni lettura chiede di nuovo |
| Immagine intera di un altro documento | «Solo il testo (consigliato)» · «Immagine, solo questa volta» · «Immagine, sempre per questo documento» | Solo per quel documento: `Document.cloud_image_ok` (colonna nuova); si toglie dal menu del documento |

La finestra dice in chiaro cosa parte e verso chi: «Il testo della carta d'identità, senza nome, codici e righe MRZ,
andrà a Claude (Anthropic, cloud)». Per l'immagine intera: «L'immagine contiene i tuoi dati in chiaro: la
pseudonimizzazione vale solo per il testo».

I ruoli automatici (Analista documenti all'arrivo, Revisore del profilo) non chiedono mai: escludono l'identità come
oggi. Così la decisione 3 resta vera anche quando nessuno guarda lo schermo.

### 5.3 Prima di ogni invio di un documento dell'utente
1. OCR sul PC come oggi (Tesseract).
2. **Riconoscimento d'identità sul PC prima dell'AI:** categoria scelta dall'utente, `detect_identity`, MRZ, parole di
   `tipi.yaml` sulla categoria `identita`. **Nel dubbio è identità:** se l'OCR è troppo incerto per escluderlo (testo
   sotto la soglia di `vision.needs_help` e nessun tipo riconosciuto), con un provider cloud non parte nulla in
   automatico e il documento resta «da confermare» con il pulsante.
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
- **Cosa si ricorda:** la scelta scrive il `RoleSetting` del ruolo (stesso `PUT /roles/{role}` di oggi, nessuna rotta
  nuova per salvare) e `RoleSetting.chosen_at` (colonna nuova). Si cambia in Impostazioni → AI (`RoleModelRow`), come
  ogni ruolo. Nota: per l'Estrattore la scelta vale anche per le pagine lette senza ricetta, perché il ruolo è uno.
- **Finché non si sceglie:** resta il comportamento di oggi (solo modelli sul PC, stesso errore con un testo nuovo:
  «Scegli con quale AI leggere le foto: Impostazioni → AI»). Nessuna funzione passa al cloud senza la scelta.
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
- **Catena mista** (locale + cloud): la politica decide modello per modello; il locale può ricevere ciò che il cloud
  non riceve senza conferma.
- **Modello cloud senza visione** per il Lettore di foto: con `SEND_TEXT_ONLY` va bene; per una locandina si salta.
- **Abbonamento Claude (CLI):** testo sì, immagini no (`accepts_images = False`).
- **Budget mensile esaurito:** come oggi, il modello si salta; le locandine al cloud contano nel budget.

## 9. Test (TDD, provider finti in `backend/tests/fakes/`, nessun token)
- `tests/privacy/test_destination.py`: ogni cella della tabella §4.2 (7 dati × locale/cloud × con/senza conferma);
  `OBLIGATIONS` mai; `pseudonymize=True` per ogni verdetto cloud diverso da `NEVER`.
- Runner con il provider finto che **registra** testo e immagini ricevuti: catena locale+cloud con `IDENTITY_TEXT`
  senza conferma → il cloud non riceve nulla, `ConsentRequired`; con conferma → riceve testo senza nome, senza MRZ;
  `PERSONAL_IMAGE` cloud senza conferma → nessuna immagine nel messaggio; `PUBLIC_IMAGE` → immagine presente.
- Contratto dei provider: ogni adattatore dichiara `accepts_images`; Anthropic converte `image_url` nel blocco `image`
  (test sul corpo della richiesta con `httpx.MockTransport`).
- Contratto AST: nessun chiamante passa `local_models_only` tranne `extract_ai._read_local`; nessun `local_only=` rimasto.
- Documenti: caricamento di una foto d'identità finta con il Lettore di foto su un cloud finto → zero chiamate,
  documento «da confermare»; foto di un attestato finto → al cloud solo testo; Salute → analizzata; Revisore → niente
  identità; rotta `analyze` con 409 senza conferma e lavoro avviato con conferma; `cloud_image_ok` ricordato solo
  per i documenti non d'identità.
- Scelta iniziale: `GET /ai/first-choice` vuoto senza provider; scelta salvata → `chosen_at`; senza scelta il
  Lettore di foto resta sul PC.
- Fonti: scelta per sito con l'Estrattore su un cloud finto (scelta fatta) → la pagina va al cloud pseudonimizzata;
  senza scelta → solo locale come oggi.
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
- **Migrazione:** una colonna in `role_setting` e una in `document`, in una sola tappa, mai insieme a quella di J5
  del piano JS e formati.
