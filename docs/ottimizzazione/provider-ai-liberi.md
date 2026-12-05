# Provider AI liberi (P1–P5) e chiusura di JS e formati (J4–J7-bis) — retrospettiva

Piani `docs/superpowers/plans/2026-12-04-provider-ai-liberi.md` e `docs/superpowers/plans/2026-12-04-js-formati.md`
(tappe J4–J7-bis eseguite nello stesso blocco, 04-05/12/2026). Prova reale e passi per l'utente in
`docs/prove/2026-12-05-provider-ai-liberi.md`.

## 1. Consumo per tappa (token dei subagent, dati della regia)

| Tappa | PR | Esecuzione | Giro correttivo dopo la revisione |
|---|---|---|---|
| P1 politica e runner | #65 | ~180k | sì (MRZ con OCR rumoroso, gettoni per utente e documento, ricordo dell'immagine solo col documento) |
| P2 scelta iniziale | #71 | ~163k | sì (`cloud_image_ok` nella 0101, riserva dal PC al cloud, pulsanti spenti durante la lettura) |
| P3 annunci, siti, Lettore di foto | #74 | ~221k | no |
| P4 documenti dell'utente | #76 | ~356k | sì (testo d'identità tolto in attesa della conferma, CV corto non è «Patente», dubbio solo per foto e PDF) |
| J4 widget e feed | #68 | ~293k | sì (loc delle immagini, niente POST nei passi, entità in ogni codifica, tetti) |
| J5 allegati | #67 | ~262k | sì (abbinamento per documento, identità mai legata, oggetti incorporati) |
| J6 dati grezzi | #72 | ~276k | sì (dati grezzi cancellati con profilo e utente, scrittura fuori dalla sessione) |
| J7 prova di accettazione | #73 | ~133k | no |
| J7-bis annunci falsi e import | #75 | ~168k | sì (indizio d'annuncio obbligatorio, chiavi solo verso servizi noti) |
| PR di registro | #69 | ~35k | — |
| Revisioni indipendenti (9) | — | 41–73k l'una, ~370–660k in tutto | — |

Totale delle tappe ~2,09 milioni di token, più ~0,37–0,66 milioni di revisioni: **~2,5–2,75 milioni**. La tappa più
cara è P4 (~356k, 1,6-2 volte le altre): tocca 7 file di 4 moduli del backend più il frontend e una regola nuova («nel dubbio è
identità»). P5 (questa chiusura) la misura la regia con `token_audit.py`.

**Giri correttivi: 7 tappe su 9.** I difetti Medi trovati in revisione hanno quasi sempre una di tre forme:
1. **dato riservato scoperto in uno stato intermedio** (P1 gettoni, P4 testo con la MRZ in attesa della conferma, J5
   identità legata a un annuncio);
2. **dato nuovo che resta dopo una cancellazione o scritto con la sessione aperta** (J6);
3. **riconoscitore senza il caso negativo** (P4 CV corto letto come patente, J7-bis lista di fornitori letta come
   annunci, prima ancora l'errore 635).

## 2. Sprechi
1. **Revisione che trova sempre gli stessi tipi di difetto:** le tre forme qui sopra non erano nelle domande
   dell'autorevisione, quindi ogni esecutore le ha lasciate alla revisione (un giro correttivo costa 30-60k).
2. **`commit.sh` senza trailer nei worktree** (errore 619, già in J): ogni esecutore ha fatto i commit a mano.
3. **Worktree non rimovibili mentre l'agente aspetta la CI** (errore 651): `unisci-tappa.sh` falliva in silenzio, pulizia
   rimandata a mano.
4. **Errore di regia in P2** (errore 650): l'incarico vietava `documents/**` mentre il piano chiedeva
   `Document.cloud_image_ok` nella 0101; la colonna è arrivata solo nel giro correttivo.
5. **Annunci falsi trovati solo nella prova di J7** (errore 635): costo una tappa in più (J7-bis, ~168k) più la
   ripetizione della prova in P5.
6. **Spec con regole in contrasto** (errore 641, P3: filtro nel runner per tutti i `FREED_ROLES` contro nessuna
   regressione): risolto dall'esecutore con una deviazione scritta, ma scoperto solo in esecuzione.

## 3. Cosa ha funzionato
- **Politica in un punto solo** (`privacy/destination.py`, funzione pura con test di ogni cella): P2, P3 e P4 l'hanno
  usata senza filtri a mano, e i test AST di P3 impediscono che `local_only` ritorni.
- **Deviazioni scritte nella PR** in ogni tappa P: la regia le ha viste prima della revisione.
- **J7-bis con 20 mutazioni** e test di importazione isolata: il difetto 635 non torna senza un test rosso.
- **Prova reale leggera in P5** (4 siti, ~50 s di browser, server con dati finti): conferma senza AI né cloud.

## 4. Ottimizzazioni applicate subito (questa PR)
1. **Autorevisione dell'esecutore** (`.claude/skills/searchjob-dev/SKILL.md`, «Fine milestone», e
   `.claude/agents/esecutore-tappa.md`): tre domande nuove dalle forme dei Medi: `data=` dichiarato per ogni invio
   all'AI; dato riservato protetto anche negli stati intermedi e dato nuovo cancellato con profilo e utente; test del
   falso positivo per ogni riconoscitore. Il revisore (`.claude/agents/revisore-pr.md`) controlla le stesse cose.
2. **`scripts/commit.sh`:** trailer da `SEARCHJOB_TRAILER` o dalla cartella `.git` comune (anche nei worktree); senza
   trailer si ferma prima di `git add` (`NO_TRAILER=1` per un commit senza). Il file `searchjob-trailer` nella
   cartella `.git` comune va scritto una volta dalla regia: oggi non c'è.
3. **`scripts/unisci-tappa.sh`:** un worktree in uso non sparisce più in silenzio: stampa il comando per toglierlo.
4. **`docs/ottimizzazione/processo-di-lavoro.md`, «Incarichi brevi»:** i file vietati si confrontano con la colonna
   «File» della tappa nel piano.
5. **Regole di privacy** allineate a `run_role(data=, consents=)` e `privacy/destination.py` in skill, agenti,
   architettura e spec principale (`local_only` e `local_reading` non esistono più nel codice).

## 5. Proposte per la regia (non applicate)
- **Tappe più piccole:** P4 (~356k) e J4 (~293k) sono le più care e hanno avuto un giro correttivo. Una tappa che tocca
  più di ~6 file di codice in moduli diversi si divide in due PR (backend, poi interfaccia).
- **Spec letto «contro sé stesso» prima del piano:** una passata che cerca regole in contrasto (come §4.4 contro §6)
  costa poco rispetto a una deviazione scoperta in esecuzione.
- **Prova reale leggera in ogni tappa che aggiunge un lettore di pagine** (una pagina vera, ~5 s), non solo alla fine
  del piano (lezione di 635).
