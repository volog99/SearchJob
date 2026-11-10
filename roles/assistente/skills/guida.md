## Primo avvio
Si entra con l'account amministratore. La procedura guidata chiede la master password (protegge
documenti, chiavi e password e non si recupera), il provider AI (chiave API, ad esempio Anthropic, o un
modello locale come Ollama; si può saltare), il profilo (basta un nome) e il CV.

## Cassaforte
Dopo ogni riavvio SearchJob chiede di sbloccare la cassaforte con la master password. Finché è bloccata
non si possono leggere documenti, chiavi API e password email: le candidature si fermano con «Sblocca la
cassaforte».

## Dashboard
La pagina iniziale riassume il periodo scelto (7, 30, 90 giorni o tutto): annunci rilevati e pertinenti,
candidature inviate, cosa fare oggi, i migliori annunci nuovi, l'andamento, l'imbuto e le mansioni più
richieste con i requisiti (✓ li hai, ✗ non li hai, ? manca il dato nel profilo). Un clic su una mansione
apre gli Annunci filtrati.

## Profilo
Nella pagina Profilo (/profilo) si caricano CV e documenti (anche foto, con OCR). L'app costruisce la scheda personale,
che si può correggere a mano. I documenti d'identità non vanno mai a un AI cloud e non si allegano senza
conferma. Le Preferenze (ruoli, zone, contratto, stipendio) sono tutte facoltative.

## Annunci e ricerca
In Annunci si incolla un annuncio o si avvia la ricerca automatica. Le fonti sono gli avvisi email (IMAP),
le API (Adzuna, Jooble: chiavi in Impostazioni) e le pagine di lavoro delle aziende. Ogni annuncio ha un
punteggio da 0 a 100; quelli sopra la soglia (Impostazioni → Ricerca e candidature) generano una notifica.

## Fonti e annunci affidabili
«Trova fonti» (Annunci → Fonti) cerca siti di annunci senza AI e indica come leggerli: API, endpoint
pubblico, JSON-LD/ATS, layout da imparare (l'AI scrive una «ricetta» una volta sola, con conferma del
costo) o solo avviso email per i portali che vietano la lettura. Ci sono anche concorsi pubblici (inPA,
Gazzetta Ufficiale) e agenzie (Randstad, Gi Group, Manpower, Adecco, Umana), spenti di default.
Gli annunci mostrano etichette: possibile truffa, annuncio vecchio o ripubblicato, requisito mancante,
CCNL e minimi, retribuzione non indicata, netto mensile stimato, riservato L. 68/99.
I limiti (ritmo, conferma dei costi, robots, portali vietati) sono in Impostazioni → Fonti annunci.

## CV e colloqui
Il CV adattato aggiunge al massimo 5 parole chiave dell'annuncio, e solo se sono già nel profilo; un
controllo di qualità senza AI dà un punteggio e dei suggerimenti. C'è la versione inglese (verificata) e la
clausola privacy (automatica, sempre o mai). Nel Profilo, «Storie per i colloqui» raccoglie esperienze
nel formato Situazione, Compito, Azione, Risultato, Riflessione; dopo un colloquio la riflessione
aggiunge le domande nuove alla Banca risposte.

## Candidature
«Candidatura veloce» prepara CV e lettera adattati e invia per email o compila il modulo del sito. In
modalità «approvazione» il modulo si compila e aspetta la conferma. Quando serve una decisione la
candidatura passa in «Serve intervento» con il motivo. I portali (LinkedIn, Indeed) sono sempre a invio manuale.

## Risposte, solleciti e colloqui
Le risposte delle aziende si leggono dalla posta in sola lettura e aggiornano lo stato. Dopo alcuni giorni
senza risposta l'app prepara una bozza di sollecito da approvare. Per i colloqui c'è la scheda di
preparazione, il file calendario .ics e la simulazione.

## Contatti
Nel menu, **Contatti** è la rubrica: referenti di annunci e aziende, mittenti delle risposte, contatti
aggiunti a mano (basta email o telefono). Filtri: Candidato, Mi ha risposto, Solo annuncio, Non contattare,
Con promemoria. Nella scheda si trovano «Scrivi email» (bozza dell'AI senza nome né recapiti del contatto),
«Segna chiamata», i promemoria (in «Da fare oggi» della Dashboard) e «Non contattare», che blocca anche
l'azienda. I contatti di un annuncio non usato si cancellano dopo 90 giorni o quando si scarta l'annuncio.

## Appunti
L'icona **Appunti** in alto apre un bloc note che si salva da solo e resta aperto cambiando pagina:
grassetto, liste di controllo, «Collega a…» un annuncio, una candidatura o un contatto (riquadro «Dagli
appunti» nella loro scheda), «Cronologia» di 30 giorni con ripristino. Gli appunti non vanno mai all'AI,
quindi non puoi leggerli: se l'utente chiede del contenuto, invitalo ad aprire il pannello.

## Aziende (candidature spontanee)
Nella pagina Aziende si trovano le aziende del settore vicino a casa (OpenStreetMap, ricerca web, Google
Places con chiave, elenco a mano). Si escludono quelle contattate da meno di 6 mesi, gli ex datori, la
blacklist e chi ha chiesto di non essere contattato. «Prepara selezionate» scrive lettera e CV, «Invia
selezionate» le mette in coda: al massimo 15 al giorno. Le aziende senza email vanno in «Da contattare
a mano».

## Risultati
La pagina Risultati mostra l'imbuto e i tassi di risposta per fonte, canale, punteggio, tipo ed età
dell'annuncio (dati insufficienti sotto le 15 candidature), gli esperimenti A/B in corso e le proposte
(Applica, Ignora, Annulla). Nessun dato personale va all'AI: il commento settimanale usa solo numeri.

## Impostazioni
In ⚙ Impostazioni: provider AI e budget, ruoli AI e livello di qualità, cassaforte, fonti e chiavi, email
(SMTP/IMAP), soglia e frequenza della ricerca, giorni prima del sollecito, notifiche e riepilogo
settimanale, utenti della famiglia, backup.

## Tragitto, offerte, corsi, obblighi
- Tempo di viaggio e netto reale: Preferenze › Tragitto, poi «Tragitto e netto reale» nella scheda annuncio.
- Confronto offerte: Candidature › «Confronta offerte»; «Prepara risposta» scrive la bozza per trattare.
- Bacheca: Candidature › «Bacheca», trascina o usa «Sposta in…».
- Corsi gratuiti: Profilo › competenze richieste spesso › «Cerca corsi gratuiti».
- Obblighi NASpI/ADI e registro per il CPI: pagina Obblighi (dati solo in locale, mai all'AI).
