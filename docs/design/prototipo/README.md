# Prototipo cliccabile del riordino del layout

## Cos'è
Una pagina HTML unica che simula tutta l'app (pagine, finestre, stati globali) con dati finti, per giudicare il
riordino del layout prima di scrivere lo spec. Non è codice dell'app e la CI non la controlla.

- Artefatto: https://claude.ai/artifact/VFBbFEvLRQHKoyS6Z7nXcm (slug `e4bad264-c679-47cd-8391-f0270ca48f7a`,
  ultima versione pubblicata `1796510537-181e`, 05/12/2026: è la `1796509077-cdd9` dell'utente, fatta sopra la
  nostra `1796508196-1c8d` (voto 1–10 con quadrante, criteri a 4 livelli), meno la voce orfana «Profilo dai
  documenti» del Registro. Dal 05/12/2026 la fonte di verità è l'artefatto; il sorgente qui lo ricostruisce identico. Modifiche dell'utente per pagina: `MODIFICHE-UTENTE.md`; dettagli in `CRITICA-AGENTI.md`).
- Mockup Design precedente (tavole Grafite): https://claude.ai/artifact/DUav8gvnioRtboeQ89ztnE.
- Brief dei blocchi: `BRIEF-BLOCCHI.md`; funzioni che richiedono backend nuovo: `BACKEND-NUOVO.md`.
- Critica del mockup e ricerca UX: `../critica-mockup.md`, `../ricerca-ux.md`.

## File
- `index.src.html`: sorgente (pagine, dati finti, script); contiene i segnaposto `/*PRECISO*/` e `<!--SPRITE-->`.
- `preciso.css`: stile della direzione «Scuro preciso» (variante F in fondo al file); `sprite.txt`: icone SVG.
- `build.py`: unisce i tre file in `index.html` (escluso da git con `.gitignore`: 300 KB rigenerabili in un secondo).
- `crawl.py`, `keys.py`: controlli Playwright di link e tastiera (si lanciano a mano, non in CI).
- `tinte.py`: controlla su tutte le rotte che ogni riquadro con tinta segua la regola (catalogo titolo → significato
  nel file); `uv run python ../docs/design/prototipo/tinte.py ../docs/design/prototipo` (la cartella, non il file).
- `fonts/`: Inter 4.1 (`InterVariable.woff2` da github.com/rsms/inter, release v4.1) e Geist Mono 1.9.2
  (`GeistMono[wght].woff2` da github.com/vercel/geist-font), ridotti al sottoinsieme latino con `pyftsubset`.
  Licenza SIL OFL 1.1 (`Inter-OFL.txt`, `GeistMono-OFL.txt`). `build.py` li incorpora come data URI: nessun
  carattere da Google Fonts o da altre reti.
- Regole grafiche (tinte, arancio, bordi, caratteri, spazi, riduzione): commento «REGOLE GRAFICHE» in cima alla
  sezione variante F di `preciso.css`.

I blocchi di script preparati a parte durante il lavoro (per esempio quello delle finestre) sono già dentro
`index.src.html`: non servono file separati.

Il telefono della persona finta è `333 000 0000` come altrove, anche nella versione pubblicata.

## Ricostruire
```
py -3 -I build.py
```
Scrive `index.html` accanto a sé; i percorsi sono relativi alla cartella dello script.

## Ripubblicare
1. Leggere la versione live (`get_artifact` sullo slug). Se è diversa da quella annotata qui, l'utente ha fatto
   modifiche con il pulsante «Modifica»: portarle prima in `index.src.html`. Per avere la live su disco senza farla
   passare dal contesto: `read_file` con `paths: ["index.html"]` (la salva nella cartella `artifact-files` dello
   scratchpad); poi `diff` con l'`index.html` della base. Le righe aggiunte dall'utente possono avere fine riga LF in
   un file CRLF: confrontare dopo aver tolto i ritorni a capo (`tr -d '\r'`).
2. `py -3 -I build.py`.
3. `publish_files` (o `publish_version`) sullo slug con `base_version` uguale alla versione live; in caso di
   conflitto rileggere e unire, mai forzare.
4. Aggiornare qui la versione pubblicata.

## Rilanciare i controlli
Con l'ambiente del backend (che ha Playwright), dalla cartella `backend/`:
```
set PYTHONIOENCODING=utf-8
uv run python ../docs/design/prototipo/crawl.py ../docs/design/prototipo [rotta] --out <cartella temporanea>
uv run python ../docs/design/prototipo/keys.py <stessa cartella> "[\"pannello\",\"annunci\"]"
```
`crawl.py` clicca ogni elemento da stato pulito e scrive `crawl-test.html` e `crawl-out.json` nella cartella
`--out` (predefinita: `<temp>/searchjob-prototipo`); `keys.py` usa la stessa pagina per scorciatoie, Esc e focus.

## Stato (05/12/2026)
- Direzione «Scuro preciso», variante F «marcata»: lo stile del vecchio accento lime (`#C5F03A`, solo Geist) è
  sostituito. Tutto sta nei token in fondo a `preciso.css`.
  - Fondi: `#141518` e superfici da `#191A1D` a `#2A2C2F`.
  - Testi: `--tx` `#EFF0F3`, `--tx2` `#C9CBCD`, `--tx3` `#B8B9BB`, `--txd` `#8B8C8F`.
  - Arancione «lancetta» `#F67E42`: un solo uso, il segno di riferimento su una scala (regola 2 in `preciso.css`).
  - Caratteri: Inter per il testo, Geist Mono solo per chiavi, codici e file; tutti dentro l'app (`fonts/`).
