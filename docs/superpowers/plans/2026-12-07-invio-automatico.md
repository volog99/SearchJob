# Piano: invio automatico avanzato (07/12/2026)

Spec: `docs/superpowers/specs/2026-12-07-invio-automatico-avanzato.md` (PR #214). Contenuto di ogni tappa: la sua
riga del §11 e le sezioni citate qui; il piano aggiunge file, ordine e stime. **Approvato da Carlo il 07/12/2026.**

## Vincoli
- Nessun invio reale: SMTP, provider e pagine finte (§13). CAPTCHA solo rilevato (§6.2). Nessuna dipendenza nuova.
- `auto_send_enabled()` resta spento fino a I11 (§6.3).
- Una PR per tappa, TDD, revisore sul diff, critico sullo stesso head. Tappe «complesse»: esecutore opus.
- Migrazioni in serie: chi unisce per secondo riallinea `down_revision` (§11). `main` ha `0114_durata_colloquio`;
  #212 e #217 ne portano altre.
- Prima di ogni tappa: `gh pr list` e file delle PR aperte.

## Tappe
Percorsi sotto `backend/searchjob/`. Stima = ore del §11 (lavoro dell'agente, CI compresa) + 0,5 per il critico.

| # | Sezioni | File principali | Dipende da (spec) | PR esterne | Ore | Complessa |
|---|---|---|---|---|---|---|
| I0 | §6.4 | `ai/runner.py`, `privacy/`, `mail/replies.py` (commit finale) | — | #206, poi #217 su `mail/replies.py` | 6,5 | sì |
| I1a | §4.1, §6.1, §6.3 | `applications/gate.py` (nuovo, `SendClaim`), `auto_apply.py`, `quick_apply.py`, `settings/models.py`, `api/routes/app_settings.py`, `profiles/delete.py`, migrazione, messaggio in `frontend/src/components/Settings/` | I0 | #212, #206, #217 | 7,5 | sì |
| I1b | §4.7, §6.1 | `roles/selezionatore/`, eval, `gate.py`, `forms/run.py`, `forms/agent.py` | I0, I1a | #217 | 8,5 | sì |
| I2 | §6.5 | `cv/fidelity.py`, aggancio in `gate.py` | I1b | — | 9,5 | no |
| I3 | §4.2, §4.6 (email), §6.4 | `applications/channel.py`, `quick_apply.py` (`deliver_email`), `jobs/models.py` (`person_email`, migrazione), `jobs/contacts.py`, `forms/run.py` (variante A/B), `jobs/data/blocked_portals.yaml` | I1a | #207 (`jobs/contacts.py`) | 6,5 | sì |
| I4a | §4.3, §5 | `forms/recipe.py`, `forms/drift.py` (impronta), `forms/locators.js`, pagine finte, `models.py`, migrazione | — | #212, #217 (migrazioni, `models.py`) | 6,5 | sì |
| I4b | §4.4, §5 | `forms/replay.py`, `forms/run.py` | I4a, I1b | — | 7,5 | sì |
| I5 | §4.8, §5 | `forms/drift.py`, `roles/mappatore_campi/`, eval, `forms/recipe.py` | I4b | — | 7,5 | sì |
| I6 | §5 «Widget» | `forms/widgets.py`, `forms/fields.py` (`_pick`), pagine finte | I4b | — | 5,5 | no |
| I7 | §4.5 | `profiles/answers.py`, `forms/fields.py`, `applications/letter.py`, migrazione | I2 | — | 5,5 | sì |
| I8 | §4.6, §6.2 | `forms/outcome.py`, `forms/agent.py` (`_blocker`), `forms/run.py`, `applications/models.py` (`outcome`, migrazione), periodico | I4b | — | 5,5 | sì |
| I9 | §7 | `insights/experiments.py`, `applications/followup.py`, esportazione, `auto_apply.py` | I3, I8 | — | 6,5 | no |
| I10 | §8 | `frontend/src/{pages,components}`, `api/routes/` | I1a–I9 | ridisegno (#206, #211, #212, #217) | 5,5 | no |
| I11 | §6.3 | `gate.py`, Impostazioni, E2E con provider finti | I1b, I2, I4b–I8 | — | 1,5 | sì |

Totale: **90 ore** (83 del §11 + 7 di critico).

## Ordine e parallelismo
Regola (ok di Carlo): appena le dipendenze **di codice** ci sono, la tappa si sviluppa (su file disgiunti) e
aspetta solo per unire; le **unioni** seguono sempre le dipendenze del §11.

| Onda | In parallelo | Si apre quando | Si unisce |
|---|---|---|---|
| 0 | I0 (partita 07/12 10:50) | subito | dopo #206 |
| 1 | I1a, I4a | subito I4a; I1a appena unite #212 e #206 | I4a quando è verde; I1a dopo I0 |
| 2 | I1b; I3 (solo `channel.py`, email) ; I2 (solo `provenance` in `cv/fidelity.py`) | I1a unita (I2 subito dopo I4a) | I1b, poi I2 (con l'aggancio) e I3 (riallinea `forms/run.py`) |
| 3 | I4b; I7; I6 (solo `widgets.py`) | I1b unita; I7 dopo I2 | I4b, poi I6 e I7 (I7 riallinea `forms/fields.py`) |
| 4 | I5, I8 | I4b unita | I5, I8 (disgiunti: `drift`/`recipe` contro `outcome`/`agent`/`run`) |
| 5 | I9 | I3 e I8 unite | — |
| 6 | I10, poi I11 | I9 unita | — |

Cammino critico: I0 → I1a → I1b → I4b → I8 → I9 → I10 → I11 = **49 ore**. Con I1a sviluppata insieme a I0 (file
disgiunti) scende a circa **42 ore**. Le attese di #212, #206 e #217 non sono comprese.

**Fine prevista: 09/12/2026 alle 12:00**, se #206, #212 e #217 si uniscono entro il 07/12 alle 18:00 e gli agenti
lavorano senza pause (stima del 07/12; si aggiorna a ogni unione).

## Contratti e nuovo cammino critico (Carlo, 07/12)
Questa sezione sostituisce le onde e le stime sopra per lo **sviluppo**; le unioni restano nell'ordine del §11.

**C0 «Contratti dell'invio»** (2,5 ore): tipi, firme senza logica e test di contratto di gate, canale, esito,
riesecuzione, widget, banca delle risposte e provenienza. La ricetta è il contratto di I4a.

| Dipendenza | Tipo | Effetto |
|---|---|---|
| I1b su I1a; I2 su I1b; I3 su I1a; I7 su I2; I4b su I1b; I5, I6, I8 su I4b; I9 su I3 e I8 | interfaccia | si sviluppa su C0 |
| I4b, I5 su I4a (tabelle e impronta) | codice | si parte dal branch di I4a |
| I1a su #212 e #206 (file); I11 su tutte | codice | si aspetta |
| `forms/run.py` (I1b, I3, I4b, I8), `forms/fields.py` (I6, I7), `auto_apply.py` (I1a, I9) | stessi file | si riallinea all'unione |

Modello: opus per C0, I0, I1a, I1b, I3, I4a, I4b, I8, I11 (privacy, invio, sicurezza); sonnet per I2, I5, I6, I7,
I9, I10 (I5 e I7 restano sotto revisore opus).

**Cammino critico: circa 22 ore** = C0 2,5 + tappa più lunga (I2) 9,5 + unioni in serie su `forms/run.py` 5 + coda di
I9 e I10 3,5 + I11 1,5. **Fine prevista: 08/12/2026 alle 18:00**, se #206, #212 e #217 sono unite entro il 07/12 alle
18:00. Rischio: un contratto sbagliato costa rifacimenti nelle tappe che lo usano.

### I1c «Aziende preferite» (aggiunta il 07/12)
Spec §6.6. File: `companies/preferred.py` (nuovo), `companies/models.py` (migrazione), `applications/gate.py`, API in
`api/routes/companies.py`, `profiles/delete.py`; tasti in I10. Dipende da I1a (codice: `gate.py`) e da #217 (file).
Opus (invio). **3,5 ore** con il critico; in parallelo a I1b, fuori dal cammino critico. I11 dipende anche da I1c.

## Dipendenze verso altre spec e PR
- **Spec #216** (funzioni prima del collaudo) dipende da I0: a unione avvenuta, avviso a «funzioni» e a Carlo.
- #217 tocca `quick_apply.py`, `forms/run.py`, `models.py`, `profiles/delete.py` e `mail/replies.py`: non è nel §11,
  è una dipendenza in più rispetto al §11: I1a, I1b e il commit di mail di I0 si uniscono dopo di lei.

## Chiusura
`check.sh` in CI, prova con provider finti, roadmap, architettura, registro errori (`riunisci_errori.py`),
retrospettiva, nessun branch o worktree rimasto.

## Registro di avanzamento
**Chiuso l'08/12/2026.** Retrospettiva: `docs/ottimizzazione/invio-automatico.md`.

| Tappa | PR unita | Stato |
|---|---|---|
| I0 | #235, rifiniture #266 | unita |
| C0, I4a | #231 (assorbe #232) | unita |
| I1a, I1b, I2, I3, I1c | #252 (assorbe #246 #253 #241 #251) | unita |
| I4b, I6, I7, I8, I5, I5b, I9, colonne | #271 (assorbe #256 #247 #249 #243 #257 #259 #260) | unita |
| Aggancio di risposte e widget | #274 | unita |
| I10 | #270 | unita |
| I11 | #287 | unita |

Resta fuori dal blocco: vedi `docs/roadmap.md`, «Invio automatico avanzato: chiuso».

**Decisione di Carlo (08/12/2026), tappa di stabilità «Consensi» da fare PRIMA di ogni accensione di «Da solo»:**
«Una casella di consenso che vale come cessione a terzi o marketing non si spunta mai in automatico; se è obbligatoria
l'invio si ferma con "altro" e chiede al capo». Oggi `applications/forms/fields.py` (`classify`) la spunta se
l'etichetta contiene accetto/consenso/consent. Non ancora implementata.

### Note di passaggio (storico, superate dalla tabella sopra)
Stato al 07/12/2026 (head lette da GitHub; per I0 è il commit su `main`).

| Tappa | PR | Head | Stato |
|---|---|---|---|
| I0 | #235 | a572de4f | unita |
| C0 | #232 | 60c82343 | in CI |
| I4a | #231 | 8e3fd4f0 | rivista, non più in bozza; ha già 3 giri, serve update-branch |
| I1a | #246 | 22f5fd32 | bozza rivista |
| I1b | #253 | 48a1cfab | bozza rivista |
| I1c | #252 | 8de7b9b3 | bozza rivista |
| I2 | #241 | 83765e74 | bozza rivista |
| I3 | #251 | 337478d0 | bozza rivista |
| I4b | #256 | b8fa524c | bozza rivista |
| I5 | #257 | 2f601ff9 | bozza rivista |
| I5b | #259 | 25e92a34 | bozza rivista |
| I6 | #247 | 3bb777b3 | bozza rivista |
| I7 | #249 | 64d48e7a | bozza rivista |
| I8 | #243 | 1c33e003 | bozza rivista |
| I9 | #260 | 1ab2c85a | bozza rivista |
| I10 | — | — | da sviluppare |
| I11 | — | — | da sviluppare |

### Passaggio di consegne (07/12)
- C0 #232: 15/16 verdi, 1 in corso alle ultime verifiche; nessun rosso; unire con `scripts/unisci-tappa.sh 232` dal checkout principale.
- Agenti: nessuno attivo, tutti gli esecutori e revisori hanno consegnato.
- Rilievi aperti: nessun HIGH; restano quelli del punto (e) di I0, il miglioramento Message-ID per l'invio incerto (I3), la riga di roadmap/registro errori (`riunisci_errori.py`) e il test che dà `no such table: user` per ordine dei test (I1b).
- Worktree della tappa invio, da rimuovere a fine blocco (in `.claude/worktrees/`, tra parentesi il branch locale):
  `agent-a13dc958085997bce` (invio-i8-esito), `agent-a18bba00810648a6f` (invio-i1b-selezionatore), `agent-a1bd92ac360911f22` (invio-i3-canale), `agent-a2d242e76e56b1715` (i4b-ripresa), `agent-a42ce8d1df29aa8d9` (invio-c0-contratti, bloccato), `agent-a54c079a30a219f3c` (i5-fix), `agent-a5b2dfb6f7ddcebca` (invio-i5-deriva), `agent-a6c1aaa898061898a` (invio-i1a-cancello), `agent-a7388293a319955fd` (c0-merge), `agent-a7ba6c0b1d0b5e9e3` (invio-i9-apprendimento), `agent-a7f6bb59aa2718fc8` (i2-rif), `agent-a9d321d9eacb1572f` (invio-i7-risposte), `agent-aa9ec303b6db5f005` (i0-305), `agent-ab9dfb347994c558d` (invio-i2-provenienza), `agent-ac84d5547e966d2cb` (invio-i6-widget), `agent-acf7a830104008e63` (i2-rifacimento), `agent-ad0c57ef6b584de93` (invio-i1c-preferite), `agent-ad42a424aa1fcc6cd` (i8-parte2), `agent-ad6afa40e60463b6f` (invio-stato), `agent-ade01d3403b2f5d72` (i3-nome), `agent-aed6653f154589d53` (invio-i4b-replay), `agent-af26b188f6f7a13a4` (invio-i4a-ricette), `agent-afbfdff3eb101ab67` (invio-i5b-prima-ricetta); compreso `.claude/worktrees/piano-invio`, rimasto per Permission denied.
- Decisione del capo 07/12: stasera, chiusi ridisegno, funzioni e pulizia, l'invio passa a 4 esecutori per finire l'08/12 verso mezzogiorno; limite attuale 2; opus solo per privacy, sicurezza e contratti; script `.sh` solo da Git Bash; bozze: `git merge origin/main` e un solo push (dopo #228).

### Ordine di unione (dipendenze)
C0, I4a, poi I1a (dopo #217 del ridisegno), I1b, I2, I3, I1c, I4b, I6, I7, I8, I5, I5b, I9; poi si sviluppano I10 e I11.
- Ogni bozza: `git merge origin/main`, un solo push, `gh pr ready`, CI, `scripts/unisci-tappa.sh` (dal checkout principale).
- Migrazioni da riallineare in una sola testa: 0116 (I1a; anche #217 ha una 0116), 0120, 0121, 0122, 0123, 0124, 0125.
- I2 contiene I1b; I2 ha cambiato la firma di `provenance`.

### Da fare ancora
- (a) PR piccola delle colonne dopo #217: `Application.sent_by`, `stop_code`, `capo_seconds`, chiamanti su `stops.stop`, codice «azienda esclusa» in `STOP_CODES`; `azienda_preferita` resta in «anteprima».
- (b) I10: tasti «È partita»/«Invia di nuovo», conferma dei campi collegati dall'AI (`confirm_mapping`), alias (conferma), aziende preferite, esportazione, «Moduli imparati», testo dell'informativa.
- (c) Aggancio di `resolve` (I7) e widget (I6) in run/replay/fields: da assegnare prima di I11 e stimare.
- (d) Riferimenti per le risposte dei moduli (I7+I2).
- (e) Difetti banali/medi di I0 rimandati: taglio a «Grazie!», cittadinanza che mangia parole, città in minuscolo, Guard MCP.
- (f) Prima di I11: misurare i falsi blocchi della provenienza su lettere vere.

### Per il capo
- reCAPTCHA invisibile non ferma (ok di Carlo).
- Limiti di serie cambiati: «Da solo» 3 al giorno, massimo 5; clic manuale 3 al giorno e minimo 75.
- Al referente va la lettera e non il messaggio breve.
- Informativa senza link.
- CV a due colonne: peggio per i filtri ATS.
- Passaggio regia invio-5, 08/12/2026.
  - Unite: #252 (G2), #271 (che conteneva anche G3 e G4 più le colonne), #274 (aggancio); main b16d039b. Chiuse come assorbite: #246 #253 #241 #251 #256 #247 #249 #243 #257 #259 #260.
  - Migrazioni invio 0131-0133; #270 ha 0134, #287 ha 0135 (la spec «SearchJob vivo» che prevedeva 0131 va aggiornata: avvisato Carlo).
  - In corso: #270 (I10) portata pronta, poi CI e `scripts/unisci-tappa.sh 270`. #287 (I11, bozza, impilata su #270, worktree `.claude/worktrees/invio-i11`): correzione di 1 Grave e 3 Medi della delta revisione; poi nuova delta revisione opus; dopo l'unione di #270: merge di main, ready, un push, CI, unione solo con CI e delta revisione pulite.
  - Decisione di Carlo 08/12: «Da solo» vale solo per i profili dell'admin (test che lo blocca, già in #287); interruttore per utente (~2 h) dopo il collaudo, da scrivere in roadmap nella chiusura.
  - Aperti: (#243) in «approvazione» il modulo senza ricetta mostra l'anteprima solo fino al primo «Avanti» (`forms/agent.py:155`), da dire al capo; riesecuzione con data in `input[type=date]` registrata come testo non passa da `_date` (ferma il passo); falsi blocchi provenienza 2/19. Rossi in CI visti: `test_esco_install` (gara, risolta da #286), `cv-ridisegno.spec.ts` su Windows (instabile, passato al rilancio).
  - Chiusura: PR di chiusura con roadmap, `py -3 -I scripts/riunisci_errori.py`, retrospettiva (errori ripetuti, sonnet vs opus), voci MAPPA.md, rimozione dei worktree e branch dell'invio (agent-* dell'invio, sj-g3-prep, sj-g4-prep, sj-invio3-stato), non quelli di altre sessioni.
- Aggiornamento regia invio-5, 08/12/2026: #270 (I10) unita, main 50ef0450.
  - #287 (I11) head 4e4eb69f: delta revisione opus pulita fino a 4004090f; poi corretti i rossi della CI (3 guardie di `gate.py` in `mutazioni.py`; consenso privacy obbligatorio nella riesecuzione della ricetta, errore I11-7; fermate nuove di I11 in `altro` ammesse da `test_stops` solo per `SWITCHED_OFF` e `NOT_OWNER`). La correzione va rivista in delta.
  - Manca: CI di #287, `bash scripts/unisci-tappa.sh 287`, PR di chiusura (roadmap con «interruttore per utente dopo il collaudo», `py -3 -I scripts/riunisci_errori.py`, retrospettiva, MAPPA.md, pulizia di worktree e branch dell'invio).
  - Ordine dei test prima del push in I11: `tests/applications` in parallelo (`-n 4 --dist loadfile`), `tests/scripts/test_mutazioni.py`, `tests/test_error_rules_*.py`: hanno trovato in locale due test dipendenti dall'ordine (ricette e solleciti lasciati da altri file).

### Passaggio di consegne «invio-2» (07/12/2026, sera)
Unione a gruppi decisa da Carlo il 07/12/2026: tempo risparmiato, revisione per tappa invariata. Condizioni:
la PR di gruppo elenca per tappa bozza, esito della revisione, riga di roadmap e registro; le bozze assorbite si
chiudono con «assorbita in #N»; se la CI del gruppo è rossa si toglie la tappa colpevole.
`gh pr ready` PRIMA dell'ultimo push (altrimenti il run da bozza annulla quello completo).

| Gruppo | PR da unire (head) | Contiene | Stato |
|---|---|---|---|
| G0 | #231 (781d1a5) | C0 + I4a; poi chiudere #232 | in CI |
| a parte | #266 (e746b42) | rifiniture privacy di I0, rivista e delta pulito | in CI |
| G1 | #246 (20c0ff8) | I1a; pronta | in CI |
| G2 | #252 (5a88d1b5) | I1b + I2 + I3 + I1c; poi chiudere #253 #241 #251 | delta rivisto, difetto corretto; bozza |
| G3 | #249 (aaefeae4) | I4b + I6 + I7; poi chiudere #256 #247 | delta rivisto, 3 difetti corretti; bozza |
| G4 | #260 (508da3c0) | I8 + I5 + I5b + I9; poi chiudere #243 #257 #259 | **manca**: merge di aaefeae4 e revisione opus del delta |

Migrazioni in fila: 0120, 0126, 0127, 0128, 0129, 0130, 0131 (una testa).
CI affollata: le bozze invio superate si annullano (`gh run cancel`).

### Resta da fare
1. `scripts/unisci-tappa.sh` su #231, #266, #246; poi per ogni gruppo: merge di main, ready, un push, CI, unione.
2. PR delle colonne (punto a) + `mail/replies.py`: `_last_poll = 0.0` salta il primo giro se il PC è acceso da meno di un'ora.
3. Aggancio di `resolve`, `open_answer` (oggi senza chiamanti) e widget (c, d); `facts_beyond` può fermare risposte innocue: misurare (f).
4. I10, I11. Da dire al capo: in «approvazione» l'anteprima del modulo mostra solo la prima pagina (commento su #243).
5. Chiusura: roadmap, `riunisci_errori.py`, retrospettiva. E2E instabili visti: `settings.spec.ts:134` (C0), `cv-ridisegno.spec.ts:10` (I4a).
6. Worktree `agent-*` di invio e invio-2 da rimuovere a fine blocco.

### Passaggio di consegne «invio-3» (07/12/2026, circa 20:35)
- Unite: #231 (C0+I4a; #232 chiusa), #266 (rifiniture I0).
- G2 #252 (head 3e9d0f1a, pronta): rossi di I1a corretti, delta Opus pulito; CI in corso, poi `unisci-tappa.sh 252` e chiudere #246 #253 #241 #251 («assorbita in #252»).
- G3 #249 (5c5ed7a2) e G4 #260 (2d1df429): sopra G2 e main di allora, bozze. Dopo ogni unione: merge di main (conflitto atteso su `docs/architettura.md`: tenere main, voci in `MAPPA.md`), ready, un push, CI, unione; chiudere #256 #247 e #243 #257 #259. Delta di G4 rivisto, pulito.
- Colonne #271 (3d1bb872, bozza, in conflitto: niente CI). Revisione senza HIGH; i 3 rilievi sono nell'incarico «aggancio». Un secondo push dell'esecutore (88d5b663, solo risoluzione docs) è stato NEGATO dal permesso: non spinto, si rifà col riallineamento dopo G4.
- Aggancio resolve/widget: esecutore Opus in corso, branch invio-aggancio (da #271).
- I10 #270 (522c9aa5, bozza): revisore 2 medi e 3 banali, critico 2 alti; giro di correzioni in corso. Schermate in %TEMP%\sj-i10-shots. Manca: anteprima del modulo in «approvazione» solo prima pagina (commento su #243).
- Ordine finale: #252, #249, #260, #271, aggancio, #270, poi I11 e chiusura (roadmap, `riunisci_errori.py`, retrospettiva, voci MAPPA.md per i file dell'invio, rimozione worktree `agent-*` e `sj-invio3-stato`).
- Errore da registrare: `timeout` su `mutazioni.py` lascia sorgenti mutati (lanciarlo in background, senza uccisione).
- Per il capo: l'esportazione automatica è in chiaro nella cartella del profilo (scelta provvisoria: avviso e cancellazione allo spegnimento).
- Aggiornamento 20:00: aggancio fatto, PR #274 (5a00f5a1, bozza, in CI), contiene #271 e i suoi 3 rilievi; **manca la revisione Opus** (diff 3d1bb872..5a00f5a1). Resta: widget in `forms/agent._fill` (compilazione senza ricetta); con la ricetta la domanda senza risposta non va in coda al capo; `facts_beyond` ferma 2 risposte innocue su 19 (numeri in lettere), 8 inventate su 8.
- Decisione del capo (07/12/2026): esportazione automatica in chiaro, solo nella cartella dati di SearchJob, mai in cartelle sincronizzate (OneDrive, Desktop); avviso in UI, test che rifiuta il percorso sincronizzato, nessuna dipendenza, scritta nella spec: affidata al giro di correzioni di #270 (verificare che ci sia).
- 20:13: I10 #270 corretta (85003915, bozza; 0 controlli: verificare che la CI parta; il delta non è ancora rivisto), esportazione e spec fatte. Con data\ sotto Desktop l'esportazione automatica del capo non scrive (serve SEARCHJOB_DATA_DIR o spostare la cartella); contate come sincronizzate anche Documenti, Dropbox, Drive, iCloud, Nextcloud. #274: 1 controllo rosso da guardare. #252 in CI.
- 20:30: #270 head a5db7431, falso positivo corretto (core/synced.py, 29 test, mutazioni 7/7). La CI non è partita (startup_failure/coda GitHub): rilanciarla (chiudi e riapri la PR) a coda libera; delta di I10 da rivedere. Coda CI ferma da ~45 min.
