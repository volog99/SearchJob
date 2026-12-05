# Monitor in tempo reale: prova reale (05/12/2026, Windows 11)

Server vero (`uvicorn`) con cartella dati e database **temporanei** (cancellati a fine prova), profilo finto
(«Persona Inventata», magazziniere, Bergamo), nessun provider cloud, nessuna pianificazione automatica. La finestra è
stata sostituita da un client HTTP che si comporta come lei (`Last-Event-ID`, `azzera`, ricollegamento).

## Non fatto
**Nessuna schermata e nessuna prova della finestra nel browser.** Sul PC Ollama era già acceso e la regola J2-9 vieta
Chromium insieme a Ollama; Ollama non è stato spento perché non l'aveva avviato la prova. Restano quindi aperti:

- schermata della finestra durante una ricerca;
- riavvio visto nella finestra vera («Mi ricollego…» e poi ripresa);
- uscita dall'account con il monitor aperto (nel browser la copre solo l'E2E di `frontend/tests/monitor.spec.ts`).

Per chiuderli: chiudere Ollama, avviare l'app, aprire «Monitor», lanciare una ricerca, riavviare il server, uscire.

## Esito punto per punto
| Punto | Esito |
|---|---|
| Ricerca annunci vera (EURES, Jobicy, Himalayas, We Work Remotely, Hacker News) | Riuscita: 37 annunci raccolti, 12 nuovi, 4,6 s. Nel flusso: lavoro «search.run» con percentuale e 5 fonti, ognuna «in corso» poi «ok» con i secondi. La valutazione non è partita (nessun collegamento AI in quel momento: voluto) |
| Verifica del collegamento (Ollama) | «verifica» in corso, poi ok in 2,1 s |
| Lettura di un documento finto con un modello sul PC (`qwen3.5:2b`) | Riga «ai» in corso, sul PC; 1° tentativo 17,4 s «risposta_non_valida» (987 + 1149 token), 2° tentativo 8,8 s ok (1412 + 1066 token); analisi 26 s. Modello scaricato dalla memoria a fine prova |
| Stato in alto | «non_collegato» senza collegamenti; durante la lettura Ollama «attivo», 1 lavoro in corso, browser fermo |
| Riavvio del server con il flusso aperto | Spegnimento in 13,2 s (limite 30 s); il client si è interrotto, si è ricollegato e ha ricevuto «azzera»: buffer vuoto, poi eventi nuovi |
| Secondo spegnimento a flusso aperto | 13,9 s |
| Errori nel log del server | Nessun `Traceback` |

Non esercitati dal vivo: scoperta di fonti e aziende, link morti (le fonti di serie non li controllano), import a
mano, ripiego AI, affinità (modello non scaricato). Li coprono i test di `backend/tests/monitor/test_emit_other.py`.

## Estratto del flusso (ora UTC)
```
16:39:44 inizio attivita  search.run in corso
16:39:44 inizio fonte     EURES (centri per l'impiego italiani e UE) in corso
16:39:45 fine   fonte     EURES · 37 annunci · ok · 1,2 s
16:39:49 fine   attivita  search.run fatto · 4,6 s
16:39:51 fine   verifica  ollama ok · 2,1 s
16:39:53 inizio ai        analista_documenti · ollama · qwen3.5:2b · sul PC · tentativo 1
16:40:11 fine   ai        errore: risposta_non_valida (ValidationError) · 17,4 s · 987 + 1149 token
16:40:20 fine   ai        ok · tentativo 2 · 8,8 s · 1412 + 1066 token
16:40:20 fine   attivita  document.analyze fatto · 26,3 s
```
