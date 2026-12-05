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
