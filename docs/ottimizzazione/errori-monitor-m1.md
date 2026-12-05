# Errori della tappa M1 (monitor)

| # | Errore | Gravità | Fase/Task | Regola applicata |
|---|---|---|---|---|
| 1 | Test di schemi e buffer scritti per primi, ma il codice del modulo `monitor` è stato scritto prima di lanciarli rossi (ricorrenza della 616); recuperato con 17 prove di mutazione, tutte rilevate dopo un test aggiunto | Medio | Monitor M1 | Anche con test e codice pronti insieme si lancia il test rosso prima di creare il modulo; se capita, `scripts/mutate.sh` su ogni guardia nuova prima del commit |
| 2 | Sostituzione con Python in un heredoc fermata dal controllo dei comandi (ricorrenza della 624): un giro perso | Banale | Monitor M1 | Modifiche ai file solo con Edit o Write, mai script con barre rovesciate nel comando Bash. Controllo: `.claude/hooks/bash_guard.py` |
| 3 | Il test «id di un altro avvio → azzera» passava anche senza il controllo dell'avvio: il numero usato (1) era già fuori dal buffer, quindi scattava l'altra guardia (vista con `scripts/mutate.sh`) | Banale | Monitor M1 | In un test di una guardia l'input viola solo quella guardia: per l'avvio diverso si usa il numero di una voce ancora nel buffer (`test_since_same_number_of_another_boot_resets`) |
| 4 | Test del buffer troppo vecchio scritto con 500 voci nuove invece di 501: con un buffer di 500 la voce subito dopo l'id è ancora presente e la ripresa è giusta | Banale | Monitor M1 | Nei test di un buffer a tetto il caso «al limite» ha un test suo (`test_since_oldest_kept_id_is_still_valid`) e quello oltre il limite supera il tetto di uno |
