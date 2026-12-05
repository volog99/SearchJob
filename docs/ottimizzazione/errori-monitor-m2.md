# Errori della tappa M2 (monitor)

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | Comandi fermati dai controlli (file generati letti senza taglio, script Python in heredoc con barre rovesciate, comandi composti nel worktree): ricorrenza delle 228, 295 e 624, alcuni giri persi | Banale | Monitor M2 | Nei file `*.gen.ts` si cerca con Grep; gli script si scrivono con Write; un comando per volta. Controllo: `.claude/hooks/bash_guard.py` |
| 2 | Lanciata in locale tutta la suite unitaria del frontend (`bun test ./tests/unit`) invece del solo file toccato | Banale | Monitor M2 | In locale solo i file di test toccati: la suite la esegue la CI [scritta: è una scelta del momento in cui si lancia il comando, la suite resta lecita altrove] |
| 3 | E2E rosso in CI: dopo il filtro «AI» il gruppo era ancora cercato per il nome della fonte, che il filtro nasconde | Banale | Monitor M2 | Dopo un filtro un elemento si cerca con un testo che il filtro lascia visibile. Controllo: `frontend/tests/monitor.spec.ts` |
