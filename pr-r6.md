## Cosa cambia (R6, CV: F43 e F44)
- **Editor a tre colonne** in `/cv`: indice delle sezioni (trascinabile, con interruttore), editor della sezione scelta (schede Contenuto / Filtri online (ATS) / Versioni), anteprima con modello, 1 o 2 pagine e foto.
- **Sezioni nuove** (progetti, volontariato, pubblicazioni, interessi, referenze, libera): salvate nelle impostazioni del CV (`cv_settings`, senza migrazione), vuote non compaiono; presenti in HTML, DOCX e TXT. **Lingue con livello QCER** (A1…C2, madrelingua).
- **Modello «Per stampare»** a due colonne (solo carta; avviso sui filtri online) e **1 o 2 pagine** (impaginazione compatta o con respiro).
- **TXT** (`POST /cv/txt`), **Duplica** ed **Elimina** versioni (`POST /cv/{id}/duplicate`, `DELETE /cv/{id}`, con i loro file), **leggibilità ATS con un clic** (`POST /cv/ats-check`, senza AI né salvataggi).
- **«Rendi più concreto»** su un singolo punto: `enrich/questions?esperienza=&punto=` chiede solo su quel punto; senza risposta non si scrive e il pulsante è spento; prima/dopo con «(nuovo, dalla tua risposta)»; la verifica di fedeltà scarta i numeri non presenti nella risposta.
- Client rigenerato con `scripts/client.sh`-equivalente (stessi comandi). Nessuna migrazione; nessun file di altre tappe toccato (`profiles/`, `catalog/`, `applications/forms/` no).

## Deviazioni dallo spec (dettagli in `docs/design/migliorie/R6.md`)
- Le sezioni nuove stanno nelle impostazioni del CV e non nella scheda del profilo (`profiles/sheet.py` non è di R6).
- Segnaposto «Da confermare» (C5) e fonte «risposta tua» **non fatti**: richiedono dati nel profilo (R7).
- Non fatti: «Adatta all'annuncio», «Usa per la candidatura» (R8), «Ingrandisci», schede «Fedeltà ai fatti» con contatori.
- Prove: schermate in `docs/prove/ridisegno/R6/` e tabella `R6.md` (prima/dopo/prototipo, 1366×768, scuro). JS iniziale 273,66 → 273,67 kB; chunk `/cv` 24,7 → 35,5 kB. Contrasto non misurato (script legato alle porte 8010/5174).

## Errori nuovi
R6-1…R6-4 in `docs/ottimizzazione/errori-ridisegno.md` (sezione R6).

## Riga di registro (per il piano)
`| R6 | #<n> | fatta: CV a tre colonne, sezioni nuove, QCER, 1-2 pagine, «Per stampare», TXT, Duplica/Elimina versioni, ATS con un clic, «Rendi più concreto» su un punto con prima/dopo; critico in docs/design/migliorie/R6.md (segnaposto «da confermare» e «Adatta all'annuncio» → R7/R8) |`

🤖 Generated with [Claude Code](https://claude.com/claude-code)
