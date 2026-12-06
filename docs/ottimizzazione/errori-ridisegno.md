# Errori del ridisegno variante F

Piano: `docs/superpowers/plans/2026-12-06-ridisegno-variante-f.md`. Ogni tappa scrive solo sotto la sua
intestazione, così le PR in parallelo non toccano le stesse righe. Stesse colonne di `errori.md`, numero libero;
R10 li riunisce con `py -3 -I scripts/riunisci_errori.py`.

Colonne: `| # | Errore | Gravità | Fase/Task | Regola applicata |`.

## R1

| R1-1 | Un test controllava un numero di riga fisso di `index.css` (`anti-ai.test.ts`): riscrivere il blocco dei token lo ha spostato e il test è andato rosso | Banale | R1 | Dopo aver cambiato un file di stile, cercare nei test il suo nome con il numero di riga (`grep -rn "index.css:" frontend/tests`) prima del push [scritta: nessun controllo automatico può sapere quali test citano un file di stile] |
| R1-2 | Il piano chiedeva schermate prima/dopo nel browser, ma con Ollama acceso non si possono fare (J2-9): la prova è rimasta fuori dalla PR | Medio | R1 | La regia spegne Ollama prima di dare la tappa che chiede schermate, o scrive nell'incarico che le fa lei [scritta: dipende dallo stato del PC della regia, non dal codice] |

## R2

| R2-1 | Un modulo nuovo con il proprio `api.py` (che importa `searchjob.api.deps`) e un import di `profiles.proposals` da un altro modulo hanno fatto salire il cricchetto dei confini (160 su 159): `test_boundaries` rosso al primo giro | Banale | R2 | Le rotte di un modulo nuovo stanno in `api/routes/<modulo>.py` (lo strato `api/` è escluso dal conto); un dato di un altro modulo si legge da una funzione esposta nel suo `__init__.py` (`profiles.pending_proposals`), mai da un suo file interno [controllata da `tests/test_boundaries.py`] |
| R2-2 | Un E2E scriveva con `keyboard.type` subito dopo Ctrl+K: la palette si scarica al primo uso e le lettere andavano perse (palette aperta ma vuota) | Banale | R2 | Dopo Ctrl+K si scrive con `fill` sul campo (aspetta che esista), mai con `keyboard.type` [scritta: nessun controllo sa quale componente è pigro] |
| R2-3 | Un E2E cliccava due link di pagina di seguito aspettando solo l'indirizzo: la prima navigazione veniva interrotta dalla seconda, non arrivava mai e non entrava tra le «pagine recenti» (sul runner lento falliva a giri alterni) | Medio | R2 | Prima del clic successivo si aspetta il titolo della pagina appena aperta (`getByRole("heading")`), non solo l'URL [scritta: nessun controllo vede una navigazione interrotta] |

## R3

| R3-1 | Cambiare il predefinito di una impostazione (esperimenti A/B da acceso a spento) ha reso rossi i test che contavano su quel predefinito senza dirlo (`test_experiments`) | Banale | R3 | Dopo aver cambiato il valore di serie di un campo, cercare nei test il suo nome (`grep -rn "<campo>" backend/tests`) e far dichiarare a ogni test il valore che gli serve invece di fidarsi del predefinito [scritta: nessun controllo sa quali test lo danno per scontato] |
| R3-2 | Il lint dei colori (`colori.mjs`) rifiuta `color-mix(`, `oklch(` e `--acc` fuori dai componenti «scala», e `anti-ai.test.ts` rifiuta `shadow-[`: un componente nuovo con ombre e tinte scritte in classi arbitrarie è rosso due volte | Banale | R3 | Le composizioni di colore e ombra si scrivono una volta in `styles/tokens.css` (`--sh-*`, `--zt*`, `--sel`) e i componenti usano `shadow-<nome>` o `var(--…)` [controllata da `colori.mjs --conta` e `anti-ai.test.ts`] |
| R3-3 | Un valore che cambia unità (voto 1-10 al posto del punteggio 0-100) con lo stesso nome (`score_threshold`) fa sbagliare chi lo legge senza convertire: 5 punti del backend e 1 del frontend lo confrontavano con il punteggio | Grave | R3 | Un campo che cambia unità si converte con una funzione sola (`jobs/vote.py::min_score_for_vote`) in ogni punto che lo legge, con un test al confine (74 punti = voto 7, 75 = voto 8) [controllata da `backend/tests/settings/test_app_settings.py::test_threshold_is_a_vote_not_a_score` e `frontend/tests/unit/componenti-r3.test.tsx`] |
| R3-4 | `screenshot.mjs` suppone la schermata di accesso, ma con l'utente unico (`multi_user` spento) l'app entra da sola e `email-input` aspetta 30 s | Banale | R3 | Per le schermate in utente unico si usa uno script di cattura che apre le pagine senza passare dall'accesso [scritta: lo script non è ancora adattato] |
| R3-5 | Un helper nuovo (`jobs/vote.py`) importato dai moduli vicini per percorso interno ha fatto salire il cricchetto dei confini (163 su 159): rosso in CI, che in locale non avevo eseguito | Banale | R3 | Un helper pubblico di un modulo si esporta dal suo `__init__.py` e gli altri importano `from searchjob.<modulo> import Nome`; dopo aver aggiunto un import tra moduli si lancia `tests/test_boundaries.py` [controllata da `backend/tests/test_boundaries.py`] |
| R3-6 | Spostare il selettore del profilo nella barra laterale lo ha tolto dalla vista sul telefono (la barra è un cassetto chiuso): un E2E lo cercava per etichetta e andava in timeout | Medio | R3 | Un controllo che passa dalla testata alla barra laterale resta raggiungibile anche dove la barra è chiusa (in testata sotto 768 px, uno solo alla volta); si prova con gli E2E del telefono [controllata da `frontend/tests/profile-manual.spec.ts`] |

