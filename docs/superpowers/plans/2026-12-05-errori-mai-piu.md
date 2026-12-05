# Errori mai più

Richiesta del capo del 05/12/2026: gli errori del registro non devono ripetersi, e la soluzione non deve costare troppi token. Piano approvato da Carlo.

Dato di partenza misurato da Carlo con un'euristica a parole chiave: 551 voci; circa 306 citano un controllo automatico. Sono «solo scritte» circa 126 Banale, 111 Medio e 1 Grave. 6 righe hanno un `|` dentro il codice e rompono la lettura delle colonne.

## Piano

- **E1, analisi senza scrivere codice dell'app.**
  - Script `scripts/copertura_errori.py`, deterministico e senza LLM: per ogni voce dice «automatico», se la regola cita un test, un lint, uno script, un hook, un controllo di CI o un agente, che deve esistere nel repo (verifica dei percorsi), oppure «scritta». Correggi le 6 righe rotte, con `|` dentro il codice: va sostituito con `\|`.
  - Poi UN subagent con `model: "haiku"` legge solo numero, errore e regola delle voci «scritte» e le raggruppa in categorie, al massimo 20, ognuna con la proposta di UN controllo generico che copra tutta la categoria: regola ruff o lint, test di contratto AST, controllo in `check.sh`, hook, voce nella checklist di `revisore-pr` o `esecutore-tappa`.
  - Risultato in `docs/ottimizzazione/copertura-errori.md`: tabella con categoria, voci, controllo proposto, costo stimato e voci che restano scritte con il motivo.
- **E2–E4, i controlli.** Una tappa per gruppo di categorie, le più numerose prima, ognuna con un test che dimostra che il controllo fallisce sull'errore originale. Gli errori di giudizio, che non si possono automatizzare, diventano «lezioni per area»: un file `docs/ottimizzazione/lezioni/<area>.md` di massimo 15 righe per area (backend, frontend, E2E, script, CI, progettazione). `revisore-pr` ed `esecutore-tappa` leggono solo l'area dei file toccati.
- **E5, «mai più» per costruzione.**
  - `scripts/controlla_errori.py` rifiuta una voce nuova se la regola non cita un controllo esistente, oppure il tag `[scritta: motivo]`; una voce Grave o Critico non può essere `[scritta]`.
  - `scripts/riunisci_errori.py` segnala una voce nuova simile a una categoria già coperta come «RIPETUTO», e la PR di chiusura deve rafforzare quel controllo.
  - Nella retrospettiva di ogni blocco: il numero di errori ripetuti, con obiettivo 0.
- **Misura finale:** quota di voci con un controllo automatico prima e dopo, Grave e Critico al 100%.

## Vincoli

- E1 può partire subito: tocca solo `scripts/copertura_errori.py`, `docs/ottimizzazione/copertura-errori.md` e le 6 righe rotte di errori.md.
- E2–E5 toccano `check.sh`, ruff, i test di contratto e gli script degli errori, gli stessi file delle sessioni `stabilita-2` e `processo-2`: partono solo quando quelle hanno chiuso, cioè quando nessuna PR loro è aperta (`gh pr list`). Si controlla prima di ogni tappa.
- Le regole comuni sono in `docs/ottimizzazione/regia.md`, se è già in main. Altrimenti:
  - regia con `esecutore-tappa` (model `sonnet`) in un worktree, poi `revisore-pr`; un HIGH blocca;
  - niente suite in locale; CI in background;
  - con 8 controlli verdi su 8, `scripts/unisci-tappa.sh`;
  - errori nuovi in `errori-<tappa>.md`;
  - pulizia finale.
- Per i token: le letture del registro sono sempre con grep o con lo script, mai il file intero; le revisioni ripetute solo sul delta.
- Rapporto a «Carlo» con SendMessage: dopo E1, i numeri e le categorie in massimo 8 righe; poi solo alla fine del blocco, in massimo 8 righe.

## Aggiunte di Carlo dopo E1 (05/12)

- In E2 vanno per primi i 6 Grave solo scritti (8, 10, 30, 48, 104, 642): un controllo vero per ciascuno, o il motivo scritto se non si può.
- Le voci di giudizio diventano lezioni per area, massimo 15 righe per area: raggruppamenti, non una riga per voce.

## Registro

| Tappa | Contenuto | Stato | PR | Note |
|---|---|---|---|---|
| E1 | Analisi della copertura | in revisione (05/12) | | |
| E2 | 6 Grave, «Bash e Stop», «Python: testo, encoding e test» | in revisione (05/12) | `errori-e2` | voci automatiche 120 → 166 su 581; Grave solo scritti 6 → 0; restano 5 e 627 (copertura-errori.md) |
| E3 | Frontend, E2E, fine riga, YAML e CI, date, casuali, messaggi | in revisione (05/12) | `errori-e3` | voci automatiche 166 → 220 su 581; restano 12 nelle categorie (copertura-errori.md); due Banali di E2 chiusi |
| E4 | Contratti, lezioni per area | in revisione (05/12) | `errori-e4` | voci automatiche 220 → 248 su 581; ordine dei test e mobile restano scritte (copertura-errori.md); corretto un difetto nell'unione dei contatti |
| E5 | «Mai più» per costruzione e misura finale | in revisione (05/12) | `errori-e5` | voci automatiche 258 su 599; Grave solo scritti 1 (704, dopo #101); 4 ripetuti, controllo rafforzato (ottimizzazione/errori-mai-piu.md) |
