# Prototipo cliccabile del riordino del layout

## Cos'è
Una pagina HTML unica che simula tutta l'app (pagine, finestre, stati globali) con dati finti, per giudicare il
riordino del layout prima di scrivere lo spec. Non è codice dell'app e la CI non la controlla.

- Artefatto: https://claude.ai/artifact/VFBbFEvLRQHKoyS6Z7nXcm (slug `e4bad264-c679-47cd-8391-f0270ca48f7a`,
  ultima versione pubblicata `1796337480-b2e1`).
- Mockup Design precedente (tavole Grafite): https://claude.ai/artifact/DUav8gvnioRtboeQ89ztnE.
- Brief dei blocchi: `BRIEF-BLOCCHI.md`; funzioni che richiedono backend nuovo: `BACKEND-NUOVO.md`.
- Critica del mockup e ricerca UX: `../critica-mockup.md`, `../ricerca-ux.md`.

## File
- `index.src.html`: sorgente (pagine, dati finti, script); contiene i segnaposto `/*PRECISO*/` e `<!--SPRITE-->`.
- `preciso.css`: stile della direzione «Scuro preciso»; `sprite.txt`: icone SVG.
- `build.py`: unisce i tre file in `index.html` (escluso da git con `.gitignore`: 300 KB rigenerabili in un secondo).
- `crawl.py`, `keys.py`: controlli Playwright di link e tastiera (si lanciano a mano, non in CI).

I blocchi di script preparati a parte durante il lavoro (per esempio quello delle finestre) sono già dentro
`index.src.html`: non servono file separati.

Nel sorgente del repo il telefono della persona finta è `333 000 0000` come altrove; la versione pubblicata
`1796337480-b2e1` ha ancora un numero di formato realistico: si allinea alla prossima pubblicazione.

## Ricostruire
```
py -3 -I build.py
```
Scrive `index.html` accanto a sé; i percorsi sono relativi alla cartella dello script.

## Ripubblicare
1. Leggere la versione live (`get_artifact` sullo slug). Se è diversa da quella annotata qui, l'utente ha fatto
   modifiche con il pulsante «Modifica»: leggerle (`read_artifact`) e portarle prima in `index.src.html`.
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

## Stato (04/12/2026)
- Direzione «Scuro preciso»: accento lime `#C5F03A`, carattere Geist.
- Tutte le pagine disegnate; ultimo controllo completo: 2229 elementi cliccati, 0 guasti.
- Dubbi aperti per l'utente:
  - 2 chiavi con password più Ollama (come si presentano le chiavi dei provider);
  - i conteggi delle schede di Annunci sono fissi (non seguono i filtri).
- Prossimo passo: giudizio dell'utente sul prototipo, poi spec del riordino layout con il backend di
  `BACKEND-NUOVO.md`.
