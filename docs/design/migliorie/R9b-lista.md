# R9b: lista di ciò che deve esserci (critico, 06/12/2026, prima dell'esecutore)

Fonte: `docs/design/prototipo/index.src.html` (`P['impostazioni-*']`, `lvlc`, `slAddBox`, `mailBox`, `conBox`), spec
variante F §F50-F58 e C34. Ogni pagina Impostazioni: titolo, sottotitolo che finisce con «Si salvano da sole: ogni cambio
va nel registro e si annulla.», riga «Ultima modifica: voce prima → dopo · quando · chi» con Annulla, riquadri (`box`),
`padding 20px 28px`, spazio 16 px. Ogni cambio = un toast «Salvato: voce prima → dopo» con Annulla (1 clic).

**Regola dell'incarico:** niente commenti o docstring nuovi oltre il minimo indispensabile.

## Impostazioni (10 sezioni, ordine fisso)
Generale · Fonti di ricerca · Valutazione degli annunci · Candidature · Notifiche · Intelligenza artificiale ·
Sicurezza e privacy · Manutenzione e aggiornamenti · Registro delle modifiche · Avanzate. Menu di sezione sempre
visibile, voce attiva evidenziata. I vecchi indirizzi (Admin, Connettori, chiavi, ruoli, modelli AI) rinviano alla
sezione o al riquadro giusto, senza pagina vuota (test dei rinvii).
- **Generale:** Profilo attivo (card con «Attivo» / «Usa questo profilo»); Avvio e chiusura (Avvia con Windows, Chiedi
  prima di chiudere); Lingua e date (Italiano; formato `3 dic 2026 / 03/12/2026 / 2026-12-03`); **Leggibilità e
  tastiera (F50):** «Dimensione del testo» Normale/Grande/Molto grande (con Grande l'app si ridispone: barra a icone,
  elenco sopra il dettaglio) e «Scorciatoie da un solo tasto» (c, s, j, k, g; restano Ctrl K ed Esc). Per utente.
- **Fonti:** Ricerca automatica (ogni N ore, siti nuovi ogni N giorni); tabella Fonti con interruttore, frequenza,
  limite, ultimo esito (Fatto / In corso / In coda / Errore / Spenta) e «N attive su M»; Aggiungi dal browser;
  Siti da imparare; Quando una fonte non risponde (riprova, avvisa, spegni dopo; vuoto = «mai»); Regole di lettura
  (ritmo moderato, robots.txt, portali vietati, chiedi prima delle letture con AI). **F57:** Indeed con «eccezione
  accettata da te il <data>» ed etichetta, con Spegni. **F58:** per ogni fonte remota il motivo dello scarto. **C34:**
  sotto «Avvisi via email» il bottone «Come si attiva» apre la guida in 3 passi (LinkedIn solo così).
- **Valutazione:** Soglia (un solo valore, lo stesso di Preferenze › Soglia) con «lo raggiungono N»; Criteri e pesi
  con **selettore a 4 livelli** «Non conta · Poco · Conta · Molto» e sotto ogni livello i punti (`+5`, `−10`; per il
  requisito mancante «max 70»); gruppi A favore / Contro / Tetto al punteggio; Annunci poco affidabili (fermi o vecchi;
  fatti male); Filtro anti-truffa «Sempre attivo»; Impara dagli scarti con riga «Annulla»; Prefiltro sul tuo PC. I
  livelli accendono i criteri nuovi (stipendio non indicato, testo breve, email personale). «Distanza» su «Conta» (12).
  Con il profilo di serie ogni voto resta quello di prima. Tastiera: frecce nel gruppo, `radiogroup` con etichetta.
- **Candidature, Notifiche, Manutenzione, Avanzate:** come nel prototipo; Avanzate contiene Assistente (modalità
  sviluppatore), Connettori, Esperimenti A/B (spenti), rinvii a Utenti ed Errori degli agenti.
- **Sicurezza e privacy:** Account, Cassaforte (stato; «Chiudi da sola dopo» 15 min/30 min/2 ore/Mai), Accessi, Cosa
  esce dal PC, Documenti d'identità (conferma sempre), **Registro degli invii al cloud (F55):** colonne Quando · A chi ·
  Cosa · «testo / testo e immagine» · Dati sostituiti; Backup e ripristino; Esporta; **Zona pericolosa (F52)** con
  «Scrivi CANCELLA», backup prima, solo dati di ricerca. Stato chiavi illeggibili con «Reimposta le chiavi».
- **Registro (F51):** filtro per sezione, tabella Quando · Voce · Prima → dopo · Chi · Azioni (Annulla / Annullata /
  Bloccata); vuoto: «Nessuna modifica in questa sezione negli ultimi 30 giorni» + «Mostra tutte le sezioni»;
  Esporta e Importa impostazioni (anteprima voce per voce, «Applica i N cambi»), senza chiavi né dati personali.

## Impara un sito (F56)
Campo indirizzo + «Controlla» (Invio). Stati: vuoto «Incolla prima un indirizzo.»; errore «Non sembra un indirizzo»;
in corso «Controllo se il sito permette la lettura automatica…»; vietato «<host> vieta la lettura automatica nei suoi
termini: non lo imparo»; ok con 4 spunte (lettura permessa, pagine e minuti, costo una tantum con AI, «se servono te lo
chiedo, non li aggiro») e «Impara <host>» / «Lascia stare». Durante l'apprendimento: diario in tempo reale, pausa con
domanda, notifica e numero su Fonti, CAPTCHA contati, «Rifai accesso», «Dimentica credenziali» (Annulla). Imparato: la
riga passa nella tabella Fonti. Flusso: incolla, Invio, «Impara» = 3 azioni.

## Collegamenti (C34)
Riquadri: Posta per le candidature (collegata: indirizzo, «Collegata», Verifica / Invia prova / Scollega con conferma;
non collegata: spiegazione + guida in due passi con password per le app e la via senza posta), Connettori (N collegati
· M in errore, Riprova, Scollega con conferma, vuoto con rinvio alla libreria), Aggiungi dalla libreria (Collega →
campi → «Verifica e collega» / Annulla), Calendario e portali. Posta: scelta servizio + password + Verifica = 3 azioni.

## Pannello (resto di R9) e chiusure
Mini-barre nei riquadri dei numeri. Ordine dell'agenda con il blocco largo con R8b (si unisce `main`, si tengono entrambe
le versioni). Script documentato per `downgrade_keys_tier` oppure dichiarazione «ritorno non supportato» (spec
avvio-senza-password §6, già dichiarata; scegliere e scrivere in `docs/`). Redazione dei traceback di uvicorn (chiavi
e segnaposto non compaiono in stderr; test con un'eccezione che contiene una chiave) e secondo canarino senza prefisso
(chiave tipo Brave/Mistral mai letta dal processo, assente da log e traceback).

## Stati trasversali
Caricamento (anello e testo «Verifico…»), vuoto (frase che spiega e dice cosa fare), errore (testo in italiano con
azione: Riprova), conferma per ogni azione distruttiva con Annulla subito dopo. Nessun campo obbligatorio: vuoto non rompe.

## Criterio del voto finale
Il critico ricontrolla questa lista con l'app in esecuzione e dà tre voti: grafica rispetto al prototipo, profondità,
comodità d'uso. **Si unisce solo con almeno 9 su ciascuno dei tre**; sotto 9 il critico scrive cosa manca e si corregge.