## R4

| R4-1 | All'inizio ho creato il branch con `git checkout -b` nella cartella principale (`C:\Users\volob\Desktop\SearchJob`) invece che nel worktree: la cartella usata da script di stato e altri agenti era rimasta su un branch di lavoro | Medio | R4 | Il primo comando di una tappa è `git worktree add .claude/worktrees/<nome> -b <branch> origin/main`; `git checkout -b` non si usa mai nella cartella principale, e prima di ogni git `git rev-parse --show-toplevel` deve dire il worktree [scritta: nessun controllo sa in quale cartella sta lavorando l'agente] |
| R4-2 | «Le mie azioni» aperto subito dopo «Salva» era vuoto: l'elenco si rileggeva ogni 60 s e la riga nuova non c'era (visto dall'E2E, non dai test unitari) | Medio | R4 | Chi scrive nel registro (salvataggio, Annulla) invalida `[K.userActions, profilo]` subito dopo, non aspetta il giro del timer [controllata da `frontend/tests/annunci-r4.spec.ts`] |
| R4-3 | Cambiato il nome accessibile del voto in lista («Affinità 87 su 100» → «Voto 9 su 10, Ottimo») un E2E vecchio (`jobs.spec.ts`) lo cercava ancora: rosso al primo giro | Banale | R4 | Prima di cambiare un'etichetta o un nome accessibile si cerca il testo vecchio in `frontend/tests` (`grep -rn "<testo>" frontend/tests`), non solo nei test unitari [scritta: nessun controllo sa quali E2E leggono un nome] |
| R4-4 | Un file di test backend nuovo con la prova «via rotta» in fondo, dopo test che chiedono solo `db`, ha dato l'errore di chiusura «no such table: user» (errore 332 già noto) | Banale | R4 | Nei file di test nuovi il primo test chiede `client` (la prova via rotta va per prima), poi quelli che usano solo `db` [controllata da `backend/tests/dashboard/test_menu_counts.py`, in ordine] |
| R4-5 | Un `role="separator"` su un `<li>` dell'elenco è stato rifiutato da biome (a11y: `li` non interattivo con ruolo interattivo) | Banale | R4 | Un separatore dentro una lista è un `<li>` con testo e `data-testid`, senza ruolo scritto a mano [scritta: lo ferma biome in locale, ma non esiste un test che lo verifichi] |

## R5

## R6

## R7

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| R7-1 | Un E2E nuovo cercava `getByRole("button", { name: "Annulla" })` su tutta la pagina: l'avviso e un pulsante della pagina si chiamano uguale, errore di «strict mode» al primo giro | Banale | R7 | Il pulsante di un avviso si cerca dentro `getByRole("region", { name: /Notifications/ })`, mai sulla pagina intera [scritta: nessun controllo sa quali nomi si ripetono] |
| R7-2 | `NumberField` delle Preferenze non conosceva i limiti del server: «6 giorni in ufficio» (massimo 5) lasciava il salvataggio automatico in errore 422 per sempre | Medio | R7 | Ogni campo numerico con un limite sul server ha `min`/`max` nel campo: fuori limite non si salva e il motivo compare sotto il campo [controllata da `test_preferences_abroad.py` per i limiti del server; il campo, da `profile-r7.spec.ts`] |
| R7-3 | La cancellazione con Annulla è un'attesa nell'interfaccia: chiudere la pagina durante gli 8 secondi avrebbe perso la richiesta di cancellare | Medio | R7 | Un'azione in attesa di Annulla parte subito alla chiusura della pagina (`pagehide`) e un secondo clic non ne avvia due [controllata da `elimina-con-annulla.test.ts` per il doppio clic; `pagehide` non ha un test] |
| R7-4 | Il campo «Valuta degli stipendi» era controllato dal valore già validato (3 lettere, altrimenti vuoto): scrivendo la prima lettera il campo si svuotava e non si riusciva a scrivere un codice | Grave | R7 | Un campo di testo non si lega a un valore filtrato dalla validazione: o un menu con i valori ammessi (qui EUR, CHF, GBP, USD) o un testo locale che salva solo quando è valido [controllata da `profile-r7.spec.ts` «la valuta è un menu» e da `prefs-r7.test.tsx`] |
| R7-5 | «Annulla» premuto dopo che la cancellazione era già partita faceva ricomparire il documento (che il server aveva già tolto), e l'avviso restava | Medio | R7 | Un'azione con attesa e Annulla ha uno stato «partita»: da lì Annulla non fa niente e l'avviso si toglie [controllata da `elimina-con-annulla.test.ts`] |
| R7-6 | Alla chiusura della pagina la cancellazione partiva con axios (XHR), che il browser interrompe: la richiesta si perdeva | Medio | R7 | Ciò che deve partire in `pagehide` usa `fetch` con `keepalive: true` [controllata da `elimina-con-annulla.test.ts` con un `fetch` finto] |
| R7-7 | `CsvField` usava `defaultValue` senza chiave: le preferenze arrivate in ritardo non comparivano nel campo e un salvataggio dopo la modifica le cancellava | Medio | R7 | Un campo non controllato ha una `key` legata al valore caricato [controllata da `prefs-r7.test.tsx`] |
| R7-8 | `dismiss` dei suggerimenti accettava qualunque id e senza limite: `learned` poteva crescere all'infinito con id inventati | Medio | R7 | Un elenco che il client può far crescere ha un tetto, e un id si accetta solo se è tra quelli correnti [controllata da `test_improvements.py`; il controllo del proprietario è in `GUARDS` di `mutazioni.py`] |
| R7-9 | Nove E2E aspettavano un titolo di pagina uguale al nome del profilo (`newProfile`): cambiata la testata in «Profilo» sono caduti tutti insieme | Banale | R7 | Gli E2E aspettano un elemento dedicato (`profilo-nome`), mai il testo di un titolo che il design può cambiare [controllata da `profile-r7.spec.ts`] |

## R8

| R8-1 | Il canale di una candidatura fatta fuori (`fuori:passaparola`, codice del server) compariva così nell'elenco delle Candidature: lo ha mostrato la schermata, nessun test lo copriva | Medio | R8 | Un codice con prefisso del server passa sempre da una funzione che lo scrive a parole prima di arrivare in pagina [controllata da `candidature-r8.test.tsx`, «Canale di una candidatura fatta fuori»] |
| R8-2 | L'annuncio creato per segnare una candidatura fatta fuori compariva tra gli Annunci e nei numeri del Pannello: sette elenchi filtrano `Job.source != "spontanea"` ciascuno per conto suo | Medio | R8 | Una fonte nuova di annunci che non sono da valutare va aggiunta a **tutti** i filtri `Job.source` (`grep 'Job.source !='`); oggi è provato solo l'elenco degli Annunci [`test_r8_candidature.py`], gli altri sei li prova la CI con i loro test |
| R8-3 | Nei test con happy-dom un campo non reagiva a `input`: React ricade su «fuoco + keyup» perché `oninput` non è dichiarato | Banale | R8 | Per scrivere in un campo nei test si usa il setter nativo con `focus()` e poi `keyup` (come `dati-grezzi.test.tsx`); le linguette di Radix si attivano con `mousedown`, non con il clic [`candidature-r8.test.tsx`] |
| R8-4 | Il worktree non può avere giunzioni verso la cartella principale (hook): per la schermata «prima» serviva un secondo checkout di `main` con il suo `bun install` | Banale | R8 | Le schermate «prima» si fanno con un worktree di `origin/main` fuori da `.claude/worktrees/`, con `bun install` proprio, e il backend con `FRONTEND_HOST` della porta in uso (un'origine sola nel CORS) |

## R9

## R10
