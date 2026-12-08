# Collaudo di Carlo — piano

> **Per gli agenti:** la regia prova le funzioni dall'interfaccia; le correzioni vanno a `esecutore-tappa` in un
> worktree (una PR per gruppo di difetti), poi a `revisore-pr`. Le righe da spuntare sono nell'inventario.

**Obiettivo:** provare con dati reali TUTTE le funzioni, i tasti e i lavori di SearchJob come farebbe il capo, prima
del suo collaudo; correggere i difetti trovati; consegnare al capo una guida per pagina.

**Inventario:** [`2026-12-05-collaudo-carlo-inventario.md`](2026-12-05-collaudo-carlo-inventario.md), generato da
`docs/collaudo/voci.json` (tre fonti: spec e prove, rotte API e lavori, componenti React). Una riga per cosa da provare, con id
stabile (`PROF-03`): 892 righe in 16 gruppi, di cui 6 tolte (33 INVIO, 39 CANC, 6 «promessa non trovata», 17 «solo API»); differenze di B0 in [`2026-12-05-collaudo-carlo-differenze.md`](2026-12-05-collaudo-carlo-differenze.md).
Dati: voci in `docs/collaudo/voci.json`, esiti nel registro della finestra di collaudo (scritti con
`scripts/collaudo.py`); [`2026-12-05-collaudo-carlo-checklist.json`](2026-12-05-collaudo-carlo-checklist.json) è
l'origine storica (campo `stato`: «da fare»,
«✅», «❌», «⏸», «tolta»; `nota` senza dati personali). Checklist live: pagina claude.ai privata
https://claude.ai/artifact/NJU4HnSsNbcwPnmF8jmXVX, sorgente
[`2026-12-05-collaudo-carlo-pagina.html`](2026-12-05-collaudo-carlo-pagina.html) che legge `checklist.json` e
`meta.json` (`{"aggiornato","fase"}`); si ripubblica con lo stesso URL dopo ogni gruppo.

