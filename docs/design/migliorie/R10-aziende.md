# R10(a) Aziende, Contatti, Registro, Assistente, agenda (07/12/2026)

Cosa si è chiuso, cosa resta e perché. Prototipo: `docs/design/prototipo/index.src.html` (`P.aziende`, `P.contatti`, `impostazioni-registro`).

| Voce | Cosa | Perché | Prova |
| --- | --- | --- | --- |
| 24 Contatti a due colonne | da 1360 px l'elenco (nome con ruolo, azienda, ultimo contatto, prossimo passo) sta a sinistra e la scheda a destra, sempre aperta (la prima se non ne scegli una); sotto 1360 px resta il pannello laterale | è la disposizione del prototipo; a 1366×768 elenco e scheda si vedono insieme. La soglia lascia intatte le prove E2E (1280 px) e gli schermi stretti | `r10-aziende.test.tsx` (`isSplit`, tabella compatta con riga scelta) |
| 25 Registro, grafica | titolo «Modifiche» con «ultimi 30 giorni» e filtro di sezione nella testata; ora in mono; sezione come link alla sua pagina; prima in grigio e dopo in evidenza; «Annullata» e «Bloccata» come testo semplice | come il prototipo; il badge faceva sembrare uno stato ciò che è solo un esito | `r10-aziende.test.tsx` (`ChangeRowView`) |
| 22 Aziende (parte) | numeri accanto alle linguette Trova, Da inviare, Da contattare a mano; campo «Filtra per nome o comune» sulla linguetta Trova, senza accenti né maiuscole | numeri e filtro vengono dai dati che la pagina ha già: nessuna richiesta nuova | `r10-aziende.test.tsx` (`matchesCompany`) |
| Assistente, «Nuova conversazione» | l'intestazione lascia a destra lo spazio della X del pannello (componente `ChatHeader`) | il pulsante finiva sotto la X | `r10-aziende.test.tsx` (`ChatHeader`) |
| Agenda | «Prossimo impegno» mostra il conto alla rovescia («tra 5 h 48 min») per un impegno di oggi con un'ora | dal prototipo; l'ordine dell'agenda era già per giorno e ora (`dashboard/agenda.py`) e il blocco è già largo | `r10-aziende.test.tsx` (`countdownLabel`) |

## Cosa resta (e perché)
- **22, elenco a due colonne per azienda** (annunci, candidature e contatti per azienda, «Ordine: ultimo contatto», «Esclusa»): il server non dà i conteggi per azienda; farli nel client vorrebbe dire leggere tutti gli annunci e le candidature.
- **23 agenzie e mappe ATS**: iscrizione, referente e richiamo non hanno ancora un posto nel database; nessun pulsante finto nel frattempo.
- **Agenda, azioni e linea del giorno**: servono durata e luogo di ogni impegno.
- **Registro**: sta in Impostazioni; è stato toccato solo `RegistroSection.tsx`, nessun altro file di Impostazioni.
- **Immagini a 1366×768**: da fare con memoria libera oltre 1,5 GB (vedi rapporto).
