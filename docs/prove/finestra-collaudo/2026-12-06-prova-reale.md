# Prova reale della finestra del collaudo (06/12/2026, Windows, main e26dcefa)

Ambiente: A (capo, :8020) e B (carlo, :8021) sullo stesso commit, dati temporanei e registro condiviso in `<tmp>/prova/`. Ollama spento, quindi browser Playwright a 560x820. Solo dati finti. Server fermati, worktree tolto.

1. ✓ Script su B. `collaudo.py --porta 8021 giro-nuovo` dà «Giro 1 aperto». `inizia AVV-01` e `esito AVV-01 difetto --gravita grave --causa app --titolo prova --screenshot finto.png` danno «difetto (prova 1)», rc=0. `GET /collaudo/stato` da A, come amministratore: `carlo` = difetto grave, screenshot webp salvato.
2. ✓ Colonna capo. Da A, `POST /collaudo/esiti colonna=capo` dà 200. Lo stesso su B dà 403 «Questo server scrive solo la colonna carlo». Su A la colonna carlo dà 403 (è il simmetrico).
3. Finestra `/collaudo` di A a 560x820 (screenshot 01-05 in `<tmp>/prova/`):
   - ✓ l'esito di Carlo compare senza ricaricare: AVV-02 ok da script, nella pagina «Carlo: Ok» senza reload.
   - ✓ incolla screenshot: `ClipboardEvent` sintetico con PNG, miniatura nella scheda (03-incolla.png). È un evento simulato, non un Ctrl+V vero dagli appunti di Windows.
   - ✓ Esc con il modulo aperto: esito, nota e miniatura restano (04-dopo-esc.png). Esc non torna all'elenco con il modulo aperto: ho assunto che sia voluto.
   - ✓ ritorno all'elenco sulla voce lasciata: AVV-29 dopo «Elenco» è alla stessa posizione (top 394 px prima e dopo) e ha il focus. Per AVV-02 la riga è evidenziata (05).
   - ✓ «Salva e vai alla prossima da fare»: da AVV-03 si va alla scheda AVV-04, la prima capo da fare.
   - ✓ righe del Monitor: AVV-04 capo, con `POST /private/monitor/demo` (scenari base ed errore) durante la prova, dà «Monitor · prova 1 di Capo · 9 righe» (attività, documento, fonte, AI, errore fonte).
   - Nota: i miei eventi di rete (404 e 401 da fetch) non producono righe. Il Monitor registra solo eventi del bus, quindi AVV-03 ha 0 righe: atteso.
4. ✓ `stato`, `stato --difetti`, `copia`, `pubblica pub\`, con note e titoli-spia `SPIA-NOTA-XYZ`, `SPIA-TITOLO-XYZ`, `SPIA-NOTA-CAPO`:
   - Nessuna spia nell'output dei comandi né in `checklist.json` e `meta.json`. `stato` mostra solo conteggi e «AVV-06 medio PR 777».
   - `checklist.json` per AVV-06: `stato`=❌, `capo`="da fare", `pr`=[777], `nota`="".
   - La chiave (`.chiave-carlo`) non è nello zip, né per nome né per contenuto.
   - Osservazione, non difetto: lo zip di `copia` contiene `esiti.jsonl` con note e titoli (è il giro intero, resta in locale). Se «nessun file» includeva lo zip, va deciso.
5. ✓ Riavvio di B tra `inizia AVV-08` ed `esito AVV-08 ok`: kill del processo, nuovo avvio, esito rc=0. Stato: `inizio_stimato=true`, `monitor_parziale=true`, inizio = fine meno 2 minuti.

Difetti trovati: nessuno. Limiti: i miei screenshot 06-09 (run_code) non sono stati salvati; restano 01-05 e `finto.png`. Incolla e Win+Maiusc+S non provati con gli appunti veri di Windows.

Gli screenshot (01-05) restano sul PC, nella cartella temporanea della prova: non sono nel repo.
