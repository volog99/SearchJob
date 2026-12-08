# SearchJob vivo: ricerca sulle animazioni (07–08/12/2026)

Anteprima v2 approvata dal capo l'08/12/2026: https://claude.ai/artifact/EysKLwYVM2vHen445tWJEL. Spec: `docs/superpowers/specs/2026-12-08-searchjob-vivo.md`.

## Fonti
- Material 3, movimento: https://m3.material.io/styles/motion/overview
- Apple HIG, Motion e Materials (vetro): https://developer.apple.com/design/human-interface-guidelines/motion, https://developer.apple.com/design/human-interface-guidelines/materials
- Stripe Checkout (M. Villar, 2014): https://medium.com/bridge-collection/3d1b0a9b810e («senza animazioni il flusso deve sembrare rotto»).
- Stripe, Connect front-end: https://stripe.com/blog/connect-front-end-experience
- Linear: https://linear.app/now/behind-the-latest-design-refresh, https://linear.app/now/how-we-redesigned-the-linear-ui
- Vercel Web Interface Guidelines: https://vercel.com/design/guidelines
- Raycast (E. Kowalski): https://emilkowal.ski/ui/great-animations. Non ho trovato un articolo di Raycast sul movimento.
- View Transitions, WAAPI, prefers-reduced-motion (MDN): https://developer.mozilla.org/en-US/docs/Web/API/View_Transition_API, https://developer.mozilla.org/en-US/docs/Web/API/Web_Animations_API, https://developer.mozilla.org/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion
- Web Audio API: https://developer.mozilla.org/en-US/docs/Web/API/Web_Audio_API; `backdrop-filter`: https://developer.mozilla.org/en-US/docs/Web/CSS/backdrop-filter
- Arc: non ho verificato una fonte scritta sul suo movimento; è un riferimento visivo (vetro, colore), non una citazione.

## Principi (v2, con la guida allentata dal capo il 07/12/2026)
1. Lavoro quotidiano pulito e veloce; luce, bagliori e particelle solo in 4 momenti: risposta positiva, colloquio, prima ricerca del giorno, voto 9–10.
2. Solo `transform` e `opacity` (più Canvas 2D per particelle, onde e flussi); durate 150–400 ms, i premi fino a ~1,2 s.
3. Lo stato finale è quello naturale: «spente» mostra subito il risultato; «ridotte» = dissolvenze, niente inclinazione, niente particelle, sfondo fermo.
4. Movimento continuo solo dove dice qualcosa: il segno che lavora, i flussi mentre il grafico è in vista, lo sfondo lentissimo.
5. I timer non dipendono dalla fine di un'animazione (`setTimeout`): in una scheda in secondo piano le animazioni si fermano.

## Riuso dall'app
`CountUp.tsx`, keyframe di `index.css` (`fade-in`, `rise`, `list-in`, `check-pop`, `shimmer`…), `pageTransition.ts`, il quadrante
`Vote/Quadrant.tsx`, Leaflet per la mappa. Nessuna libreria nuova: la molla è una `linear()` calcolata, i suoni sono sintetizzati.

## Effetti
| # | Effetto | Perché | Ore | Rischio | Quando |
|---|---|---|---|---|---|
| 0 | Base: `data-motion`, interruttore, aiuto `animate()` | tutto lo usa | 2 | basso | Subito |
| 1 | Ricerca viva con il segno che cerca e festa alla prima del giorno | avanzamento, premio | 5 | basso | Subito |
| 2 | Percorso delle candidature a flussi vivi (SVG + Canvas) | progresso, perdite | 6 | medio | Subito |
| 3 | Grafico che si trasforma: giorni → settimane → linea | continuità del dato | 5 | medio | Subito |
| 4 | Segno di SearchJob: respira, pensa, cerca, festeggia | stato dell'app | 3 | basso | Subito |
| 5 | Colloquio: festa con luce e frammenti | premio | 3 | basso | Subito |
| 6 | Profondità 3D e luce che segue il puntatore | gerarchia | 3 | medio (GPU, tocco) | Subito |
| 7 | Numeri chiave con profondità tipografica | gerarchia | 2 | basso | Subito |
| 8 | Voto 9–10 con luce calda e scintille sul 10 | gerarchia | 2 | basso | Subito |
| 9 | Micro-testi vivi («Sto leggendo Glassdoor…») | avanzamento | 1,5 | basso | Subito |
| 10 | Righe che si fanno posto (FLIP) | cambiamento | 3 | medio | Subito |
| 11 | Sfondo che respira e vetro smerigliato | profondità | 2 | medio (GPU) | Subito |
| 12 | Mappa: onde dagli annunci nuovi | cambiamento nello spazio | 3 | medio (markercluster) | Dopo |
| 13 | Suoni discreti con Web Audio, spenti di base | premio, avviso | 2 | basso | Dopo |
| 14 | Dall'elenco al dettaglio (View Transitions) | continuità | 4 | medio | Dopo |
| 15 | Scadenza che pulsa una volta e «Annulla» col tempo | urgenza | 2 | basso | Subito |

Subito: 39,5 h (base compresa). Dopo: 9 h. Restano da v1 come idee minori: scheletri di attesa (1,5 h), interruttori e spunte (2 h).
Le stime includono i test E2E con `data-motion="off"`. L'inclinazione col giroscopio è esclusa: su iOS chiede un permesso a ogni sito e la sandbox dell'anteprima la blocca.

## Verifica
Pagina provata in Chrome headless dentro un riquadro largo 390 px, a schermate e con animazioni spente: nessuna uscita laterale.
Ho corretto le etichette del flusso che si sovrapponevano, il titolo che andava a capo e la vista che poteva restare bloccata.
Non l'ho provata su un telefono vero: il capo la vedrà lì per primo.