**Stato:** preparazione chiusa (C0a, C0c, C0d e C0b, PR #125, #130, #133 e quella di chiusura); la fase B
aspetta il via esplicito del capo, con B0 come primo passo (condizioni sotto).

**Checklist dentro SearchJob (decisione del capo, 05/12/2026):** la checklist sarà anche dentro SearchJob, nella
finestra di collaudo costruita dalla regia «finestra-collaudo»; la fase B scriverà gli esiti anche lì quando sarà
pronta.

## Scelte del capo (05/12/2026)
- Copia separata: cartella dati nuova solo per il collaudo; l'installazione del capo resta intatta.
- Documenti reali in `C:\Users\volob\Desktop\SearchJob-collaudo\documenti`; chiave API già inserita dal capo.
- ~~Azioni esterne verso annunci e aziende indicati dal capo~~ → sostituita (sotto, 05/12/2026).
- Chromium visibile (Playwright) con uno screenshot per passo; mouse e schermo veri solo fuori dal browser.

## Candidatura vera (decisione del capo, 05/12/2026, via Carlo)
Niente link dati a mano: è SearchJob a cercare l'offerta migliore e a candidarsi davvero.
1. Ricerca solo con SearchJob, nella copia separata, con le fonti online attive e il profilo costruito dai documenti
   veri del capo. Niente ricerche fuori dall'app.
2. **Criterio «la migliore per il profilo e per il capo come persona»**, in quest'ordine:
   (a) annuncio vero e ancora aperto (pagina raggiungibile, nessuna data di chiusura passata), azienda reale
   (sito o registro raggiungibile) e filtro anti-truffa superato: chi non passa è escluso;
   (b) preferenze del profilo dove presenti (zona e tempo di tragitto, contratto, orari, stipendio): una preferenza
   violata esclude; una preferenza vuota non esclude;
   (c) affinità di SearchJob (punteggio dell'app), poi a parità i requisiti dell'annuncio coperti dal CV vero.
   Le prime 5 con il motivo vanno in `esiti/G07/prime-5.md` (con il nome dell'azienda) e in forma anonima
   (settore, zona generica, punteggio, motivo) nella sezione «Prime 5» qui sotto e nella nota a Carlo.
3. Candidatura vera a UNA offerta, la prima classificata, con il percorso completo dell'app: CV e lettera generati,
   verifica di fedeltà superata, invio dal flusso dell'app. Se l'app sa solo preparare la bozza o aprire il link
   all'ATS, l'ultimo clic sul sito dell'azienda si fa con Playwright visibile e screenshot. Mai documenti d'identità
   allegati. Niente dati inventati: un campo obbligatorio senza valore nel profilo ferma tutto e si scrive a Carlo.
4. Registro degli invii in `SearchJob-collaudo\esiti\G09\invii.md`: offerta, azienda, cosa è partito, ora,
   screenshot. A Carlo solo il riepilogo.
5. Nella checklist pubblica le voci della ricerca e della candidatura sono senza nome dell'azienda né dati personali.

**Decisione di Carlo (05/12/2026):** le altre righe INVIO (spontanee, email di prova, invii dei lavori pianificati)
si provano con destinatario la casella del capo presente nel profilo della copia, mai scritta nel repo né nella
checklist. Verso le aziende parte solo l'unica candidatura vera. Senza casella nel profilo quelle righe restano ⏸.

### Prime 5 (si compila a fine G07, in forma anonima)
| # | Settore | Zona | Affinità | Motivo |
|---|---|---|---|---|

## Condizioni per partire (fase B) — decisione del capo, 05/12/2026
La fase B parte **solo con il via esplicito del capo**, che arriva quando sono chiusi il ridisegno grafico
dell'interfaccia (altra sessione del capo) e i blocchi di Carlo `difetti-p5` e `fonti-mappa-2`. Dopo questo collaudo
il capo fa il suo. Valgono anche se la sessione si interrompe:
1. Ok di Carlo a questo piano e via esplicito del capo.
2. Ridisegno grafico, `difetti-p5` e `fonti-mappa-2` uniti a `main` (oggi aperte #104, #109, #115).
3. Documenti nella cartella (oggi è vuota).
4. Fonti online attive nella copia (provate in G06) e profilo costruito dai documenti veri (G02–G03).

## Ambiente della copia separata
- Dati: `SEARCHJOB_DATA_DIR=C:\Users\volob\Desktop\SearchJob-collaudo\dati` e
  `DATABASE_URL=sqlite:///C:/Users/volob/Desktop/SearchJob-collaudo/dati/searchjob.db` (`core/paths.py:10`,
  `core/config.py:35`); porta 8010 per non toccare quella del capo (8000). Si verifica prima che `data/` del repo non
  cambi (data e dimensione di `searchjob.db` prima e dopo il primo avvio).
- Registro e colonna (finestra di collaudo, F4): la copia parte con `SEARCHJOB_COLLAUDO_DIR=C:\Users\volob\Desktop\SearchJob-collaudo\registro` e
  `SEARCHJOB_COLLAUDO_COLONNA=carlo`; il server del capo con lo stesso `SEARCHJOB_COLLAUDO_DIR` (la colonna «capo» è
  quella di serie). Gli esiti si segnano con `py -3 -I scripts/collaudo.py --porta 8010 esito <id> ok|difetto|…`
  (`--registro` o la variabile per trovare la chiave) e si vedono nella finestra del capo; non più con `stato` nella
  checklist. La pagina pubblica si genera con `collaudo.py pubblica <cartella>`.
- Chiave API (decisione di Carlo, 05/12/2026): la regia copia in locale il file della chiave o la cassaforte dalla
  cartella dati vera a quella della copia, senza stamparli né leggerli nel contesto, mai nel repo né negli esiti. Se
  senza la password del capo non si apre, le righe che la usano restano ⏸ e la si chiede al capo con il via.
- Esiti, screenshot e dati reali solo in `C:\Users\volob\Desktop\SearchJob-collaudo\esiti\<gruppo>\`, mai nel repo né
  nella pagina pubblicata.
- Un solo Chromium (poca RAM). Ollama solo via HTTP e mai insieme al browser con un modello caricato: dopo l'uso
  `keep_alive: 0`, poi `/api/ps` vuoto.

## B0 — Inventario rifatto su `main` aggiornato (primo passo della fase B)
L'inventario di oggi è **provvisorio**: il ridisegno cambia pagine, tasti e menu. Subito prima di eseguire:
- si rifà l'inventario dalle tre fonti (stessi incarichi della fase A: interfaccia, server, spec e prove) su `main`
  aggiornato e si genera un `checklist.json` nuovo;
- gli id restano stabili: stessa funzione = stesso id anche se cambia pagina; voci nuove prendono il primo numero
  libero del prefisso; voci tolte restano con esito «tolta» (non si riusa l'id);
- elenco delle differenze in `2026-12-05-collaudo-carlo-differenze.md` (nuove, tolte, spostate, con pagina vecchia
  e nuova), mandato a Carlo con la checklist ripubblicata.

## C0 — Preparazione (ok di Carlo del 05/12/2026: parte subito, prima di B0)
**C0a, ora (una PR dal branch `collaudo-piano`, complessa: invii):**
- **Verifica Grave (Carlo: non aspettare G09):** con test e provider o server di posta finti, senza invii veri, si
  accerta se il server spedisce l'email di candidatura (`POST /profiles/{p}/jobs/{j}/apply`) o il modulo web senza
  un clic di conferma (`apply_mode` di serie «manuale»), e se le spontanee in modo C partono da `poll_outreach` ogni
  minuto senza conferma per invio. Se è confermato: difetto in `docs/ottimizzazione/errori-collaudo.md` con la prova
  (test `xfail(strict=True)` che diventa verde quando si corregge) e una riga a Carlo; si corregge prima della fase B.
- Verbale del Monitor (`docs/prove/monitor/2026-12-05-prova-reale.md`): «non provato dal vivo» per scoperta, aziende,
  link, importazione, ripiego, affinità e righe AI; ritardo del contatore fino a 5 secondi. Ognuna diventa una riga
  MON nuova della checklist.
- Script `scripts/collaudo_inventario.py`: dal `docs/collaudo/voci.json` genera l'inventario `.md` (serve a B0).

**C0b, alla chiusura di `difetti-p5` e `fonti-mappa-2`** (prima le loro voci sono ancora in file per tappa):
- `py -3 -I scripts/riunisci_errori.py`.

**In C0a anche:**
- Giunzioni nei worktree: la regola della riga 579 di `errori.md` («giunzione `frontend/node_modules`») va sostituita;
  regola nuova: nessuna giunzione o collegamento verso la cartella principale. Controllo: `bash_guard.py` blocca
  `New-Item -ItemType Junction|SymbolicLink` e `mklink /J|/D` dentro `.claude/worktrees/`, e `stato-lavori.sh`
  segnala i punti di rianalisi (reparse point) nei worktree prima di rimuoverli. Test dell'hook.
- Questo piano e l'inventario entrano nella stessa PR.

## Gruppi (ordine d'uso reale)
Per ogni gruppo: dati necessari, cosa esce dal PC, cosa non si annulla.

| Gruppo | Contenuto | Dati necessari | Esterno | Irreversibile |
|---|---|---|---|---|
| G01 Avvio e accesso | registrazione, login, password, sidebar, palette, scorciatoie | account nuovo nella copia | no | no |
| G02 Onboarding e profilo | onboarding, importa, scheda personale, contatti | CV vero | AI-cloud (pseudonimizzato) | no |
| G03 Documenti e identità | caricamento, lettura, analisi, identità | documenti reali | AI locale; cloud solo con conferma ogni volta | no |
| G04 Preferenze e banca risposte | preferenze facoltative, risposte | scelte del capo | no | no |
| G05 CV e lettere | CV, CvStudio, lettere, fedeltà | profilo pieno | AI-cloud | no |
| G06 Fonti | fonti, trova fonti, limiti | — | rete | no |
| G07 Ricerca e annunci | ricerca, filtro truffe, mappa, confronto, ricerche salvate | preferenze | rete, AI | no |
| G08 Aziende e contatti | aziende, reputazione, contatti, blocco | annunci trovati | rete, AI | no |
| G09 Candidature e invii | candidatura vera alla prima offerta, spontanee, moduli, email | prime 5 di G07, casella del capo | **INVIO** | **sì** |
| G10 AI e Assistente | ruoli, provider, chiavi, stime, assistente | chiave API, Ollama | AI-cloud | no |
| G11 Connettori, plugin, MCP | connettori, plugin, server MCP | account del capo | rete | dipende |
| G12 Organizzazione | dashboard, notifiche, obblighi, attività, note, insights, corsi, carriera | dati dei gruppi prima | AI | no |
| G13 Impostazioni | ogni campo delle impostazioni | — | no | no |
| G14 Lavori pianificati | ogni lavoro periodico e in coda | dati dei gruppi prima | rete, AI, INVIO | dipende |
| G15 Monitor ed errori | finestra Monitor, filtri, errori degli agenti | — | no | no |
| G16 Operazioni distruttive | backup, ripristino, pulizia, cancellazioni | backup fatto prima | no | **sì** (solo nella copia) |

## Regole di esecuzione
- ✅ solo dopo aver visto l'esito sullo schermo e nel Monitor; altrimenti ❌ con il difetto in una riga. ⏸ se manca
  un dato o un permesso.
- Ogni riga «promessa non trovata» si verifica: se manca davvero è ❌ (difetto o funzione da fare: decide Carlo).
- **Invii (G09, G14):** prima di ogni invio la riga (destinatario, offerta, canale, allegati) va in
  `esiti/G09/invii.md`; verso un'azienda parte solo la candidatura alla prima delle «Prime 5». Documenti d'identità
  mai allegati.
- Dubbi del server da provare per primi in G09, con la casella del capo prima che verso l'azienda vera:
  `POST /profiles/{p}/jobs/{j}/apply` invia l'email senza conferma lato server; `apply_mode` di serie «manuale» invia
  i moduli; le spontanee in modalità C partono ogni minuto senza conferma per invio; la conferma dell'identità sta solo
  nell'interfaccia. Se l'interfaccia non chiede un clic, è ❌ (Grave) prima di andare avanti.
- Le 7 «promesse non trovate» (NAV-48 tema, IMP-39 cartella dati, PROF-05 duplica profilo, FON-09 chiavi nelle
  Fonti, AI-12 Codex/Gemini CLI, AI-18 qualità minima per ruolo, CAND-23 audit degli invii) si cercano nell'app
  ridisegnata; se mancano sono ❌ e decide Carlo se è difetto o funzione da fare.
- Cancellazioni minori senza conferma descritta (PROF-18, PROF-64, AZI-23, AZI-32, AZI-43, FON-12, FON-18, FON-20,
  ANN-13, ORG-11): si guarda se l'interfaccia chiede conferma; se no, difetto Medio.
- Regole delle prove precedenti superate da questa decisione del capo: «solo dati finti verso il cloud» e «nessuna
  candidatura vera». Restano: ogni testo al cloud passa da `pseudonymize()`; identità vera mai al cloud né allegata;
  dati sanitari mai all'AI cloud; fedeltà del CV bloccante; Ollama e browser mai insieme; portali vietati spenti;
  blocco dei doppi invii; ogni prova anche con campi vuoti dove ha senso.
  **Superata:** «dati sanitari mai all'AI cloud» non vale più dalla decisione 4 della spec Provider AI liberi (scelta
  dell'utente): la Salute va all'AI cloud come gli altri documenti, senza conferma; nella copia solo referti finti.
- Difetti noti aperti (sintesi dell'inventario) collegati alle righe: identità D1 (DOC-17/18/20, AI-30), attesa del
  modello locale (DOC-10/36, AI-39), Monitor (MON-16/17/23/29), bacheca (CAND-14/15), stallo del server su Windows
  (AVV-01/05). Si riprovano per primi nel loro gruppo.
- G16 per ultimo e solo dopo un backup della copia: `POST /backup/restore` e `/maintenance/restore` non chiedono
  conferma nel corpo.
- Correzioni: una PR per gruppo di difetti, `revisore-pr`, 8 controlli verdi, poi si riprovano le righe ❌.
- Nota a Carlo alla fine di ogni gruppo: massimo 4 righe.

## Consegna
- `docs/prove/collaudo-carlo.md`: copia della checklist con gli esiti, senza dati personali.
- `docs/prove/collaudo-capo.md`: guida per il capo, per pagina: cosa fare, cosa aspettarsi, cosa guardare nel Monitor.
- Roadmap, retrospettiva (`docs/ottimizzazione/collaudo.md`), riunione degli errori, pulizia.

## Registro di avanzamento
| Data | Passo | Esito |
|---|---|---|
| 05/12/2026 | Fase A: inventario provvisorio da tre fonti (765 righe), piano, checklist pubblicata | in attesa dell'ok di Carlo |
| 05/12/2026 | Decisioni del capo via Carlo: candidatura vera scelta da SearchJob; fase B solo col via del capo, B0 | scritte nel piano |
| 05/12/2026 | Ok di Carlo al piano; decisioni su casella, chiave, verbale; C0a subito | C0a affidata |
| 05/12/2026 | C0a: invii senza conferma (provider e posta finti) | Tutti e tre confermati, prova in `backend/tests/applications/test_send_confirmation.py` (`xfail(strict=True)`), voci 1-3 di `errori-collaudo.md` come decisioni aperte di Carlo (Medio: il codice segue gli spec): (a) `POST …/apply` spedisce l'email al primo clic (`quick_apply.py:248`, conforme allo spec §8.1 «un clic»); (b) con «manuale» il modulo si invia dopo il clic (`quick_apply.py:199`, spec §8.1 e §8.4); (c) modalità C: `poll_outreach` spedisce senza conferma per invio (`outreach.py:265`, spontanee §2.2 «C — automatica»). Codice non corretto: decide Carlo prima della fase B. In più: giunzioni bloccate nei worktree, verbale del Monitor, MON-40…47, `scripts/collaudo_inventario.py` |
| 05/12/2026 | C0c: decisione del capo sugli invii (a)+(b) anteprima e «Invia davvero», (c) spontanee C automatiche | «Candidatura veloce» prepara l'anteprima (stato «Da inviare», evento `anteprima_invio`) e invia solo `POST /applications/{id}/send` con l'id di quell'anteprima; email e modulo in «manuale», «approvazione» invariata; Riprova, Reinvia, Invia comunque, Allega e invia e l'Assistente preparano soltanto; MCP invariato (riepilogo e codice; il modulo in «manuale» resta in anteprima). Finestra «Controlla prima di inviare» con «Invia davvero» e Annulla (E2E `frontend/tests/anteprima-invio.spec.ts`). Voci 1-2 di `errori-collaudo.md` corrette, voce 3 conforme allo spec (confermata dal capo), test (c) fissa l'invio automatico. Spec §8.1 e §8.4 aggiornati; checklist: ANN-41/42, CAND-05…11, CAND-36, AI-07, CON-40 aggiornate, CAND-42 e CAND-43 nuove |
| 05/12/2026 | C0d: precisazione del capo sugli invii («deve mandare la candidatura completa subito. Quando clicco, mi mostra l'anteprima e mi chiede "conferma?"») | Verificati i 4 punti su `main`: (1) la finestra si apriva solo a preparazione finita e dal Pannello «Candidatura veloce» portava agli Annunci → corretto con `useQuickApply` (finestra subito, con l'attesa, nel dettaglio e in «Migliori annunci nuovi»); (2) allegati solo per nome → ruolo e tipo di ogni allegato, CV e documenti scaricabili, per il modulo file caricati e dati compilati (`preview.files`, `fields.preview_values`); (3) «Invia davvero» → «Confermi l'invio?» con «Conferma» e «Annulla»; (4) l'esito non riuscito resta nella finestra, un clic fuori non la chiude, Annulla/Esc/X non inviano. Spec §8.1 con la precisazione alla lettera; checklist CAND-42, DASH-11 e testi «Conferma»; voci 6-8 di `errori-collaudo.md` |
| 05/12/2026 | C0b: chiusura della preparazione, errori riuniti | `riunisci_errori.py`: 42 voci accodate in `errori.md`, 8 file per tappa cancellati. RIPETUTO 6, nessuno con un controllo semplice da aggiungere ora: 737 (giunzioni nei worktree, già in `bash_guard.py`), 742 (nomi di eccezioni, già in `test_error_rules_165.py`), 751 e 760 (heredoc con barre rovesciate, già in `bash_guard.py`), 758 (nome di modello duplicato, già in `test_error_rules_contracts.py`), 759 (valori casuali nei `parametrize`, solo `check.sh` con `-n`). Da fare: un test che cerchi `uuid`/`BOOT` dentro i `parametrize` (759). Preparazione chiusa; fase B in attesa del via del capo |
| 08/12/2026 | B0: inventario rifatto su `main` `2e61d0d5` | 892 voci: 117 nuove, 6 tolte, 72 spostate, 85 aggiornate; checklist e inventario rigenerati. Pagina pubblica da ripubblicare; fase B in attesa del via del capo |
| 08/12/2026 | Guida del capo: `docs/prove/collaudo-capo.md` | 8 missioni, 50 voci, circa 2 ore e 50; comandi d'avvio ricavati da `avvia.ps1` e `core/config.py`, non eseguiti |
