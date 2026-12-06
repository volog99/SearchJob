# R8b: lista di ciò che deve esserci (critico, prima della tappa)

Fonte: `prototipo/index.src.html` (`P.candidature`, `P.aziende`, `P.contatti`, `P.colloquio`, `P.offerta`, `P.obblighi`),
spec §R8, `R8.md` e `rifinitura.md` (punti R8 di Candidature, spostati qui il 06/12/2026). Ogni voce vale solo se
si vede o si prova. Stati: vuoto, caricamento, errore sono in ogni pagina (testo che dice cosa fare, mai pagina bianca).

## Candidature (`/candidature`)
1. Titolo «Candidature»; sottotitolo «N inviate · 2 risposte: un colloquio oggi alle 16:30 e un'offerta da valutare entro il 5 dic · N bozze da controllare»; a destra «Candidati da un annuncio» (secondario, apre Annunci) e «Aggiungi» (con +).
2. Linguette con contatore: «Tutte», «Da fare entro domani», «In attesa di risposta», «Chiuse»; la scelta resta cambiando riga.
3. Due colonne fisse: elenco a sinistra, dettaglio a destra (pannello della bozza al 40%), ognuna scorre da sola; a 1366×768 niente scroll della pagina e almeno 7 righe visibili.
4. Elenco: colonne «Annuncio» (titolo + «azienda · luogo»), «Stato» (pastiglia), «Prossimo passo» (data in grassetto se «Da inviare» + motivo), «Inviata» (data), «Canale»; riga selezionata evidenziata, tastiera su/giù; piè «N in questa vista».
5. Dettaglio: pastiglia di stato, titolo 16 px, «azienda · luogo»; pulsanti grandi: Bozza = «Controlla e invia», «Apri il CV», «Elimina bozza» (in fondo, con domanda); Da inviare = «L'ho inviata» / «Ho premuto Invia»; altre = azione principale + «Annuncio».
6. Dettaglio: avviso «Sollecito fermato prima dell'invio» con «Correggi e invia»; poi Prossimo passo, Inviata, Azienda e Contatto (link), CV usato, «Annuncio: copia salvata il …» (F26, apre la copia con data); poi «Cronologia» con ora e testo.
7. «Candidati» (Annunci e Aziende): 1 clic crea solo la bozza e resta dov'è, con avviso e link alla candidatura; nessun invio senza «Conferma» (test obbligatorio: senza conferma, zero invii). «Candidati da un annuncio» manda in Annunci.
8. «Da solo» (Impostazioni › Candidature; «Dopo il mio ok» predefinito): limiti di serie 3 al giorno e voto 75 (F21); l'email parte dopo 10 minuti con «Annulla», avviso dopo ogni invio (F22-F23); sui portali «Annulla» solo dove il sito lo permette; si ferma su CAPTCHA e domande nuove; il testo sotto la scelta cambia con la modalità.
9. «Inviata (segnata da te)»: finisce quando l'email lo conferma (F24, `mail_check.py`), con riga nella cronologia; nessun sollecito prima.
10. «Aggiungi» a mano: campo «Nota» (colonna e migrazione), salvata e mostrata nel dettaglio; vuota non rompe nulla.
11. Colloquio fissato: data con il campo data del progetto e orario libero (non solo mezze ore), oppure punto chiuso con motivo scritto in `rifinitura.md`.
12. Stato vuoto: «Nessuna candidatura» con «Aggiungi» e «Vai agli annunci»; errore di caricamento con «Riprova».

## Colloquio (`/candidatura/colloquio/$id`)
13. Titolo «Colloquio con <azienda>»; sotto data e ora · modo · ruolo, «candidatura del …»; pulsanti «Aggiungi al calendario», «Copia dell'annuncio», «Simula 10 minuti».
14. Tipo (F31): «Con le risorse umane», «Tecnico o pratico», «In inglese», «Di gruppo»; la scelta salvata e il motivo in una riga («Scelto da me: …»).
15. «Domande probabili» (numero e frase «le risposte vengono dalla Banca risposte»), ognuna numerata con risposta, «Modifica», «Fonte: …» e «Usa la stima» dove manca.
16. Colonna: «Chi chiama» (contatto con link), «Da chiarire» (spunte/avviso), «Domande da fare tu», «A portata di mano» (CV inviato, attestati).
17. «Dopo: com'è andata?» con «Bene / Così così / Male» (esito salvato, F31, riga nel Registro), «Note sul colloquio», «Salva nella candidatura».

## Offerta (`/candidatura/offerta/$id`)
18. Titolo «Offerta di <azienda>»; sotto mansione, luogo, «rispondi entro …»; «Copia dell'annuncio», «Candidatura».
19. «Confronto»: tabella con «non indicato» dove la fonte tace, «il migliore» con spunta, «Confronta con…»; nota sul lordo stimato e sui minimi CCNL solo da tabella ufficiale (F33).
20. «Rispetto al mercato» (F32): numero di annunci, raggio, 60 giorni, minimo e massimo, frase con la mediana e «non è una statistica ufficiale»; con pochi annunci dice che non basta, non inventa.
21. «Se vuoi chiedere di più» (voci con fonte); «Rispondi» a <email>: scelte, testo modificabile, «Apri l'email pronta»; niente invio da SearchJob.

## Aziende, Contatti, Obblighi e Registro (solo grafica, come R1-R4)
Spostate in R10 dalla regia (06/12/2026): le voci 22-25 non sono state ridisegnate in R8b e stanno in `rifinitura.md`, sezione «R10 — da chiudere».
22. Aziende: titolo, sottotitolo con i conteggi, «Ordine: nome / ultimo contatto», linguette «Tutte / Con annunci aperti / Con candidature / Agenzie», tabella Azienda · Annunci · Candidature · Ultimo contatto, badge «Esclusa»; a destra Annunci aperti, Candidature, Contatti, «Chi conosco qui» (F46), recensioni, «Note e cosa hai sentito» (si salva da sola), «Candidatura spontanea», «Escludi dalle ricerche».
23. Agenzie (F45): iscrizione, referente, richiamo ogni 2 settimane, missioni; mappe dei moduli ATS (F47) elencate per sistema.
24. Contatti: titolo «Contatti», «Aggiungi contatto», linguette «Tutti / Da ricontattare», tabella Nome · Azienda · Ultimo contatto · Prossimo passo; dettaglio con «Scrivi email», Email, Telefono, Azienda, Candidatura, Cronologia; piè «restano sul tuo PC».
25. Registro (in Obblighi, «Registro delle attività»): righe data · titolo · dettaglio · area, con le voci di colloquio, offerta e candidature fatte fuori; un solo nome.
26. Offerte: `/offerte` rinvia all'elenco; tutte le pagine hanno vuoto ed errore leggibili, tema chiaro e scuro, nessun campo obbligatorio.

## Criterio del voto finale (decisione di Carlo, 06/12/2026)
Alla fine di R8b il critico vota la pagina Candidature intera, R8 e R8b insieme, su tre assi: **grafica rispetto al
prototipo**, **profondità** (funzioni, stati, casi limite, dati veri), **comodità d'uso** (clic, tastiera, 1366×768).
Serve almeno **9 su ciascun asse** per chiudere; sotto 9 la tappa non si chiude e il critico elenca cosa manca.
Il voto si dà con immagini a 1366×768 e 1920×1080 (chiaro e scuro) affiancate al prototipo e con il numero dei clic
dei flussi 5, 7, 8, 11, 17, 21; ogni punto ancora aperto va scritto con motivo in `rifinitura.md`, non lasciato in chat.
