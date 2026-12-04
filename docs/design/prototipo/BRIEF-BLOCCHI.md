# Regole comuni per i blocchi del prototipo SearchJob

## Il prototipo
- Artefatto «Prototipo SearchJob»: slug e4bad264-c679-47cd-8391-f0270ca48f7a,
  https://claude.ai/code/artifact/e4bad264-c679-47cd-8391-f0270ca48f7a.
- Sorgente: questa cartella. Si modifica `index.src.html` e si ricostruisce con `build.py`, che mette dentro
  preciso.css e le icone.
- È una pagina unica con routing su hash e una barra laterale. Si usa solo su PC, a 1366×768.

## Prima di toccare il sorgente
- Leggi la versione live con mcp__claude-artifacts__get_artifact, poi read_artifact.
- Confronta la versione live con il risultato di build.py sul sorgente attuale. Se è diversa, l'utente ha salvato
  modifiche dalla pagina con il pulsante «Modifica»: portale nel sorgente prima di tutto. Le sue modifiche non si
  perdono mai.

## Come lavorare
- Leggi prima la struttura di index.src.html, cioè le rotte, i dati finti e gli helper già presenti. Riusa
  componenti, classi e dati che ci sono già. Non riscrivere ciò che funziona e non duplicare gli stili.
- Stile «Scuro preciso»:
  - fondo nero-bluastro e un solo accento lime #C5F03A;
  - Geist per il testo e Geist Mono solo nelle colonne delle tabelle, per codici, tasti e orari in colonna; i
    numeri dentro le frasi in Geist normale con tabular-nums;
  - griglia di 4 px e testo mai sotto i 12 px;
  - un solo pulsante primario per vista;
  - ogni attesa ha un segnale e un testo; ogni stato vuoto ha un'azione concreta;
  - niente effetto AI, niente confirm(); le conferme sono inline; le azioni distruttive hanno un «Annulla» nel
    toast.
- Dati finti, realistici e coerenti con quelli che ci sono già:
  - Rossi Logistica ha 86 punti;
  - la soglia è 65;
  - il budget AI è 0,38 € su 5,00 €;
  - colloquio Gardini alle 16:30, offerta Coop;
  - le 3 chiavi con OpenRouter rifiutata (401);
  - i 4 annunci salvati;
  - i 14 dati della Fedeltà ai fatti.
- Contenuti veri delle pagine (solo lettura, prima Grep/Glob):
  - le rotte in `frontend/src/routes` del repo;
  - lo spec principale docs/superpowers/specs/2026-11-08-searchjob-design.md (solo le sezioni utili);
  - le tavole Grafite del mockup Design (slug DUav8gvnioRtboeQ89ztnE, solo lettura: mcp__claude-artifacts__list_files
    e read_file), che hanno già struttura e contenuti di molte pagine;
  - le copie di lavoro temporanee delle tavole (non salvate nel repo).
- Mostra solo funzioni che l'app ha o che lo spec prevede. Se aggiungi un elemento che richiede backend nuovo,
  annotalo nel rapporto.
- Ogni tasto, link e pulsante che aggiungi deve portare dove deve. Questo vale anche per i collegamenti verso le
  pagine già fatte e da quelle verso le nuove: sostituisci i link che oggi puntano ai segnaposto.

## Pubblicare
- mcp__claude-artifacts__publish_files sullo stesso slug, con base_version uguale alla versione live. In caso di
  conflitto rileggi e unisci; non forzare mai.
- Verifica dopo la pubblicazione:
  - in Playwright su un server locale o nel browser interno, con screenshot a scale 0.5;
  - per ogni pagina nuova, che nessun testo sia tagliato o sovrapposto e che i link e le azioni funzionino.
  - Al massimo 2 giri di correzione.
- Non scrivere nulla nel repo SearchJob. Se Playwright crea `.playwright-mcp` lì, cancellalo.

## Rapporto (massimo 8 righe)
- la versione pubblicata;
- le pagine fatte;
- i link verificati;
- gli elementi che richiedono backend nuovo;
- cosa resta dubbio;
- i token stimati.
