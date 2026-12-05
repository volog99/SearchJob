# Monitor in tempo reale: prova reale (05/12/2026, Windows 11)

Server vero (`uvicorn`) con cartella dati e database **temporanei** (cancellati a fine prova), profilo finto
(«Persona Inventata», magazziniere, Bergamo), nessun provider cloud, nessuna pianificazione automatica. Due giri:

1. **Senza browser**, con Ollama: il flusso è letto da un client HTTP che si comporta come la finestra
   (`Last-Event-ID`, `azzera`, ricollegamento).
2. **Finestra vera** (Chromium di Playwright, 420×600), senza alcun collegamento AI.

**Ollama e browser (decisione di Carlo, 05/12/2026):** la regola J2-9 serve a non tenere un modello in memoria mentre
gira il browser. L'app Ollama dell'utente è rimasta accesa; con **zero modelli caricati** (`/api/ps` →
`"models":[]`, controllato prima di aprire il browser e alla fine) vale lo stesso di «Ollama spento».

## Non provato dal vivo
Decisione di Carlo (05/12/2026): queste voci restano «non provato dal vivo» finché il collaudo non le vede nella
finestra; oggi le coprono solo i test di `backend/tests/monitor/test_emit_other.py`. Ognuna è una riga MON della
checklist del collaudo (`docs/superpowers/plans/2026-12-05-collaudo-carlo-checklist.json`, gruppo G15).

| Voce | Stato |
|---|---|
| Scoperta di fonti | non provato dal vivo |
| Aziende (ricerca delle aziende) | non provato dal vivo |
| Link morti (le fonti di serie non li controllano) | non provato dal vivo |
| Importazione a mano | non provato dal vivo |
| Ripiego AI (passaggio a un altro modello) | non provato dal vivo |
| Affinità (modello non scaricato) | non provato dal vivo |
| Righe AI «in corso» viste nella finestra (la lettura con Ollama è del giro senza browser) | non provato dal vivo |

## Finestra vera
| Schermata | Che cosa mostra |
|---|---|
| ![aperta](01-aperta.png) | Aperta dalla voce «Monitor»: server collegato, Ollama non collegato, browser fermo, «Ancora nessun evento» |
| ![ricerca in corso](02-ricerca-in-corso.png) | «Ricerca annunci» in corso con i secondi, prima fonte già fatta (EURES, 37 annunci) |
| ![ricerca finita](03-ricerca-finita.png) | Ricerca fatta in 4,3 s con le 5 fonti, annunci e durate |
| ![documento](04-documento.png) | «Lettura» e «Analisi di un documento» col solo tipo «Carta d'identità», mai il nome del file |
| ![filtro errori](05-filtro-errori.png) | Filtro «Errori»: «Nessun errore» |
| ![server spento](06-server-spento.png) | Server fermato (13,9 s): «Server: non collegato», «Mi ricollego…», righe ancora visibili |
| ![dopo il riavvio](07-dopo-riavvio.png) | Server ripartito: ricollegata da sola, vista azzerata, avviso «Connessione ripristinata» |
| ![uscita](08-uscita.png) | «Più utenti» acceso e «Esci» nella finestra principale: vista svuotata (0 gruppi), avviso e «Accedi» |

Nessun errore JavaScript; in console solo risposte attese (connessione rifiutata a server spento, 401 e 404 intorno
all'uscita). Nessun `Traceback` nel log del server.

## Difetti visti nella finestra (non corretti in M4)
1. **Valutazione fallita invisibile:** la ricerca salva «Valutazione AI non riuscita: Nessun provider AI collegato»,
   ma la finestra la dà «fatto» e «Errori» dice «Nessun errore» (senza collegamenti non c'è né una chiamata né un
   salto da pubblicare).
2. **L'avviso «Connessione ripristinata»** copre titolo e «Pausa» nella finestra stretta (schermata 07).
3. **Contatore in alto in ritardo:** mostra «0 in corso» mentre il gruppo è «in corso» (schermata 02): lo stato si
   chiede ogni 5 s, quindi il ritardo del contatore arriva fino a 5 secondi.

## Giro senza browser, punto per punto
| Punto | Esito |
|---|---|
| Ricerca annunci vera (EURES, Jobicy, Himalayas, We Work Remotely, Hacker News) | Riuscita: 37 annunci raccolti, 12 nuovi, 4,6 s. Nel flusso: lavoro «search.run» con percentuale e 5 fonti, ognuna «in corso» poi «ok» con i secondi. La valutazione non è partita (nessun collegamento AI in quel momento: voluto) |
| Verifica del collegamento (Ollama) | «verifica» in corso, poi ok in 2,1 s |
| Lettura di un documento finto con un modello sul PC (`qwen3.5:2b`) | Riga «ai» in corso, sul PC; 1° tentativo 17,4 s «risposta_non_valida» (987 + 1149 token), 2° tentativo 8,8 s ok (1412 + 1066 token); analisi 26 s. Modello scaricato dalla memoria a fine prova |
| Stato in alto | «non_collegato» senza collegamenti; durante la lettura Ollama «attivo», 1 lavoro in corso, browser fermo |
| Riavvio del server con il flusso aperto | Spegnimento in 13,2 s (limite 30 s); il client si è interrotto, si è ricollegato e ha ricevuto «azzera»: buffer vuoto, poi eventi nuovi |
| Secondo spegnimento a flusso aperto | 13,9 s |
| Errori nel log del server | Nessun `Traceback` |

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