- Tinte per significato, con bordo marcato e filo di luce in alto:
  - ghiaccio = tempo e scadenze;
  - salvia = valutazione;
  - sabbia = ricerche e fonti.
  - La mappa titolo → tinta è `ZT` in `index.src.html`.
  - Il pulsante «Bordi marcati» è tolto: resta solo l'intensità marcata.
- Ogni pagina ha la stessa struttura: titolo, poi filtri e azioni, poi il contenuto. Al passaggio del mouse e al focus
  c'è un effetto di risalto. I titoli non sono troncati con i puntini, tranne dove è voluto nelle tabelle.
- Aggiunte di questa variante:
  - costruttore «Nuova ricerca» a gruppi, con stima e ricerche salvate;
  - editor del CV a tre colonne;
  - eliminazione dei documenti con Annulla;
  - apprendimento di un sito con domande all'utente;
  - lettura animata dei documenti caricati, con 7 esempi;
  - stesso movimento per ricerca, valutazione, adattamento del CV, ATS e invio.

  Il backend che serve è in `BACKEND-NUOVO.md` (sezione «Variante F»).
- Movimento:
  - una sola curva `(.2,0,0,1)`, durate 160–240 ms e 70 ms tra un elemento e il successivo;
  - fonte e destinazione si accendono insieme;
  - contatori in cifre tabellari;
  - senza movimento (`prefers-reduced-motion`) si vede subito lo stato finale, e «Rivedi» mostra tre fermi immagine.
- Contrasti WCAG misurati sulle superfici da `#141518` a `#2A2C2F`:

  | Token | Contrasto |
  |---|---|
  | `--tx` | 12,3–16,0:1 |
  | `--tx2` | 8,6–11,2:1 |
  | `--tx3` | 7,1–9,3:1 |
  | bordi delle schede tinte | 3,8–5,1:1 |
  | `--txd` (segnaposto e testo spento) | 4,2–5,4:1 |

  `--txd` resta sotto 7:1 di proposito: non porta informazioni da leggere.
- Ultimo controllo completo (05/12/2026, dopo le correzioni dei 54 problemi di `CRITICA-UTENTE.md`): `crawl.py`
  3010 elementi su 78 rotte, 0 guasti; `keys.py` 86 controlli OK. `crawl.py` gira senza movimento
  (`reduced_motion`) e, se Chromium va in crash per memoria (succedeva dopo ~400 pagine su una rotta), rifà
  l'elemento in un contesto nuovo. Ruoli e modelli dell'AI si aprono con `#impostazioni-ai-ruoli` e
  `#impostazioni-ai-modelli`, rotte separate anche per il crawler.
- Il rosso degli errori (`--er`) misura 5,3–6,9:1: è sotto 7:1, ma non è cambiato in questo giro.
- Dubbi aperti per l'utente:
  - 2 chiavi con password più Ollama (come si presentano le chiavi dei provider);
  - i conteggi delle schede di Annunci sono fissi (non seguono i filtri).
- Verifica finale dopo i blocchi A, C, B, D (05/12/2026): registro completo (130 voci su 130); `crawl.py` 5022
  elementi su 81 rotte, 0 guasti; `keys.py` 102 OK; `tinte.py` 0 errori.
- Modifiche dell'utente portate (05/12/2026): la versione live `1796504333-f690` (fatta dall'utente con «Modifica»
  sopra `1796485337-6f1e`) è stata letta tutta, confrontata con la base ricostruita dal commit `e84933d8` e unita a
  tre vie al sorgente; elenco e conflitti in `CRITICA-AGENTI.md`. Applicate anche le scelte dell'utente su C22, C129,
  C130 e invio automatico. Controlli: `crawl.py` 4999 elementi su 80 rotte (tolta «La settimana»), 0 guasti;
  `keys.py` 102 OK; `tinte.py` 36 riquadri, 0 errori (catalogo esteso ai riquadri di Statistiche). Pubblicata
  `1796508196-1c8d`. Per unire di nuovo modifiche fatte nell'artefatto: base = sorgente del commit della versione
  da cui l'utente è partito, `build.py`, diff con la live, `git merge-file` su `index.src.html`.
- Allineamento all'artefatto dell'utente (05/12/2026, seconda volta): la live `1796509077-cdd9` è stata salvata su
  disco con `read_file` e confrontata con la base `1796508196-1c8d` ricostruita da `main`: 18 blocchi, tutti in
  `index.src.html` (stile del voto e dei livelli, voto 1–10 con quadrante in Annunci, Pannello, Mappa, Preferenze,
  Impostazioni › Valutazione e Statistiche, criteri e segnali a 4 livelli). Ricostruito, `index.html` è identico
  alla live byte per byte salvo i fine riga (le righe aggiunte dall'utente erano LF in un file CRLF). Tolta la voce
  «Profilo dai documenti» del Registro e pubblicata `1796510537-181e`. Controlli: `crawl.py` 5217 elementi su 80
  rotte, 0 guasti; `keys.py` 102 OK; `tinte.py` 36 riquadri, 0 errori (catalogo: «Voti degli annunci» al posto di
  «Punteggi degli annunci»). Elenco per pagina: `MODIFICHE-UTENTE.md`.
- Prossimo passo: giudizio dell'utente sul prototipo, poi spec del riordino layout con il backend di
  `BACKEND-NUOVO.md`.
