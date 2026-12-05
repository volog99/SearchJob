# Brief comune: correzioni della critica degli agenti (05/12/2026)

## Dove e cosa
- Cartella: `C:\Users\volob\Desktop\SearchJob\.claude\worktrees\agent-aff9dd7a7f47c37b6\docs\design\prototipo`,
  branch `prototipo-variante-f` (PR 96, bozza). Lavori direttamente qui, un blocco alla volta: nessun altro agente
  tocca questi file mentre lavori.
- Elenco dei problemi: `CRITICA-AGENTI.md` (righe `| C<n> |`). Le **scelte dell'utente** sono nella sezione
  «Scelte dell'utente (05/12/2026)»: prevalgono sulle soluzioni proposte nella tabella e sulle «Proposte iniziali».
- Le tue voci: quelle la cui colonna Area **comincia** con le parole indicate nel tuo incarico (per esempio
  «grafica / usabilità» è di chi ha «grafica»). Le voci di un altro blocco non le tocchi, salvo che la tua correzione
  le renda inevitabili: in quel caso lo scrivi nel registro.
- Prove dei critici (screenshot): `C:\Users\volob\AppData\Local\Temp\claude\0f87262152d09371\21c45361-fda8-4674-9ca5-93b20ea5c2bc\scratchpad\critica-agenti\<critico>\`.

## Come si lavora sul prototipo
- Leggi `README.md` (build, crawl, keys) e la struttura di `index.src.html` prima di cambiarlo (Grep, poi solo le
  righe utili). Stile: variante F in fondo a `preciso.css`. Riusa classi, componenti, dati e helper esistenti; niente
  stili duplicati; niente `confirm()`, conferme inline, azioni distruttive con Annulla nel toast.
- Testi in italiano chiaro, niente gergo. Dati finti coerenti con quelli già presenti.
- Regole del progetto che nessuna correzione può violare: niente testo all'AI cloud senza pseudonimizzazione;
  documenti d'identità al cloud e come allegati solo con conferma ogni volta; l'AI non inventa fatti sull'utente;
  CAPTCHA mai risolti in automatico (l'utente li risolve); credenziali mai all'AI cloud; nessun campo del profilo
  obbligatorio. L'interfaccia deve dire solo il vero.
- Se una funzione richiede backend nuovo, aggiungila a `BACKEND-NUOVO.md` (sezione «Variante F»). Se una funzione
  esiste già nel backend, non va segnata come nuova (verifica con grep in `C:\Users\volob\Desktop\SearchJob\backend\searchjob\`).
- Se cambia lo spec dell'app, NON toccarlo: aggiungi una riga a `SPEC-DA-AGGIORNARE.md` (crealo se manca:
  | Sezione dello spec | Cosa cambia | Voce C / scelta |).

## Verifica (obbligatoria, numeri veri)
- `py -3 -I build.py`, poi da `C:\Users\volob\Desktop\SearchJob\backend`:
  `PYTHONIOENCODING=utf-8 uv run python <cartella>\crawl.py` (0 guasti) e `... keys.py` (tutte ok). Timeout lunghi,
  in background se serve.
- Screenshot a 1366×768 delle rotte toccate (script Playwright tuo nello scratchpad sopra, sottocartella
  `fix-<blocco>`), guardali e correggi ciò che è tagliato o sovrapposto. Al massimo 2 giri.
- Non pubblicare l'artefatto: lo fa la verifica finale.

## Registro e consegna
- In fondo a `CRITICA-AGENTI.md`, sezione «Registro correzioni» (creala se manca), una riga per voce:
  `- C<n>: fatto` oppure `- C<n>: fatto diversamente — <motivo breve>` oppure `- C<n>: non fatto — <motivo>`.
  Nessuna voce del tuo blocco resta senza riga.
- Commit piccoli in italiano con `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` e push sul branch.
  Mai committare `index.html` (è in .gitignore) né dati reali.
- Risposta finale massimo 8 righe: voci fatte / diverse / non fatte, esito di crawl e keys con i numeri, cose dubbie.

## Richiesta aggiunta dall'utente (05/12/2026) — per il blocco D
**Profilo › Suggerimenti:** nella pagina Profilo una sezione «Suggerimenti» in cui SearchJob indica documenti da
caricare, azioni e cose da fare per migliorare il profilo e quindi il CV (per esempio: attestato mancante per una
competenza citata, patente o certificazione richiesta spesso dagli annunci salvati, esperienza senza date, corso utile
per una lacuna ricorrente, dato non confermato). Ogni suggerimento: perché (da quali annunci o regole nasce), quanto
pesa sul punteggio, azione diretta (carica, conferma, apri corso) e «Non mi interessa». Niente fatti inventati.
Esiste già in parte nel backend, da riusare e citare in BACKEND-NUOVO.md solo per ciò che manca:
`cv/quality.py` (Suggestion), `jobs/learning.py` (Suggestion, Gap: lacune → corsi), `api/routes/courses.py`.
Collegarla con «Da sistemare» del CV e con i corsi, senza duplicarli.
