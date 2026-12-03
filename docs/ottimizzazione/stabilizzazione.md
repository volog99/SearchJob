# Stabilizzazione (S1–S6) — retrospettiva

Piano: `docs/superpowers/plans/2026-12-02-stabilizzazione.md` (registro con l'esito di ogni tappa).
Inventario di partenza: `inventario-2026-12-02.md`. Scritta il 03/12/2026 a chiusura di S6.

## Numeri prima → dopo
| Misura | Prima (02/12) | Dopo (03/12) | Fonte |
|---|---|---|---|
| Errori mypy | 644 su Windows, 270 su Linux | 271 su entrambi (= base) | log CI, `mypy.sh` |
| Errori biome / `tsc` nei test | 425 / 95 | 0 / 0 | registro S1 |
| Import interni tra moduli | 239 | 163 (cricchetto in `backend/confini-base.txt`) | registro S4 |
| Test del backend | 387 s in locale prima di S3 (1974 test in 187 s dopo) | 2058 su Linux in 160–185 s, 2038 + 21 saltati su Windows in 263–264 s | log CI, run 47079277388 e 47084395160 |
| Test unitari del frontend | non giravano in nessuno script | 361, in `quick.sh` e `check.sh` | log CI |
| E2E | instabili su Windows | 223 test, 3 giri per sistema a ogni PR | `check.yml` |
| Anonimizzazione (`test_pseudonymize.py:40`) | soglia ≥ 98 % | **42 dati personali trovati su 42 (100 %)** nei 10 casi finti di `tests/fixtures/privacy/cases.json` | calcolo del 03/12 con la stessa logica del test |

L'anonimizzazione al 100 % vale sui casi finti: sono 10 testi scritti per il test, non testi veri. La soglia del
98 % resta il controllo; il numero dice che oggi non c'è margine perso, non che sui testi veri sia perfetta.

## Stabilità della CI (03/12/2026, ultimi 80 giri del workflow)
- 121 giri di E2E su Windows e 130 su Linux tra successi e fallimenti (i giri annullati non contano).
- Rossi isolati su Windows, mai ripetuti nello stesso test, mai su Linux. Sono due forme dello stesso guasto: il
  browser non riceve i file dell'interfaccia dal server Vite di sviluppo (porta 5180).
  - `ERR_CONNECTION_REFUSED` sulla pagina: `admin.spec.ts:168` (run 47057174081) e `sign-up.spec.ts:112` (run
    47085345292, PR #18, giro 3). In quest'ultimo log Vite non risulta caduto: due test partiti nello stesso secondo
    sullo stesso server sono passati, è stata rifiutata una sola connessione.
  - pagina vuota dopo `goto` per 30 s: `board.spec.ts:90` (run 47071677794), `dashboard.spec.ts:213` (run
    47081265933, PR #19) e `grafica-rimandate.spec.ts:73` (run 47083424247, PR #22), 3 giri su 79. La schermata è
    tutta `#121212`, la tela scura di base di Chromium, non il `#141311` del body dell'app: non era arrivato neanche
    il CSS di `main.tsx`. Quindi non c'entrano le pagine provate.
  - Le righe dell'ottimizzatore di Vite («scanning/bundling dependencies») compaiono in 42 giri su 60 controllati (28 su 30 su Windows),
    verdi compresi e anche su Linux: non sono la causa.
  - **Causa comune provata il 03/12** con la prima traccia vera (run 47095353350, PR #24, giri 2 e 3 su Windows:
    `profile-sheet.spec.ts:89` e `commute.spec.ts:17`): la console del browser ha `net::ERR_CONNECTION_REFUSED` su
    un solo modulo (`src/components/ui/sonner.tsx`, `/@react-refresh`) mentre Vite rispondeva al resto; senza quel
    modulo l'app non parte. Non provato il meccanismo (Node, Vite o la rete di Windows).
  - Prima: **osservati, non riprodotti**, perché la traccia mancava. In S6 la traccia
    accesa in ogni test ha mostrato la richiesta fallita (errore 420), ma ha anche fatto fallire 4 giri Windows su 6
    contro 0 su 57 delle altre PR nelle stesse ore: ora è spenta e si accende a mano su un giro (errore 424).
    Con il server di sviluppo come causa, il rimedio di struttura è far girare gli E2E sull'interfaccia compilata (`vite build` +
    `vite preview`: pochi file invece di centinaia di moduli per pagina). Oppure, meglio ancora, l'interfaccia compilata servita
    dal backend come nell'app vera. Non applicato in S6: cambia l'infrastruttura degli E2E di tutte le PR (serve l'ok).
- Sulla PR #17 anche `notes.spec.ts:191` e `user-settings.spec.ts:87` (attesa scaduta su `fill`), solo su Windows:
  annotati come osservati, non analizzati.
- Sulla PR #24 (run 47093739390, Windows giro 2) `settings.spec.ts:138`, test di T6: la pagina Sistema era caricata
  ma «App ID» è comparso dopo i 5 s di `expect` (la schermata lo mostra in fondo). Non è la pagina vuota; osservato.
  Lo stesso rosso ha mostrato che la traccia non veniva mai registrata (`--trace off` in `e2e.sh`, errore 423): tolto il valore fisso.
- Un rosso del backend su Linux, `test_outreach_respects_send_window`: con 8 aziende a id casuali 1 volta su 128
  finivano tutte nella stessa variante. Il codice è giusto; il test ora usa id fissi, 4 in A e 4 in B (errore 422).
- I rossi ripetuti in ogni giro (bacheca su schermo stretto, SFL, numero di query del Pannello) venivano da
  modifiche dei branch in lavorazione, non da instabilità dei test.

## Tempo della CI e proposta su pytest in parallelo
Job «Backend, tipi, lint e build» (run 47079277388 e 47084395160):

| Sistema | Job | `check.sh` | di cui pytest | quota pytest |
|---|---|---|---|---|
| Windows | 6,6–7,2 min | 339–347 s | 263–264 s | 76–78 % |
| Linux | 4,1–4,6 min | 204–238 s | 160–185 s | 78 % |

Gli E2E su Windows durano 4,7–6,9 min a giro. Su una PR si aspetta il job più lungo, quindi oggi il collo di
bottiglia è il job Windows del backend (7,2 min), ma solo di poco.

`pytest-xdist` non è una dipendenza. **Proposta (serve l'ok dell'utente, è una dipendenza nuova di sviluppo,
licenza MIT):** `pytest -n 4` nel job di CI. I test usano già un database per processo (S3), quindi sono pronti.
Stima: pytest su Windows da ~264 s a ~90–120 s (4 vCPU del runner, meno l'avvio dei processi), job da ~7 a
~4,5 min. Il guadagno sulla PR però è piccolo: si passa ad aspettare il giro E2E Windows più lento, cioè da ~7,2 a
~6–7 min (0,3–1 min per PR). Consiglio: non aggiungerla adesso; vale la pena solo se si accorciano anche gli E2E
su Windows o se si torna a lanciare la suite sul PC.

## Consumo
Il consumo per tappa (token dei subagent, chiamate, tentativi) si misura sulla sessione di regia con
`py -3 -I scripts/token_audit.py <sessione>.jsonl` (`sessione-token.md`): lo aggiunge il coordinatore, perché i
subagent non vedono la sessione principale.

## Sprechi e regole nuove
- Un rosso raro senza traccia non si può spiegare: si accende la traccia su un giro (`scripts/e2e.sh --trace
  retain-on-failure`) e si corregge solo dopo averla letta (errore 420). Accesa in ogni test pesa troppo su Windows
  (errore 424): uno strumento che gira in ogni test si misura sui 3 giri Windows prima di lasciarlo acceso.
- La guida d'uso descriveva ancora la verifica solo in locale: una regola di lavoro nuova si cerca in tutti i
  documenti (errore 421).

## Prove reali
Avvio da `Avvia SearchJob.bat`, ricerca vera sulle fonti attive e bacheca da tastiera: passi in
`docs/prove/stabilizzazione.md`, da fare a mano dall'utente. Fino all'esito, S6 resta aperta solo per questa parte.
