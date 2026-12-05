# Modifiche allo spec che vengono dal prototipo (variante F)

Righe da portare negli spec quando la variante F entra nell'app. Spec: `rg` = `2026-11-10-rifacimento-grafica.md`,
`principale` = `2026-11-08-searchjob-design.md`.

| Sezione dello spec | Cosa cambia | Voce C / scelta |
|---|---|---|
| rg §2 Fondamenta (tipografia) | Inter e Geist Mono dentro l'app (OFL, sottoinsieme latino), al posto di IBM Plex; Geist Mono solo per chiavi, codici e file; scala 12/13/14/15–16/20/26/44 | C14, C15, scelta dei caratteri |
| rg §2 Fondamenta (colori) | Arancio «lancetta» con un solo uso (riferimento su una scala); selezione con fondo e barra a sinistra, focus con anello chiaro; tinte solo per significato e mai sulle finestre | C9–C13, scelte su tinte e arancio |
| rg §3 Componenti | Bordi `--edge` circa 1,6:1 senza anello nero; avvisi brevi al centro in basso, durata secondo la lunghezza, pausa al passaggio e pulsante di chiusura | C45, C46, C93 |
| rg §8 Accessibilità | «Vai al contenuto», focus sul titolo e annuncio al cambio di pagina, righe delle tabelle come link, frecce nelle schede, errori collegati al campo, riduzione fino al 200 % | C93–C99, C106–C113 |
| principale §10 Impostazioni | Gruppo «Leggibilità e tastiera»: «Dimensione del testo» (Normale, Grande, Molto grande) e scorciatoie a un tasto spegnibili; sottomenu delle Impostazioni come colonna a sinistra della pagina | C3, C97 |
| principale §6.5 Preferenze | Salvataggio automatico con «Annulla» per l'ultima modifica, senza barra «Salva» | scelta 13 |
| principale §9 Sicurezza (cassaforte) | Chiavi delle fonti e dei provider AI e tabella dei segnaposto in un livello sbloccato da DPAPI all'avvio, separato dalla cassaforte di password dei portali e documenti; con la cassaforte chiusa ricerche e valutazioni continuano; nessuna password al primo avvio | C6, scelta 1 |
| principale §9 Privacy («Cosa esce dal PC») | Elenco vero dei dati sostituiti (nome, contatti, indirizzo, nascita, codice fiscale, IBAN, numeri dei documenti); aziende, date, comune e mansioni partono così come sono | C7 |
| principale §4 Primo avvio | Ordine: CV letto sul PC senza AI, scelta dell'AI, dati letti, cosa cerchi; con «Lo faccio dopo» la ricerca funziona senza punteggi, ordinata per data e distanza; 4 passi, senza password | C8, scelta 1 |
| principale §6 CV, fedeltà | Un dato da confermare non entra nel CV: segnaposto solo nell'editor; Scarica e «Usa per la candidatura» aspettano la conferma; «Rendi più concreto» chiede il numero e non lo propone | C5, C35 |
| principale §8.5 Colloquio | Le risposte che sono stime (tragitto) restano vuote con il suggerimento e «Usa la stima» | C36 |
| principale §7 Tragitti | Solo auto, bici e piedi; «mezzi pubblici: non ancora»; partenza dal centro del comune (indirizzo sul PC); senza indirizzo, centro della zona cercata; il motivo del punteggio non dice dove abita l'utente | C37, C38, scelta 8 |
| principale §7.1 Fonti | Indeed come eccezione dichiarata e accettata dall'utente, con etichetta e Spegni; agenzie per il lavoro (7) tra le fonti; fonti remote sempre accese con la spiegazione di «nessun annuncio adatto»; Adzuna senza limite del piano finché non è verificato; InfoJobs tolto | C39, C42, C92, C117, C118, scelte 7 e 12 |
| principale §5 Spesa AI | Tetto per provider nelle Chiavi (niente tetto globale), tetto delle chiamate automatiche; una sola stima del mese dai ruoli; al tetto il modello sul PC solo se c'è | C40, C41, scelta 9 |
| principale §8.4 Invio | Modalità «Da solo / Dopo il mio ok / A mano», predefinita «Da solo»: l'agente invia entro punteggio minimo, tetto al giorno e aziende escluse, avvisa dopo ogni invio, Annulla per 10 minuti sulle email e sui portali che lo permettono; si ferma su CAPTCHA, dati da confermare, documenti d'identità, domande nuove; candidatura rapida LinkedIn e Indeed come eccezione con rischio di blocco | C43, scelta 5 |
| principale «Analisi dei risultati» §3 | Esperimenti A/B tra le opzioni avanzate, spenti di default | C44, scelta 6 |
| principale §7.3 Soglia | Predefinito 70 (il registro del prototipo mostra 70 → 65) | C116 |
| principale §12 Stati | Stati dimostrativi nuovi: nessuna AI, tetto raggiunto, modello sul PC assente, posta scollegata | C90 |
| principale, funzioni tenute | Tornano nell'interfaccia: confronto di 2–3 annunci (Annunci), candidatura spontanea (Aziende), agenzie (Fonti). Da decidere caso per caso: storie STAR+R nella Banca risposte, mansioni vicine ESCO in Preferenze, revisione LinkedIn; i corsi passano dai Suggerimenti del Profilo (blocco D) | C42, scelta 4 |
| principale, salvataggio | Salvataggio automatico con «Ultima modifica · Annulla» anche nelle Chiavi e nell'editor del CV | scelta 13 |
| principale, intestazione e barra di stato | Un solo centro «Avvisi» (Da fare tu + Notizie) al posto di Attività, Da sistemare e campanella; le attività in corso solo nella barra di stato, che si apre; «Salvato alle …» apre «Le mie azioni» con Annulla | C28, C127 |
| principale, Annunci | «Candidati» crea la bozza e resta in Annunci (toast con Apri e Annulla); «Elimina bozza» nella candidatura; «Salva» è un interruttore con Annulla; lo stato sta sulla riga del titolo; «Migliori vicino a casa» = punteggio − 1 per minuto oltre i 15 | C24, C25, C27, C73, C102 |
| principale, Candidature | «Segnata come inviata» con Annulla e stato «Inviata (segnata da te)» finché non arriva la conferma; dopo la compilazione oggetto e lettera in sola lettura con «Modifica e ricompila» | C22, C23 |
| principale, ricerca | «Ferma la ricerca» e «Rimanda di un'ora», con Annulla; nella Nuova ricerca le mansioni del profilo sono chip già scelti e la distanza predefinita si vede | C64, C65, C126 |
| principale, Profilo | «Modifica» sul posto per Dati personali ed Esperienze, salvataggio automatico; il campo cambiato prende la fonte «inserito a mano» | C125, scelta 13 |
| principale, apprendimento dei siti | «Apri la pagina di accesso» nel browser controllato e riconoscimento automatico dell'accesso; lessico «istruzioni di lettura» al posto di «ricetta» | C2, C69 |
| principale, nomi | «soglia» ovunque (non «soglia di affinità»); «Copia dell'annuncio» per l'archivio, «Salvati» per i segnati | C72 |
| principale, Candidature | «Aggiungi»: link, testo, foto dell'annuncio letta dall'AI, candidatura fatta fuori con canale e data; tutto nel Registro delle ricerche. Segnalibro «Aggiungi a SearchJob» spiegato in Impostazioni › Fonti | C4, scelta 3 |
| principale, Preferenze | «Dove vuoi lavorare: in sede · ibrido · da remoto» come prima voce di Zona e tragitto (anche nel primo avvio) e nel punteggio; gruppo «Lavoro da remoto e all'estero»; livello; tirocinio e graduate program; soglia della partita IVA; unità dello stipendio e valuta scelte una volta | C31, C32, C83, C84, scelta 11 |
| principale, Primo avvio | passo AI con la via consigliata in base alla memoria del PC; senza scelta il pulsante dice «Continua senza AI» | C33 |
| principale, Profilo | sezione «Suggerimenti» (documenti, competenze, corsi per le lacune ricorrenti, date mancanti) con perché, peso, azione e «Non mi interessa» | richiesta dell'utente, C42 (corsi) |
| principale, Aziende e Contatti | agenzie per il lavoro con iscrizione, referente e richiamo; «Chi conosco qui»; link alle recensioni | C119, C122, C86 |
| principale, Colloquio | tipo di colloquio (risorse umane, tecnico, in inglese, di gruppo) | C85 |
| principale, Offerta | «Rispetto al mercato» dagli annunci raccolti | C124 |
| principale, Valutazione | criteri «Dove si lavora» e «Livello diverso»; riga del limite d'età nel «Perché»; WhatsApp da solo non è un segno di truffa | C31, C84, C121, C114 |
