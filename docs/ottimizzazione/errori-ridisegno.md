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

| R5-1 | Il flusso in diretta degli eventi di ricerca controllava il proprietario dentro il generatore: lo stato 200 era già partito e un altro utente riceveva un flusso vuoto invece di 404 | Grave | R5 | Un flusso SSE controlla il proprietario in una dipendenza della rotta (`dependencies=[Depends(...)]`), prima che parta la risposta [controllata da `backend/tests/jobs/test_ricerche_r5.py` e dalla mutazione «errori-r5» in `scripts/mutazioni.py`] |
| R5-2 | Due gruppi di rotte con lo stesso tag davano metodi doppi nel client generato (`searchesSearchEstimate2`): ogni chiamata dal frontend andava riscritta | Banale | R5 | Un router incluso in un altro non ha tag propri se il router padre li ha già; dopo ogni rotta nuova si rigenera il client e si cerca `2(` nei nomi dei metodi [scritta: nessun controllo vede i nomi doppi] |
| R5-3 | Cancellando un componente (`SavedSearchTabs.tsx`) è rimasto un import in un file che non c'entrava (`TopJobs.tsx` prendeva `newLabel`): rosso al primo giro del lint | Banale | R5 | Prima di cancellare un file si cerca il suo nome in `frontend/src` e `frontend/tests` (`grep -rn "<NomeFile>" frontend`) e gli export usati altrove si spostano prima [scritta: lo vede `tsc` in CI, ma nessun test dice di cercare prima] |
| R5-4 | `git add -A` ha preso `frontend/.tanstack/` (file temporaneo del router) e l'ho tolto con un secondo commit | Banale | R5 | Si aggiungono sempre i percorsi (`git add frontend/src frontend/tests backend docs scripts`), mai `-A` o `.`; dopo `git add` si guarda `git status --short` [scritta: la cartella non è nel `.gitignore`] |
| R5-5 | `ollama ps` accende il servizio se è spento: dopo averlo fermato per le schermate è ripartito e un E2E sarebbe girato con Ollama acceso | Medio | R5 | Per sapere se Ollama è acceso si usa `tasklist \| findstr -i ollama`, mai `ollama ps`; a fine lavoro lo si riaccende una volta sola e si controlla con `ollama list` [scritta: dipende dal PC della regia] |
| R5-6 | Lo script di schermate cancellava le attività dal database ma l'app mostrava ancora «Ricerca rimandata»: l'attività era stata creata dall'app stessa e un'attività finita resta in elenco 2 minuti | Banale | R5 | Per riportare lo stato pulito si usa la rotta dell'app (`POST /tasks/{id}/stop`) e si aspettano i 2 minuti, non si tocca il database [scritta: riguarda solo gli script di cattura] |
| R5-7 | Aggiunto un argomento a `run_search` e a `_pipeline`: quattro test di altri file che li sostituiscono con funzioni a 2-3 argomenti sono andati rossi in CI (non li avevo lanciati in locale) | Medio | R5 | Prima di cambiare la firma di una funzione si cerca chi la sostituisce nei test (`grep -rn "monkeypatch.setattr(.*<nome>" backend/tests`) e la si chiama come prima quando il parametro nuovo non serve [scritta: nessun controllo sa quali test sostituiscono una funzione] |
| R5-8 | Toccando un file Python già con errori di tipo, ho lasciato 3 errori nuovi di mypy (variabile `job` riusata, `dict` senza argomenti, `**dict` in un modello): `check.sh` rosso | Banale | R5 | Dopo aver toccato un file backend si lancia `scripts/mypy.sh` su quel file e gli errori non crescono [controllata da `scripts/mypy.sh`] |
| R5-9 | Un E2E (G23) leggeva il colore di fondo appena la pagina compariva, a metà di una transizione: rosso a giri alterni in CI | Banale | R5 | Un test che confronta colori aspetta che due letture di fila coincidano, non legge subito dopo `waitFor` [scritta: dipende dai tempi del runner] |

## R6

## R7

## R8

## R9

## R10
