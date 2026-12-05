# Modifiche fatte dall'utente sull'artefatto (dalla variante F in poi)

Elenco per pagina di ciò che l'utente ha cambiato nell'artefatto «Prototipo SearchJob», con «Modifica» o con i
commenti applicati da Claude nell'artefatto. Serve allo spec del riordino layout: queste scelte sono dell'utente e
valgono più delle correzioni degli agenti. Dettagli tecnici e conflitti: `CRITICA-AGENTI.md`, sezioni «Modifiche
dell'utente portate» (prima e seconda volta).

Versioni: prima volta `1796504333-f690` (portata il 05/12/2026), seconda volta `1796509077-cdd9` (portata il
05/12/2026). Dalla seconda volta la fonte di verità è l'artefatto: il sorgente in `main` lo ricostruisce identico.

## Tutta l'app
- Testata: data e ora correnti («Giovedì 3 dicembre 2026 · 10:42»).
- Griglie e bordi delle tabelle più visibili; testo più arioso.
- La pagina scorre, i riquadri no: niente barra di scorrimento orizzontale, il testo va a capo ed è sempre intero.
- Pagina «La settimana» tolta (anche dalla barra laterale): l'utente non vuole il resoconto settimanale.

## Pannello
- Tolti il titolo con la data («Giovedì 3 dicembre») e il riquadro «Dall'ultima volta».
- Il riquadro dei numeri sta in cima alla pagina.
- Voto: «Nuovi annunci migliori» mostra il quadrante e il voto; il numero in alto dice «3 con voto 7 o più».

## Annunci
- Il punteggio 0–100 diventa un **voto da 1 a 10** (punteggio diviso 10, arrotondato), con un **quadrante di
  precisione**: 10 tacche e una lancetta. Da 1 a 4 grigio, 5–6 chiaro, da 7 in su arancio; il 10 ha il doppio
  anello. Etichette: Da evitare, Pessimo, Scarso, Debole, Sufficiente, Discreto, Buono, Molto buono, Ottimo,
  Eccellente. Scelta dell'utente tra meteo (rifiutato), quadrante (A, scelto) e gradi (B).
- Elenco: colonna «Voto» con quadrante, numero ed etichetta; la riga di separazione dice «Sotto il voto 7».
- Dettaglio: quadrante grande, «9/10 · Ottimo · 86 punti», scala da 1 a 10 con la tacca «avvisi da 7»; la sezione
  dei motivi si chiama «Perché 9/10». «Rivaluta» anima il voto.
- Mappa: i cerchi mostrano il voto; la legenda dice «numero = voto su 10 · cerchio chiaro = voto 7 o più».

## Profilo
- Tolto il sottotitolo («… ogni dato porta la sua fonte»); pagina più ariosa.
- Ogni documento caricato ha «Visualizza»: anteprima pagina per pagina, «Apri l'originale», «Chiudi».

## Preferenze
- Soglia: al posto del campo «65 su 100» ci sono 10 pulsanti con il loro quadrante, «Avvisami per gli annunci con
  voto da…». Un tocco cambia la soglia e la modifica va nel Registro con Annulla.

## Statistiche (prima «Risultati»)
- Rinominata «Statistiche» (menu, titoli, collegamenti) e rifatta per aree colorate, molto dettagliata e facile da
  leggere.
- Il riquadro dei punteggi diventa «Voti degli annunci»: quanti annunci per ciascun voto, da 10 a 1, ognuno con il
  suo quadrante; in arancio i voti da avviso.

## Impostazioni › Generale
- «Mostra dettagli tecnici» sempre acceso, senza interruttore.
- Tolti «Pagina che si apre per prima» (si apre sempre il Pannello), «Dati dai documenti» (leggere i documenti e
  aggiungere i dati è una funzione di base) e «Voci che stanno altrove».
- «Avvio e chiusura» e «Lingua e date» affiancati; pagina riordinata.
- Tolta dal Registro la voce «Profilo dai documenti» rimasta orfana (da questo allineamento).

## Impostazioni › Valutazione
- Soglia: stessi 10 pulsanti con quadrante delle Preferenze; il testo spiega che il voto è il punteggio diviso 10.
- **Criteri e pesi a 4 livelli**: per ogni criterio si sceglie con un tocco tra Non conta · Poco · Conta · Molto,
  e sotto ogni livello si vedono i punti; i punti li calcola SearchJob. Criteri in tre gruppi:
  - A favore: contratto preferito, turni preferiti, annuncio appena uscito, benefit, competenze in più.
  - Contro: troppo lontano, turni che non vuoi, stipendio basso, orario diverso, esperienza richiesta più alta,
    modo di lavorare diverso, livello diverso, annuncio di un'agenzia.
  - Tetto al punteggio: requisito obbligatorio mancante (nessun tetto, max 70, 50, 30).
  - Nuovi rispetto a prima: appena uscito, benefit, competenze in più, orario diverso, esperienza più alta, agenzia.
- **Annunci poco affidabili** con gli stessi 4 livelli, in due gruppi:
  - Fermi o vecchi: annuncio vecchio, ripubblicato tante volte, sparito dal sito dell'azienda, senza scadenza.
  - Fatti male: testo vago, stipendio non indicato, contatto solo con email personale, paga sotto i minimi, stesso
    testo in tante città, pagina poco ordinata.
  - Nuovi rispetto a prima: testo vago, stipendio non indicato, email personale. I giorni di «annuncio vecchio» non
    hanno più un campo: si leggono nel testo.

## Da decidere nello spec
- Il Registro mostra ancora la vecchia voce «Soglia 70 → 65 su 100»: con il voto andrebbe scritta come voto.
- I valori dei livelli (per esempio −6/−12/−20 per la distanza) sono una proposta: l'utente può chiedere di regolarli.
- Il voto è derivato dal punteggio 0–100, che resta nel backend; servono i criteri nuovi in `BACKEND-NUOVO.md`.
