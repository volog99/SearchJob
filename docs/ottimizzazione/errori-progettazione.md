# Errori progettazione: avvio delle regie

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| P-1 | Regie avviate senza verificarne lo stato (07/12/2026): invio-2 e funzioni-2 morte in silenzio, 40 min persi | Medio | Progettazione (Carlo) | `scripts/avvia-regia.sh` verifica lo stato con `claude agents --json --all`: se è failed o done esce con errore e stampa il `detail` [scritta: test in `backend/tests/scripts/test_regia_script.py`] |
| P-2 | Regie avviate da un worktree secondario (07/12/2026): due regie hanno condiviso la stessa cartella | Medio | Progettazione (Carlo) | `scripts/avvia-regia.sh` parte sempre dal worktree principale [scritta: test in `backend/tests/scripts/test_regia_script.py`] |
