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

| R6-1 | Un test backend che impagina un PDF (Chromium) è partito con Ollama acceso (errore J2-9, mai browser e Ollama insieme) | Medio | R6 | Prima di ogni file di test che chiama `html_to_pdf`/`generate_cv`, `tasklist \| findstr -i ollama`; se è acceso, `ollama ps`, e se non genera si spegne, poi si riaccende [scritta: nessun controllo sa cosa fa un test dentro] |
| R6-2 | Nel contesto di un modello Jinja una chiave chiamata `items` faceva leggere `x.items` come il metodo del dizionario: «'builtin_function_or_method' object is not iterable» | Banale | R6 | Le chiavi di un dizionario passato a un modello non hanno il nome di un metodo di `dict` (`items`, `keys`, `values`, `get`): `rows` [controllata da `backend/tests/cv/test_r6_sections.py::test_extra_sections_render_in_every_style`] |
| R6-3 | Un `useMutation` messo dopo i `return` anticipati di `Studio` (cv.tsx) rompeva le regole degli hook: lo ha fermato biome, non il test | Banale | R6 | Tutti gli hook di un componente stanno prima del primo `return` anticipato; le funzioni normali (non hook) possono stare dopo [scritta: lo ferma biome in locale, ma nessun test lo verifica] |
| R6-4 | Il worktree non ha `.venv` né `node_modules`: `uv run` in un worktree ricrea l'ambiente e un collegamento verso la cartella principale è vietato dall'hook | Banale | R6 | In un worktree si usa il Python della cartella principale con `PYTHONPATH=<worktree>/backend` (controllare che `searchjob.__file__` punti al worktree) e `bun install --frozen-lockfile` nel frontend del worktree [scritta: nessun controllo sa quale `searchjob` viene importato] |
| R6-5 | Ho scritto la sezione R6 del registro con riga di intestazione della tabella e con una regola che citava solo una configurazione: la CI «Documenti» è andata rossa | Banale | R6 | Nelle sezioni di `errori-ridisegno.md` si scrivono solo righe di voci (niente intestazione) e si lancia `py -3 -I scripts/controlla_errori.py` prima del push [controllata da `scripts/controlla_errori.py`] |
| R6-6 | Cambiata la disposizione della pagina CV, un E2E di un altro file (`grafica-rimandate.spec.ts`, anteprima larga più di 500 px) è andato rosso in CI: lo avevo cercato solo per testo, non per `data-testid` | Banale | R6 | Prima della PR si cerca in tutti gli E2E anche il `data-testid` e la misura di ciò che si sposta (`grep -rn "anteprima-cv" frontend/tests`) [scritta: nessun controllo sa quali E2E misurano un elemento] |
| R6-7 | La guardia di fedeltà di «Rendi più concreto» guardava solo i numeri in cifre: numeri in lettere («centoventi», «oltre cento»), patenti e premi inventati passavano anche con una risposta vaga; trovato dal critico, non dai test | Grave | R6 | Una guardia di fedeltà si prova con un provider finto che inventa in ogni forma (cifre, lettere, quantità vaghe, fatti senza numeri) e una frase fedele che passa; la guardia entra in `scripts/mutazioni.py` [controllo: `backend/tests/cv/test_enrich.py` e `scripts/mutazioni.py`] |
| R6-8 | PR aperta con 4 errori di mypy nuovi (`**dict` passato a un modello, `-> dict` senza tipi, `Any` da Playwright): «Backend» rosso su Linux e Windows | Banale | R6 | Prima del push `mypy` sui file toccati [controllo: `scripts/mypy.sh`] |
| R6-9 | Finestra con un iframe: Radix mette il focus sull'iframe e Esc non chiude (i tasti dentro un iframe non arrivano alla pagina) | Banale | R6 | Un iframe di sola lettura in una finestra ha `tabIndex={-1}` e `pointer-events-none` [controllo: E2E «Ingrandisci» in `frontend/tests/cv-ridisegno.spec.ts`] |
| R6-10 | Due test di R4 (`test_dashboard.py`, `test_menu_counts.py`) alzavano la soglia globale (voto 9 e 10) senza rimetterla: secondo l'ordine dei test `test_search` e le notifiche contavano 0 annunci sopra soglia, rosso anche su `main` | Grave | R6 (da R4) | Un test che cambia un'impostazione globale (`AppSettings`) la ripristina con una fixture `autouse` [controllo: fixture `_keep_threshold` in `backend/tests/dashboard/test_dashboard.py` e `backend/tests/dashboard/test_menu_counts.py`] |

## R7

## R8

## R9

## R10
