## Cosa cambia (R1: token, caratteri, lint)
- `frontend/src/styles/tokens.css`: token della variante F in OKLCH (spec §2.2-2.4), tinte, scala, spazi, raggi, curva e durate, `@font-face` Inter e Geist Mono (OFL, `font-display: block`, ripiego con `size-adjust`). `tints.ts` con il catalogo delle tinte.
- `index.css`: tutti i nomi di shadcn e dell'app diventano alias `var(--…)` dei token (primario bianco, AI = `--info`, spont = `--zx`), classi `.f-ice/.f-sage/.f-sand`, curva `--ease`. Tolti i due `@fontsource` (package.json, bun.lock, main.tsx).
- `scripts/design/`: `oklch.mjs` (conversione, 30 righe, senza librerie), `contrasti.mjs` (38 coppie dai token), `colori.mjs --conta` (base 3 in `colori-base.txt`), chiamati da `scripts/check.sh`.
- Test: `colori.test.ts` (rosso/verde per ogni tipo, falsi positivi), `token-grafici.test.ts` (contrasti, nomi unici, alias, tinte). Mutazioni provate sui controlli nuovi (rilevate).
- Guida di stile aggiornata; sezione «Regole aggiunte dal capo» nel piano; `docs/design/migliorie/R1.md`; errori R1-1, R1-2.

## Deviazioni dallo spec
- Bordo `--edge` su `--bg` misurato 1,42:1 (lo spec dice ~1,6): minimo del test 1,4.
- `components/Collaudo/` non è su `main`: il collegamento con `tema.css` si fa in R10 (il test dei nomi doppi lo controlla già se il file compare).
- Schermate 1366×768 prima/dopo e affiancate al prototipo fatte con Ollama spento (06/12/2026): `docs/prove/ridisegno/R1.md`. Corretti 3 scarti dei token (varianti Inter e spaziatura, ripiego, `--acc-ink`/`--rim`/`--sh1`/`--sh3`). Peso dei caratteri: +76,9 KB di font, nessun JS in più.
- `console.log` nel controllo diff: sono l'output voluto di `scripts/design/*.mjs`, non codice dell'app.
- Il primario bianco e l'AI azzurra cambiano l'aspetto dell'app subito (alias), senza cambiare disposizione.

## Registro (testo per il piano)
`| R1 | #<n> | token, caratteri, lint dei colori, 06/12/2026; schermate da rifare con Ollama spento |`

🤖 Generated with [Claude Code](https://claude.com/claude-code)
