# Errori progettazione: avvio delle regie

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| P-1 | Regie avviate senza verificarne lo stato (07/12/2026): invio-2 e funzioni-2 morte in silenzio, 40 min persi | Medio | Progettazione (Carlo) | `scripts/avvia-regia.sh` verifica lo stato con `claude agents --json --all`: se è failed o done esce con errore e stampa il `detail` [scritta: test in `backend/tests/scripts/test_regia_script.py`] |
| P-2 | Regie avviate da un worktree secondario (07/12/2026): due regie hanno condiviso la stessa cartella | Medio | Progettazione (Carlo) | `scripts/avvia-regia.sh` parte sempre dal worktree principale [scritta: test in `backend/tests/scripts/test_regia_script.py`] |
| P-3 | Modifica al controllo delle unioni (#282) unita senza revisione indipendente: conteggio doppio, unioni bloccate (08/12/2026) | Grave | Progettazione (Carlo) | Ogni modifica a `scripts/controlli_pr.py` o a `scripts/unisci-tappa.sh` ha una revisione indipendente prima dell'unione. Controllo: nessuno automatico, la regola si segue a mano (è anche in `AGENTS.md`, «Regole dagli errori»). Il difetto di conteggio in sé è coperto da `test_check_run_already_in_the_rollup_is_not_counted_twice` e `test_cli_does_not_count_twice_the_runs_already_in_the_rollup`, ma non fanno rispettare la revisione. |
