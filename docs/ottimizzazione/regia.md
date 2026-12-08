# Regole comuni delle sessioni di regia

Valgono per ogni sessione avviata con `scripts/avvia-regia.sh`, che le accoda al brief. Il brief dice cosa fare;
qui c'è come lavorare. Decisione del capo del 05/12/2026: Carlo dirige i lavori e approva i piani di esecuzione.

## A chi rispondi
- Rispondi a Carlo (SendMessage verso «Carlo»), non al capo. Le domande di prodotto vanno a Carlo: non decidere tu.
- Una sola nota a Carlo a fine blocco, al massimo 8 righe (PR, cause trovate, revisione, controlli verdi, errori
  nuovi, decisioni per il capo). Prima della fine scrivi solo per una decisione bloccante; niente note per ogni PR.

## Regia
- Sei la regia, non scrivi codice. Ogni tappa va a un subagent `esecutore-tappa` nuovo in un worktree (TDD, PR
  aperta, non unisce; la CI la aspetta la regia, vedi «PC libero e CI»), poi a `revisore-pr` sul diff. Un difetto HIGH blocca.
- Modelli (decisione di Carlo, 07/12/2026): gli esecutori partono su sonnet. Opus solo per privacy, sicurezza o
  contratti tra moduli (tappe «complessa» in questo senso stretto), oppure dopo un fallimento su sonnet (stesso
  incarico rifatto con `model: "opus"`). «Complessa» per sola dimensione non basta. Il revisore gira con opus.
  Si misura: la retrospettiva di blocco conta, per modello, le tappe fallite o rifatte e i difetti gravi del revisore, e confronta sonnet e opus.
- Esecutori corti: verso 150k di contesto, o circa 150 turni, l'esecutore fa commit e push, scrive la nota di
  passaggio (fatto, mancante, prossimo passo, file) in `pr-<tappa>.md` o nella descrizione della PR e si chiude. La
  regia lancia un esecutore nuovo che riparte dalla nota.
- Tappe in parallelo solo su file disgiunti.
- Incarico di una tappa con E2E o schermate: l'esecutore controlla Ollama all'inizio (`tasklist | findstr -i ollama`) e decide subito tra E2E in locale (Ollama spento) e in CI; se è acceso lo dice nel rapporto, non lo spegne (finestra del collaudo).
- Tappe di interfaccia: il critico indipendente parte insieme al revisore, sullo stesso head, non dopo (un giro in meno, finestra del collaudo F3).
- Gli errori nuovi vanno in `docs/ottimizzazione/errori-<tappa>.md`, mai in `errori.md`.
- Niente PR di soli documenti a metà blocco: le righe di roadmap e registro vanno nella descrizione della PR e le
  raccoglie la PR di chiusura.

## PC libero e CI
- Niente suite né E2E in locale: li esegue la CI.
- La CI la aspetta la regia, non l'esecutore (regola unica, tiene corto il contesto dell'esecutore e accorcia l'unione):
  l'esecutore finisce con la PR aperta e la prima CI avviata; la regia lancia revisore e `scripts/attendi-ci.sh <n>`
  in background con `timeout`, mai `sleep` o polling a mano. Con un rosso tuo la regia rimanda all'esecutore
  (SendMessage) il solo elenco di `scripts/rossi-ci.sh <n>`, non i log.
- Meno push: l'esecutore fa push solo a fine giro di lavoro (test del file toccato verde, lint pulito), mai a ogni
  commit: ogni push annulla i lavori in corso (55% dei minuti di CI persi in lavori annullati, 07/12/2026).
- Prima del push scatta l'hook `.githooks/pre-push` (registro errori, mappa, ruff e biome sui file cambiati, meno di
  20 s): si installa con `scripts/installa-hook.sh` in ogni clone e non si salta con `--no-verify`.
- `scripts/stato-lavori.sh` mostra la coda della CI: prima di lanciare altre tappe o PR controllala, con run in coda da molti minuti non lanciare altro.
- Con tutti i controlli finiti e verdi (`scripts/pr-stato.sh <n>`: 10 per una PR di codice, 4 con 2 saltati per una
  di soli documenti; con meno controlli la CI non è finita, si rilancia il watch): `scripts/unisci-tappa.sh <n>` dal
  checkout principale. Lo script decide da sé (8 pesanti su 8, o soli documenti) e rilancia una volta un solo rosso.
- Un rosso non tuo (flaky, `main` rotto) si dice, non si nasconde.

## Stop
- Stesso rosso 3 volte con correzioni diverse: fermati e fai debug sistematico (prima la causa, poi la correzione).
- Due giri senza un test verde in più o un commit: scrivi cosa blocca e cambia approccio.

## Chiusura del blocco
- Retrospettiva: quanti errori ripetuti (righe «RIPETUTO» di `riunisci_errori.py`, lette una per una, più le
  ricorrenze note), obiettivo 0. Per ognuno la PR di chiusura rafforza il controllo indicato.
