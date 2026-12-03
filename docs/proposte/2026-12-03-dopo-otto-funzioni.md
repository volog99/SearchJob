# Proposta — lavoro dopo le tappe T6–T17 (03/12/2026)

**Stato (03/12/2026): blocco chiuso.**
- 1 errori per tappa: **fatta** (#37).
- 2 `check.sh` più veloce con `pytest-xdist`: **fatta** (#36).
- 3 vista Mappa nel mockup: **fatta** (artefatto aggiornato, nessuna PR).
- 4 token per tappa: **fatta** (#37).
- 5 rossi E2E casuali su Windows: **rimandata**.
- 6 email codificata `%40` nei link: **rimandata**.
- 7 EURES e fonti remote: **fatta**, accese di serie (#38).
- 8, 9 e 10: **non si fanno** (decisione dell'utente, 03/12/2026).

**Decisioni dell'utente (03/12/2026):** voci 1–4 **approvate** (la 2 con l'eccezione `pytest-xdist`, MIT, solo
come dipendenza di sviluppo, registrata in `AGENTS.md`); 5 e 6 **rimandate**; 7: EURES e fonti remote **accese**
(lo fa una PR a parte); 8–10 **non si fanno**. Voci 1 e 4 nella PR «Processo: errori per tappa e token per subagent».

**Stato prima della decisione:** proposta. Viene dopo la fase 6 (prove a mano dell'utente in
[`../prove/stabilizzazione.md`](../prove/stabilizzazione.md)): un difetto trovato lì passa davanti a tutto.
Fonti: `ottimizzazione/errori.md` (nessuna voce dichiarata aperta: `grep -n -i "aperta\|da fare\|non risolt"` trova
solo regole), roadmap, [`../ottimizzazione/stabilizzazione.md`](../ottimizzazione/stabilizzazione.md),
[`../ottimizzazione/otto-funzioni-retrospettiva.md`](../ottimizzazione/otto-funzioni-retrospettiva.md) e le note
della regia del 03/12/2026. Costi in PR stimati; tempi della CI misurati in `ottimizzazione/velocita-sviluppo.md`.

In ordine di raccomandazione (la consigliata in cima):

| # | Cosa | Perché | Costo | Raccomandazione |
|---|---|---|---|---|
| 1 | **Niente più conflitti fra PR parallele:** ogni tappa scrive le sue voci in un file di errori suo (`ottimizzazione/errori-<tappa>.md`) e la riga del registro nella descrizione della PR; la PR di chiusura del blocco le riunisce in `errori.md` e nel registro. La pagina «Errori» dell'app legge solo `errori.md`, quindi non cambia codice | Lo spreco più grande misurato: 59 giri di CI su 85 (69 %) partiti su un'unione di `main` nel ramo, 3 commit solo per rinumerare voci | 1 PR di soli documenti (AGENTS.md, processo, skill) | **Fare**, prima del prossimo blocco in parallelo |
| 2 | **`check.sh` Windows più veloce** con `pytest -n 4` (`pytest-xdist`, MIT, dipendenza di sviluppo) | Oggi è il job più lento: 10,7–13,0 min contro E2E Windows 4,2–6,6 e `check.sh` Linux 5,7–7,1. Il 02/12 il consiglio era «non ora» perché il collo di bottiglia erano gli E2E Windows: dopo #25 la condizione è cambiata. I test hanno già un database per processo (S3). Guadagno reale non misurato | 1 PR; **serve un'eccezione alla regola «nessuna dipendenza nuova»** | **Fare**, se l'utente approva la dipendenza |
| 3 | **Vista Mappa nel mockup** collegato allo spec (scelta Elenco/Mappa negli Annunci, T16) | Cambia la disposizione di una pagina usata spesso: per AGENTS.md («Mockup e spec») va nel mockup, oggi manca | 1 PR di soli documenti (Artifact e spec) | **Fare** |
| 4 | **Token per tappa misurati:** `token_audit.py` legge anche la cartella `subagents/` e somma per subagent | Oggi il consumo per tappa è «non misurato»; la retrospettiva ha dovuto sommare i campi `usage` a parte | 1 PR piccola (script e test) | **Fare**, insieme alla 1 se possibile |
| 5 | **Rossi E2E casuali su Windows:** `settings.spec.ts` (1 volta su Windows dopo #31, verde al giro dopo), `admin.spec.ts:168` `ERR_CONNECTION_REFUSED` (da confermare che non torni con l'interfaccia compilata, #25), `notes.spec.ts:191` e `user-settings.spec.ts:87` mai analizzati | 7 dei 16 giri rossi del blocco erano E2E Windows in un giro solo. Senza traccia non si corregge (errore 420) | 1 PR per famiglia, solo con una traccia in mano | **Rimandare:** si osservano i prossimi giri; si accende la traccia a mano (errore 424) alla prossima ricomparsa |
| 6 | **Email codificata (`%40`) nella query del link di un annuncio:** la maschera MCP non la riconosce | Sono dati dell'annuncio, non dell'utente: rischio basso | 1 PR piccola (`privacy`, con test) | **Rimandare**, da unire a una prossima PR di `privacy` |
| 7 | **EURES e fonti remote** (Jobicy, Himalayas, WWR, HN) spente di serie | Accenderle è un interruttore nelle Fonti, non lavoro di codice; serve sapere se l'utente le vuole | 0 PR | **Decide l'utente**, dopo la ricerca vera della prova a mano |
| 8 | **T14, nome proprio non riconosciuto** (azienda o luogo fuori dal profilo) segnalato «da verificare» e non tolto | Rischio accettato in T14: toglierlo cancellerebbe anche nomi veri | — | **Non fare**, salvo casi veri nella prova |
| 9 | **Openjobmetis** con lettore diretto (T9 l'ha lasciata sugli avvisi email) | `robots.txt` e sitemap dietro Incapsula: leggerla vorrebbe dire aggirare una protezione | — | **Non fare** |
| 10 | **Chunk `NotesPanel`** (543 kB, caricato a richiesta) | S5 ha verificato che dividerlo non carica meno: alleggerirlo vuol dire cambiare l'editor | molte PR | **Non fare** |

Note:
- `check.sh` più lento e coda: con fino a 6 PR aperte sui 20 job (una PR ne usa 8) la CI fa coda; la voce 1 riduce
  anche i giri, la voce 2 la durata.
- Dopo la scelta dell'utente, ogni voce approvata segue il flusso a sei fasi (AGENTS.md): le voci 2, 4, 5 e 6
  hanno bisogno di uno spec breve o della sola sezione del piano, le 1 e 3 sono documenti.
