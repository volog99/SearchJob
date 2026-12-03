# Prove a mano — Stabilizzazione (S6)

Da fare una volta sul PC con i tuoi dati veri, dopo aver aggiornato `main`. Nessuna prova invia candidature o email.
Alla fine scrivi l'esito nella tabella in fondo (o dillo all'assistente, che lo riporta qui e nel piano).

## 1. Avvio vero da `Avvia SearchJob.bat`
1. Chiudi SearchJob se è acceso (`Ferma SearchJob.bat`).
2. Doppio clic su **`Avvia SearchJob.bat`**. Se chiede «Aggiorno adesso? s/n», rispondi **s**.
3. Deve succedere: la finestra nera scorre senza scritte rosse e alla fine si apre il browser sul Pannello.
4. Controlla:
   - sotto l'intestazione **non** c'è l'avviso giallo «Interfaccia non aggiornata»;
   - in `data\backup` c'è una copia con l'ora di adesso;
   - in fondo a `data\logs\avvio.log` non ci sono righe con «errore» o «non riuscito».

## 2. Ricerca vera sulle fonti attive
1. Menu a sinistra › **Annunci** › scheda **Fonti**: annota quante fonti sono in «Fonti attive» e se qualcuna è in
   «Da sistemare».
2. Torna all'elenco e premi **Avvia ricerca** (accanto al titolo).
3. Deve succedere: sotto compare la barra con la fonte che sta leggendo e i numeri degli annunci raccolti e
   valutati; alla fine la barra sparisce e gli annunci nuovi sono in cima.
4. Annota: durata indicativa, annunci raccolti, fonti con errore (nome e messaggio). Una fonte in errore non deve
   bloccare le altre.

## 3. Bacheca delle candidature solo da tastiera
Serve almeno una candidatura nella colonna **Inviata**. La prova non cambia nessuno stato: alla fine si annulla con Esc.
1. Rimpicciolisci la finestra del browser a circa metà schermo (le 6 colonne non devono starci tutte: «Offerta» e
   «Chiusa» restano fuori a destra).
2. Menu a sinistra › **Candidature** › scheda **Bacheca** in alto.
3. Premi **Tab** finché il riquadro del fuoco è sul **titolo** di una scheda della colonna «Inviata» (il titolo è
   un pulsante; i lettori di schermo lo leggono «Trascina …»).
4. Premi **Spazio**: la scheda diventa semitrasparente e una sua copia si stacca (presa).
5. Tieni premuta **Freccia destra** (ogni pressione sposta la copia di poco).
   - **Da verificare:** quando la copia arriva al bordo destro, la bacheca **scorre da sola** e mostra «Offerta» e
     «Chiusa»? Oppure la copia si ferma al bordo e le ultime colonne restano fuori?
6. Premi **Esc**: la scheda torna nella colonna «Inviata» e nulla cambia.
7. Alternativa senza trascinare: **Tab** fino al menu **«Sposta in…»** della stessa scheda e premi
   **Alt + Freccia giù**: l'elenco si apre e deve mostrare tutte le colonne di arrivo, anche quelle fuori vista.
   Chiudilo con **Esc** senza scegliere. Attenzione: con l'elenco chiuso non usare le sole frecce, perché in
   Chrome su Windows possono cambiare subito la scelta e spostare davvero la scheda (difetto possibile, segnalato
   nella roadmap tra le cose da verificare).
8. Solo questa prova, da fare apposta (aggiunta il 03/12/2026): con una scheda che puoi rimettere a posto, **Tab**
   fino a «Sposta in…» con l'elenco **chiuso** e premi una volta **Freccia giù**. Annota se la scheda cambia
   colonna senza aver aperto l'elenco (difetto) o se non succede nulla (corretto). Se si è spostata, riportala
   indietro con lo stesso menu.

## 4. Aggiornamento con un clic e riavvio (T7, Windows)
Si fa quando il PC è indietro rispetto a GitHub, per esempio dopo l'unione di una PR (con file di SearchJob
modificati a mano l'aggiornamento non parte, ed è giusto così).
1. Impostazioni › **Sistema** › riquadro **Aggiornamenti** › **Controlla ora**.
2. Deve comparire «C'è una versione nuova di SearchJob» con l'elenco delle modifiche e il pulsante **Aggiorna**.
3. Premi **Aggiorna** e conferma «Aggiornare SearchJob adesso?».
4. Deve succedere: SearchJob si chiude, la finestra nera fa backup, aggiornamento, dipendenze, migrazioni e
   interfaccia, poi il browser si riapre sul Pannello. Nel riquadro torna «SearchJob è aggiornato.».
5. Se invece compare «Aggiornamento non riuscito»: i dati e la versione sono tornati quelli di prima; annota il
   messaggio e le ultime righe di `data\logs\avvio.log`.

## Esito
| Prova | Data | Esito | Note (numeri, messaggi) |
|---|---|---|---|
| 1. Avvio | | | |
| 2. Ricerca | | | |
| 3. Bacheca, frecce (scorre fino a «Chiusa»?) | | | |
| 3. Bacheca, «Sposta in…» | | | |
| 3. Bacheca, frecce con «Sposta in…» chiuso (passo 8) | | | |
| 4. Aggiornamento con riavvio | | | |
