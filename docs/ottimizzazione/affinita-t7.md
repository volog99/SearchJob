# Affinità in locale T7 — prova e scelte (11/11/2026)

## Prova del modello (passo 1 del piano)
`minishlab/potion-multilingual-128M` con model2vec 0.10, su annunci finti in italiano, CPU del container:

| Misura | Valore |
|---|---|
| Codifica | 0,12 ms per annuncio (500 annunci in 60 ms) |
| Caricamento | 9 s con il modello già scaricato |
| Memoria | ~1,9 GB al picco del caricamento, ~0,5 GB dopo |
| Modello su disco | 489 MB + 18 MB del tokenizzatore |
| Qualità | profilo «magazziniere con patentino del muletto»: 0,68 magazziniere carrellista, 0,58 addetto logistica, 0,22 cuoco, 0,16 sviluppatore |
| Versione int8 | peggiore: 2,5 GB al caricamento e qualità persa (0,19 contro 0,18): scartata |

La prova regge. Contro la memoria: il modello si carica solo quando serve ed esce dalla memoria dopo 10 minuti di
inattività (`affinity.model.release_idle`, periodico).

## Scelte
- **Dipendenze:** solo `model2vec` (eccezione approvata dall'utente l'11/11/2026). `sqlite-vec` non serve: con
  qualche migliaio di annunci per profilo il coseno con numpy costa millisecondi, e si evita un'estensione da caricare
  su ogni connessione. I vettori stanno in `job_vector` e `profile_vector` (migrazione 0087) con l'impronta del testo:
  si ricalcolano solo quando il testo cambia.
- **Spento senza modello:** stato e pulsante «Scarica il modello» in Impostazioni → Ricerca → Affinità in locale;
  senza modello niente «Annunci simili» e il prefiltro lascia passare tutto.
- **Prefiltro:** spento di serie, soglia 25 %. Gli annunci sotto soglia non vanno al Valutatore e restano tra gli
  scartati con il motivo «Poco affine al profilo (affinità locale N %)». La soglia va misurata sui dati veri prima
  di accenderlo.
- **Doppioni:** stessa azienda e somiglianza ≥ 0,93: «Possibile doppione» negli annunci simili (proposta, non unione).
- **Privacy:** il testo non esce dal PC; dalla rete arriva solo il modello (Hugging Face), su richiesta. Un test
  blocca ogni chiamata HTTP durante calcolo e confronto.