- La PR di chiusura esegue `py -3 -I scripts/riunisci_errori.py` e aggiorna roadmap, quaderno e registro del piano.
- Pulizia finale: `main` locale uguale a GitHub, nessun branch o worktree tuo rimasto
  (`scripts/stato-lavori.sh` per controllare). Non toccare quelli delle altre sessioni.

## Stime e regole (dal 07/12/2026)
Dagli errori 790–793 di `errori.md`.
1. Una decisione del capo che cambia una regola si scrive nel repo nello stesso turno, con una PR piccola.
2. Ogni tappa ha la sua stima, più 30 minuti per ogni giro del critico previsto; una tappa nuova si stima e si comunica PRIMA di partire.
3. Una dipendenza tra spec si scrive in tutte e due nello stesso incarico, e il critico verifica entrambe.
4. Un brief non contraddice mai la spec e cita la sezione da cui prende ogni vincolo.
5. Il critico parte insieme al revisore e alla CI, non dopo: si lanciano nello stesso momento e i giri di correzione si fanno su tutti e tre i risultati.
6. Lo sviluppo si anticipa su file disgiunti (tappe che non si toccano partono subito, in parallelo); le unioni restano nell'ordine del piano.
7. Una PR in bozza fa solo Linux e 1 giro di E2E; Windows e i 3 giri partono quando la PR è pronta. Dopo un aggiornamento pulito di `main` (unione di git senza conflitti né modifiche a mano) di una head che ha già passato i 3 giri, gli E2E sono 1 giro: lo calcola `scripts/controlli_pr.py giri`, non un'etichetta, e `unisci-tappa.sh` lo rifà prima di unire.

Fonti delle regole 5 e 6: decisioni di Carlo del 07/12/2026, per la richiesta di velocità del capo. Fonte della 7: decisione del capo del 07/12/2026.
8. Memoria del PC (07/12/2026): `scripts/avvia-regia.sh` avvia le regie senza server MCP (`--strict-mcp-config` con elenco vuoto, verificato: esclude anche Playwright del plugin). `scripts/pulisci-memoria.ps1` chiude `tail`/`bash`/`cmd`/`gh`/`sleep` orfani da oltre 30 minuti e i server MCP Playwright; mai `claude.exe`. Con `-Prova` elenca soltanto.
   Attività pianificata ogni 30 minuti, senza amministratore:
   attiva `schtasks /Create /SC MINUTE /MO 30 /TN "SearchJob pulizia memoria" /TR "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File C:\Users\volob\Desktop\SearchJob\scripts\pulisci-memoria.ps1"`;
   disattiva `schtasks /Delete /TN "SearchJob pulizia memoria" /F`; stato `schtasks /Query /TN "SearchJob pulizia memoria"`.
   Lo script spegne anche WSL (`wsl --shutdown`) se vmmemWSL è acceso ma nessuna distribuzione gira.
   Regola: gli script `.sh` si lanciano solo con Git Bash (`C:\Program Files\Git\bin\bash.exe`), mai con `bash` da PowerShell, che finisce su `System32\bash.exe` e riaccende WSL.
   Il log è `%LOCALAPPDATA%\SearchJob\memoria.log` (una riga per giro: memoria libera prima e dopo).
9. Modelli: esecutori su sonnet; opus solo per privacy, sicurezza, contratti tra moduli o dopo un fallimento su sonnet. La retrospettiva di blocco confronta i fallimenti dei due modelli (07/12/2026).
10. Esecutori corti: verso 150k di contesto o 150 turni, commit, push e nota di passaggio (fatto, mancante, prossimo passo, file); la regia lancia un esecutore nuovo dalla nota.
11. Push solo a fine giro di lavoro, mai a ogni commit; la CI la aspetta la regia, non l'esecutore.
12. Log e artefatti CI: mai Read sopra i 30 KB, si usa `scripts/rossi-ci.sh <pr|run>` (al massimo 40 righe).
13. Contesto della regia: verso 150k si propone `/compact` a Carlo (la regia non può farlo da sola); a fine tappa si compatta se il comando è disponibile. Lo stato sta già nel repo.
14. `scripts/stato-lavori.sh` ha la riga «Coda CI»: si guarda prima di lanciare altro (errore 917).
15. `gh pr ready` si lancia PRIMA dell'ultimo push, oppure solo quando il run del push è già partito: altrimenti il run del push (da bozza) può annullare per concurrency quello “pronta” e restano solo 7 controlli (decisione di Carlo, 07/12/2026).
16. Un'anteprima va al capo solo con screenshot veri e un critico visivo fresco con voto ≥ 9 su qualità visiva e chiarezza (Carlo, 08/12/2026).
17. Prima di disegnare si misura lo spazio con i testi veri più lunghi (Carlo, 08/12/2026).
