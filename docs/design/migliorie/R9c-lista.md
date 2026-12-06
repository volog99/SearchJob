# R9c: lista di ciò che deve esserci (critico, 06/12/2026, prima dell'esecutore)

Fonte: prototipo `index.src.html` (`P['impostazioni-fonti']`, `srcRow`, `srcTable`, `slRow`, `P.collegamenti`, `mailBox`,
`conRow`, `libBox`, `otherBox`), spec variante F (C34, C75, C82, C117), critico R9b (parti non fatte).
**Regola di Carlo:** nessun pulsante o riquadro che non funziona. Se manca il backend, la parte non si disegna.
**Unione:** almeno 9 su grafica rispetto al prototipo, profondità e comodità d'uso (voto di un critico, immagini
prima/dopo/proto in `docs/prove/ridisegno/R9c/`). **Incarico:** niente commenti né docstring nuovi oltre il minimo.
Sezione «R9b?»: **no** = non tocca i file di R9b (si può cominciare ora); **sì** = tocca `settings/`, Impostazioni o la
cornice (aspettare l'unione di #172 o fare merge di `r9b`).

Pagina Fonti: `padding 20px 28px`, riquadri `box` a 16 px, sottotitolo «Da dove arrivano gli annunci e con quali regole
SearchJob legge i siti.». Ogni cambio = toast «Salvato: voce prima → dopo» con Annulla (già in R9b).

## 1. Tabella Fonti per fonte (riquadro «Fonti»)
| # | Deve esserci | R9b? |
| --- | --- | --- |
| 1.1 | Colonne: Attiva (56 px) · Fonte (nome + riga grigia) · Frequenza (216) · Limite richieste (136) · Ultima lettura (112, «ora · N») · Stato (104). Testata fissa | no (componente nuovo in `components/Sources/`) |
| 1.2 | Stato: Fatto / In corso / In coda / Errore / Spenta (badge, icona). Piè: «N attive su M · K nella ricerca automatica, le altre una volta al giorno o via email» | no |
| 1.3 | Interruttore per riga (nome accessibile «Fonte X»), frequenza e limite modificabili in riga; «nessun limite» se nullo; la fonte email dice «Quando arriva un'email». Ogni modifica vera nel backend, non solo disegnata | no (rotta backend per fonte: da verificare) |
| 1.4 | Riga d'errore rossa sotto la fonte: «Non risponde dopo 3 tentativi di fila (orari). Riprovo da solo alle HH:MM.» + «Riprova adesso» (stato «Riprovo X…») e «Spegni la fonte»; entrambi agiscono sul posto con toast e Annulla | no |
| 1.5 | Fonti con eccezione (Indeed): badge «Eccezione» + riga «<testo>. Rischio: il sito può bloccare le letture» + «Spegni» (F57) | no |
| 1.6 | Gruppo «Lavoro da remoto»: elenco fonti, «accese N su M, una volta al giorno», motivi dello scarto (C32/F58) e «Mostra/Nascondi» (`aria-expanded`). Solo se il backend dà i motivi veri; senza, solo elenco e conteggio | no |
| 1.7 | Riga «Agenzie per il lavoro (N)» con rinvio ad Aziende › Agenzie, solo se la pagina esiste | no |
| 1.8 | Stati: vuoto «Nessuna fonte configurata» + azione; caricamento a scheletro (righe finte, niente salto); errore di rete con «Riprova». Misure: righe 40-44 px, nessuno scroll orizzontale a 1366×768 e a testo Grande | no |
Flusso: spegnere una fonte = 1 clic; riprovare = 1 clic.

## 2. C34: guida in 3 passi (riga «Avvisi via email»)
| # | Deve esserci | R9b? |
| --- | --- | --- |
| 2.1 | Sotto la fonte email accesa: «Riconosco gli avvisi di LinkedIn, Indeed, Subito, Jobrapido e delle agenzie Randstad, Adecco, Gi Group e Manpower: ogni annuncio arriva con la fonte vera, per esempio «LinkedIn via email». Per LinkedIn è l'unica via: il sito non si legge in automatico.» Elenco dei portali = quelli che il backend riconosce davvero (leggerlo dal codice, non copiare il testo) | no |
| 2.2 | Pulsante «Come si attiva» (`aria-expanded`, diventa «Nascondi»). Tre passi: (1) crea l'avviso sul sito (LinkedIn «Offerte di lavoro › Avviso», Indeed «Ricevi nuove offerte via email», Subito «Salva ricerca»); (2) ricevilo via email all'indirizzo della posta collegata (indirizzo vero, link a Collegamenti › Posta); (3) «a ogni avviso leggo gli annunci, li valuto come gli altri e lascio l'email nella tua casella» | no |
| 2.3 | Posta non collegata: il passo 2 dice «Prima collega la posta» con link; la sezione non finge che funzioni | no |
| 2.4 | Annunci da avviso mostrano la fonte vera («LinkedIn, avviso del 3 dic») nella scheda annuncio, se il backend la salva; altrimenti non si promette | no |

## 3. Collegamenti (C34 a riquadri, C82)
Titolo «Collegamenti», sottotitolo «La posta per inviare e leggere le risposte, il calendario e i portali di lavoro.»
Padding 20px 28px. Riquadri nell'ordine:
| # | Deve esserci | R9b? |
| --- | --- | --- |
| 3.1 | **Posta per le candidature** (id `collegamenti-email`), testata «invio e lettura delle risposte». Collegata: indirizzo, badge «Collegata» / «Verifico invio e lettura…», riga «servizio · invio da host:porta · risposte lette da host», esito dell'ultima verifica, **Verifica**, **Invia prova**, **Scollega** (conferma: «Scollegare <indirizzo>?», effetti, «Puoi annullare subito dopo»). Non collegata: «Nessuna email collegata: candidature e solleciti non partono da SearchJob e le risposte non arrivano qui.»; indirizzo + servizio (10 voci, «Altro server») ; guida in 2 passi (verifica in due passaggi con link; password per le app, 16 lettere, non la password normale); «Verifica e collega». Flusso: servizio + password + Verifica = 3 azioni. Errore mostrato sotto il campo (`help er`) | no |
| 3.2 | Nota fissa in fondo: «Anche senza posta collegata funziona: preparo il testo, lo copi e lo invii tu dal tuo programma di posta. La password per le app, se la colleghi, resta cifrata sul PC.» | no |
| 3.3 | **Connettori**: «N collegati · M in errore»; riga: icona per tipo, nome, badge (Collegato / Spento / Errore / Verifico…), tipo, riga d'esito (rossa se errore); interruttore Attivo/Spento, Verifica, Scollega con conferma; in errore «Riprova» al posto di interruttore e Verifica. Vuoto: «Nessun connettore: scegline uno dalla libreria qui accanto e premi «Collega».» | no |
| 3.4 | **Aggiungi dalla libreria**: «N disponibili»; riga con nome, tipo, descrizione, «Collega» → campo (password se segreto), avviso `w`, «Verifica e collega» / «Annulla»; sotto: «Nulla si installa da solo: compili solo i campi richiesti, verifico e salvo.» | no |
| 3.5 | **Calendario e portali**: Calendario («file .ics da aprire con il tuo calendario»), Portali di lavoro (LinkedIn e Indeed vietano l'automazione; l'invio resta a te; rinvio a Impostazioni › Candidature › Limiti) | sì se il rinvio punta a una sezione di R9b |
| 3.6 | Stati: caricamento a scheletro per riquadro; errore di un riquadro non rompe gli altri; scheda «Usa (strumenti AI)» solo se esiste già nell'app | no |
| 3.7 | Rinvii: `/connettori` → `/collegamenti` (e Avanzate › Connettori) senza pagina vuota; test dei rinvii | sì (rinvii in Impostazioni) |

## 4. «Quando una fonte non risponde» (riquadro in Fonti)
| # | Deve esserci | R9b? |
| --- | --- | --- |
| 4.1 | Tre righe: «Riprova dopo» (minuti; «Tre tentativi di fila, poi aspetta e riprova da sola.»), «Avvisami dopo» (errori di fila; «L'avviso arriva tra le notifiche e qui, sulla riga della fonte.»), «Spegni la fonte dopo» (errori di fila; vuoto = «mai»; «La riaccendi tu, qui.») | sì: salva con le impostazioni di `settings/` (chiavi nuove) |
| 4.2 | Ognuno ha effetto vero: il backend riprova, avvisa e spegne secondo i valori (con test); altrimenti la riga non si mostra. Valore vuoto o 0 non rompe nulla | sì |
| 4.3 | La notifica «Una fonte non risponde» (Notifiche) usa lo stesso numero | sì |

## 5. «Siti da imparare» (solo ciò che funziona)
| # | Deve esserci | R9b? |
| --- | --- | --- |
| 5.1 | **Se nessun sito si può davvero imparare/proporre, il riquadro non si vede** (niente titolo, niente testata vuota). Test: senza dati nessun «Siti da imparare» nel DOM | no |
| 5.2 | Se il backend c'è (`UserSitesCard`, `find_sources`, proposte): una riga per proposta con indirizzo (`code`), badge Proposta / Sto imparando / In attesa di te / Da salvare / Attiva, spiegazione, un solo pulsante vero («Impara questo sito» / «Rispondi e riprendi» / «Apri»). Campo «indirizzo + Controlla» solo se F56 esiste: non esiste (resta fuori, nella roadmap) | no |
| 5.3 | Il sito imparato sta nella tabella Fonti con etichetta «imparata» (C75), non in «Siti da imparare»; comandi «Rifai accesso» / «Dimentica credenziali» solo se esistono | no |

## Fuori da R9c (dichiarato, non disegnare)
F56 Impara un sito, F57 completo, F58 oltre il remoto, F52 zona pericolosa, Generale, Sicurezza, cornice Impostazioni:
vedi critico R9b e roadmap. Sezioni non fatte restano senza pulsanti.

## Ordine per l'esecutore
Prima senza R9b: 1, 2, 3 (tranne 3.5 se rinvia a R9b, 3.7), 5. Dopo l'unione di #172 (o merge di `r9b`): 4, 3.7, rinvii e voci di Fonti che salvano chiavi di `settings/`.
