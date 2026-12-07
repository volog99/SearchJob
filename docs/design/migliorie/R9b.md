# Migliorie rispetto al prototipo: R9b (Impostazioni, Valutazione, Registro, invii al cloud, mini-barre)

Formato: pagina o funzione, com'era nel prototipo, cosa cambia, perché, prova.

| Dove | Prototipo | Nell'app | Perché | Prova |
| --- | --- | --- | --- | --- |
| Criterio «Contratto» | «Contratto che preferisci» sotto «A favore» | «Contratto diverso dal tuo» sotto «Contro» | il punteggio lo tratta come una penalità se il contratto non coincide (R9): scriverlo come bonus prometterebbe punti che non arrivano | `test_changes.py::test_levels_catalog_covers_every_criterion_with_text_and_points` |
| Registro, «Bloccata» | solo Annulla / Annullata | una voce il cui valore è cambiato di nuovo non si annulla più: «Bloccata», con il motivo nel suggerimento | annullare un cambio vecchio sovrascriverebbe quello nuovo senza dirlo | `test_changes.py::test_undo_is_blocked_when_the_value_changed_again` |
| Registro, criteri | una riga per salvataggio | una riga per criterio toccato (`criteria_levels` + nome del criterio) | un clic su «Troppo lontano» non deve nascondere gli altri 13 criteri nello stesso dizionario | `test_changes.py::test_level_change_logs_only_the_touched_criterion` |
| Importazione | «Applica i N cambi» | in più «Saltate: N voci che non conosco o non valide», con ogni valore controllato dagli stessi controlli del salvataggio | un file modificato a mano non deve poter scrivere un voto 99 o un campo interno | `test_changes.py::test_import_ignores_unknown_and_invalid_values` |
| Registro degli invii al cloud | colonne a mano | il server registra solo chi, cosa, «testo / testo e immagine» e quanti dati sostituiti: mai il testo; ogni utente vede solo i propri profili | un registro con il testo sarebbe una seconda copia dei dati personali | `test_cloud_log.py` (5 test) |
| Dimensione del testo | cambia la disposizione (barra a icone, elenco sopra il dettaglio) | ingrandisce tutta la pagina (`zoom` 115 % e 130 %) e vale per questo browser e utente | la ridisposizione richiede un percorso a parte nelle pagine di R5/R8b; l'ingrandimento è subito utile | `impostazioni-r9b.test.tsx`, `impostazioni-r9b.spec.ts` |
| Mini-barre | 7 giorni di annunci, candidature a gradini settimanali | gli ultimi 7 giorni di annunci, di annunci sopra la soglia e di candidature, giorno per giorno | il Pannello ha già i dati giorno per giorno; il totale settimanale non c'è | `pannello-barre.test.tsx` |
| «Distanza» | «Conta» (12) | «Molto» (20), come oggi | i voti di serie devono restare quelli di prima (decisione della regia, R9) | `test_criteria_levels.py` |
| Comando di ritorno delle chiavi | non c'era | `python -m searchjob ritorno-chiavi`, con la cassaforte chiusa dice di aprirla e non tocca nulla | chi torna alla versione precedente non perde le chiavi | `test_keytier.py::test_return_command_gives_back_the_old_format_and_refuses_with_a_closed_vault` |

## Non fatto in R9b (con il motivo)

| Dove | Motivo |
| --- | --- |
| «Impara un sito» in tempo reale (F56), Indeed con l'eccezione accettata (F57), motivo dello scarto delle fonti remote (F58) | non iniziati: la tappa era troppo grande; richiedono il backend di apprendimento (diario, pausa con domanda, contatore CAPTCHA, stato cifrato) e una pagina a parte |
| Collegamenti: guida in 3 passi per gli avvisi email (C34) e riquadri del prototipo | non iniziati; la pagina resta com'è |
| Zona pericolosa (F52), «Chiudi da sola dopo» la cassaforte, Accessi, Avvio con Windows | non mostrati: servono backend nuovo (cancellazione dei soli dati di ricerca, timer della cassaforte, sessioni, avvio del sistema); nessun pulsante finto. Fatti: Profilo attivo e «Chiedi prima di chiudere» in Generale, Documenti d'identità in Sicurezza |
| Tabella Fonti con interruttore, frequenza e limite per fonte; «Siti da imparare»; «Quando una fonte non risponde» | non iniziati: la sezione «Fonti di ricerca» tiene i campi di prima |
| Scorciatoie a un solo tasto (c, s, j, k, g) | resta l'interruttore delle scorciatoie esistenti («g» + lettera); i tasti singoli dipendono dall'elenco annunci di R5 |
| Vecchi indirizzi: `/admin` e `/connettori` | `/connettori` rinvia a Collegamenti; `/admin` resta la pagina Utenti (R10); `/settings/chiavi` porta a «Intelligenza artificiale» (con `?servizio=` resta in «Manutenzione e aggiornamenti», dove si aggiungono le chiavi delle fonti) |
| Ordine dell'agenda con il blocco largo | aspetta l'unione di R8b |
| Voto del critico (9, 9, 9) | non dato: il critico lo ricontrolla con l'app in esecuzione |
