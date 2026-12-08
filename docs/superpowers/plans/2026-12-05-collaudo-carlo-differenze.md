# Collaudo di Carlo — differenze di B0

Inventario portato dal commit `95850d33` (05/12/2026) a `main` `2e61d0d5` (08/12/2026), per differenze: menu, pagine, etichette dei componenti, rotte del client generato, lavori periodici, spec dal 05/12.

## Conteggi

- voci totali 892 (prima 775), da provare 886, tolte 6
- nuove 117, spostate 72, aggiornate sul posto 85
- tra le voci da provare: INVIO 33, CANC 39, solo API 17, promesse non trovate 6

## Promesse non trovate

Cercate di nuovo nel codice: restano mancanti AI-12, AI-18, FON-09, IMP-39, NAV-48, PROF-05. CAND-23 (registro degli invii) ora c'è (cronologia della candidatura ed esportazione) ed è diventata una voce da provare.

## Limiti di questo giro

- Verifica statica sul codice: l'app non è stata avviata e nessun passo è stato eseguito a mano.
- Le voci non toccate sono state controllate a campione e con uno script sulle etichette; un testo cambiato senza cambiare le parole cercate può essere sfuggito: si corregge durante il collaudo.
- La griglia «Gruppi» del piano non elenca le pagine nuove (Statistiche, Admin, colloquio, offerta).

## Nuove

| id | gruppo | pagina | elemento | esterno |
|---|---|---|---|---|
| NAV-54 | G01 | tutte le pagine | Statistiche (menu) | no |
| NAV-55 | G15 | tutte le pagine | Collaudo (menu, solo amministratore) | no |
| NAV-56 | G12 | tutte le pagine | Le mie azioni di oggi (barra di stato) e Annulla | no |
| NAV-57 | G01 | tutte le pagine | Percorso «dove sei» in testata | no |
| NAV-58 | G12 | palette (Ctrl K) | Palette: Le mie azioni, Avvisi, Attività | no |
| AVV-50 | G02 | / (procedura guidata) | Non ho un CV: lo costruiamo insieme | no |
| AVV-51 | G02 | / (procedura guidata) | Indietro e avanzamento del primo avvio | no |
| PROF-67 | G02 | /profilo | Testata: Carica documento e Apri il CV | no |
| PROF-68 | G02 | /profilo | Banda delle proposte: Vedi la fonte / Conferma | no |
| PROF-69 | G02 | /profilo | Suggerimenti: Ce l'ho: caricalo / Apri nella scheda / Non mi interessa | no |
| PROF-70 | G02 | /profilo | Competenze richieste (calcolo sul PC con ESCO) | rete |
| PROF-71 | G02 | /profilo | Scarico dei dati ESCO | rete |
| PROF-72 | G02 | /profilo | Importa le connessioni di LinkedIn (Connections.csv) | no |
| DOC-41 | G03 | /profilo | Lettura animata del documento: Mostra la lettura | no |
| CV-39 | G05 | /cv | ATS: Controlla la leggibilità del PDF | no |
| CV-40 | G05 | /cv | Versioni: Duplica | no |
| CV-41 | G05 | /cv | Versioni: Elimina | CANC |
| CV-42 | G05 | /cv | Scarica il CV in testo (TXT) | no |
| CV-43 | G05 | /cv | Lunghezza del CV e modello a due colonne | no |
| CV-44 | G05 | /cv | Sezioni nuove (Progetti, Volontariato, Pubblicazioni, Interessi, Referenze, libera) | no |
| CV-45 | G05 | /cv | Rendi più concreto (un punto) | AI-cloud |
| PROF-73 | G04 | /preferenze | Dove vuoi lavorare (In sede, Ibrido, Da remoto) e giorni in ufficio | no |
| PROF-74 | G04 | /preferenze | Lavoro da remoto e all'estero: fuso, paesi, assunzione, soglia partita IVA | no |
| PROF-75 | G04 | /preferenze | Livello (Junior, Intermedio, Senior) | no |
| PROF-76 | G04 | /preferenze | Valuta degli stipendi e cambio | no |
| PROF-77 | G04 | /preferenze | Aziende preferite: Aggiungi ai preferiti | no |
| PROF-78 | G04 | /preferenze | Aziende preferite: Togli dai preferiti | CANC |
| IMP-123 | G09 | /collegamenti | Posta: Scollega | CANC |
| IMP-124 | G10 | /settings/ai | Chiavi AI: riepilogo e Gestisci chiavi | no |
| IMP-125 | G10 | /settings/ai | Spesa AI di questo mese (per provider) | no |
| IMP-126 | G13 | /settings | Menu sezioni: Valutazione degli annunci | no |
| IMP-127 | G13 | /settings | Menu sezioni: Registro delle modifiche | no |
| IMP-128 | G13 | /settings/valutazione | Criteri e pesi (Non conta, Poco, Conta, Molto) | no |
| IMP-129 | G13 | /settings/valutazione | Soglia come voto: Avvisami per gli annunci con voto da | no |
| IMP-130 | G13 | /settings/registro | Registro delle modifiche: Annulla | no |
| IMP-131 | G13 | /settings/registro | Esporta le impostazioni | no |
| IMP-132 | G13 | /settings/registro | Importa le impostazioni | no |
| IMP-133 | G13 | /settings/generale | Formato delle date | no |
| IMP-134 | G13 | /settings/generale | Dimensione del testo | no |
| IMP-135 | G13 | /settings/generale | Chiedi prima di chiudere | no |
| IMP-136 | G13 | /settings/sicurezza | Cosa esce dal PC: registro degli invii al cloud | no |
| IMP-137 | G16 | /settings/sicurezza | Chiavi non leggibili: Reimposta le chiavi | CANC |
| IMP-138 | G09 | /settings/candidature | Da solo: Invia senza chiedere | INVIO |
| IMP-139 | G09 | /settings/candidature | Da solo: tetto, voto minimo, ritmo per sito, giorni per azienda, apprendimento | no |
| IMP-140 | G09 | /settings/candidature | Da solo: Informativa privacy nelle email | no |
| IMP-141 | G09 | /settings/candidature | Calendario in abbonamento: Crea, Rigenera, Spegni | no |
| IMP-142 | G09 | /settings/candidature | Calendario: Scarica tutto in .ics | no |
| IMP-143 | G13 | /settings/ricerca | Pausa tra le richieste e pause per singoli siti | no |
| IMP-144 | G13 | /settings/ricerca | Quando una fonte non risponde: avvisami e spegni dopo N errori | no |
| IMP-145 | G13 | /settings/notifiche | Notifiche di sistema e del browser per evento | no |
| FON-50 | G06 | /annunci › Fonti | Eccezione per Indeed: Revoca l'eccezione | rete |
| FON-51 | G06 | /annunci › Fonti | Guida degli avvisi email: Come si attiva | no |
| FON-52 | G06 | /annunci › Fonti | Impara un sito: avvio | AI-cloud |
| FON-53 | G06 | /annunci › Fonti | Impara un sito: accesso e CAPTCHA fatti a mano | rete |
| FON-54 | G06 | /annunci › Fonti | Impara un sito: Pausa, Avanti un passo, Continua in background | no |
| FON-55 | G06 | /annunci › Fonti | Impara un sito: Usa questo sito / Correggi a mano | no |
| FON-56 | G06 | /annunci › Fonti | Impara un sito: Dimentica la sessione | CANC |
| FON-57 | G06 | /annunci › Fonti | Impara un sito: Rifai accesso e Rivedi le istruzioni | AI-cloud |
| FON-58 | G09 | /annunci › Fonti | Moduli imparati: Conferma i collegamenti | no |
| FON-59 | G09 | /annunci › Fonti | Moduli imparati: Dimentica la ricetta | CANC |
| ANN-69 | G07 | /annunci | Nuova ricerca (finestra) | AI-cloud |
| ANN-70 | G07 | /annunci | Nuova ricerca: Salva per ripeterla | no |
| ANN-71 | G07 | /annunci | Dettagli della ricerca: fasi e fonti lette dal vivo | no |
| ANN-72 | G07 | /annunci | Ricerca: Ferma, Rimanda di un'ora, Parti ora | no |
| ANN-73 | G07 | /annunci | Ordine: migliori / Migliori vicino a casa | no |
| ANN-74 | G07 | /annunci | Filtri Contratto ed Escludi le parole; Togli tutti | no |
| ANN-75 | G07 | /annunci | Aggiungi: foto dell'annuncio | AI-cloud |
| ANN-76 | G09 | /annunci | Aggiungi: Candidatura fatta fuori | no |
| ANN-77 | G07 | /annunci | Concorsi: filtri, Segui / Non seguire più, Apri il bando | rete |
| ANN-78 | G07 | /annunci | Concorsi: Carica il PDF del bando | no |
| ANN-79 | G07 | /annunci | Concorsi: Leggi i requisiti con l'AI | AI-cloud |
| ANN-80 | G07 | /annunci | Concorsi: Aggiungi al calendario | no |
| ANN-81 | G07 | /annunci | Indaga su chi assume: Avvia | AI-cloud |
| ANN-82 | G07 | /annunci | Indagine: Incolla il testo e Rifai il giudizio | AI-cloud |
| ANN-83 | G07 | tutte le pagine | Indagine: avviso del CAPTCHA in tutta l'app | rete |
| ANN-84 | G16 | /annunci | Indagine: Elimina indagine | CANC |
| ANN-85 | G07 | /annunci | Controlla l'azienda: partita IVA (VIES) | rete |
| ANN-86 | G07 | /annunci | Agenzia per il lavoro: Apri l'Albo | rete |
| AZI-45 | G08 | /aziende | Linguette Tutte, Con annunci aperti, Con candidature, Agenzie | no |
| AZI-46 | G08 | /aziende | Filtra le aziende | no |
| AZI-47 | G08 | /aziende | Scheda dell'azienda: Note e cosa hai sentito | no |
| AZI-48 | G08 | /aziende | Riporta nelle ricerche | no |
| AZI-49 | G08 | /aziende | Reputazione: recensioni sui siti | rete |
| AZI-50 | G08 | /aziende | Scheda: Candidatura spontanea | AI-cloud |
| AZI-51 | G08 | /aziende | Agenzia: Sono iscritto, Ho chiamato oggi, Modifica | no |
| AZI-52 | G08 | /aziende | Agenzia: Togli l'iscrizione | CANC |
| AZI-53 | G08 | /contatti | Mostra la rete LinkedIn | no |
| AZI-54 | G16 | /contatti | Rimuovi la rete LinkedIn | CANC |
| CAND-44 | G09 | /candidature | Linguette Tutte, Da fare entro domani, In attesa, Chiuse, Inviate da solo | no |
| CAND-45 | G09 | /candidature | Esporta le candidature in Excel o CSV | no |
| CAND-46 | G09 | /candidature | Copia dell'annuncio | no |
| CAND-47 | G09 | /candidature | Modifica titolo e lettera nell'anteprima | no |
| CAND-48 | G09 | /candidature | Elimina bozza | CANC |
| CAND-49 | G09 | /candidature | Apri il CV inviato | no |
| CAND-50 | G09 | /candidature | Esito incerto: È partita / Prepara di nuovo l'invio | no |
| CAND-51 | G09 | /candidature | Conferma di ricezione dalla posta | AI-cloud |
| CAND-52 | G09 | /candidature | Da solo: cancello e Selezionatore prima dell'invio | INVIO |
| CAND-53 | G09 | /candidature | CAPTCHA o accesso richiesto durante l'invio | INVIO |
| CAND-54 | G09 | /candidatura/colloquio/<id> | Colloquio: tipo, note ed esito, Aggiungi al calendario | no |
| CAND-55 | G09 | /candidatura/offerta/<id> | Pagina dell'offerta: Confronta con e dati dell'offerta | no |
| CAND-56 | G09 | /candidatura/offerta/<id> | Rispetto al mercato: RAL e gruppo professionale (Eurostat) | rete |
| CAND-57 | G09 | /candidatura/offerta/<id> | Contratto o lettera d'offerta: Carica e Leggi | AI-cloud |
| CAND-58 | G09 | /candidatura/offerta/<id> | Rispondi all'offerta: Accetto, Chiedo tempo, Vorrei trattare, Declino | no |
| PROF-79 | G09 | /profilo | Banca risposte: Usa la stessa risposta (domanda simile) | no |
| DASH-17 | G12 | / | Agenda e Prossimo impegno | no |
| DASH-18 | G12 | /statistiche | Risultati: Voti degli annunci | no |
| DASH-19 | G12 | /statistiche | Andamento: ultimi 14 giorni, tabelle e consigli | no |
| DASH-20 | G12 | /statistiche | Andamento: Riscrivi con l'AI | AI-cloud |
| ORG-33 | G12 | /profilo | Corsi per te: Proponi corsi | rete |
| ORG-34 | G12 | /profilo | Preferenze dei corsi: solo gratuiti, spesa massima, ogni settimana | no |
| PIAN-24 | G14 | /candidature | Invio automatico delle candidature in coda (applications.auto_apply.poll_send_due) | INVIO |
| PIAN-25 | G14 | /candidature | Esiti degli invii (applications.sent_outcome.poll_outcomes) | no |
| PIAN-26 | G14 | /profilo | Proposta settimanale dei corsi (courses.suggest.poll_courses) | rete |
| PIAN-27 | G14 | Notifiche | Avviso Andamento ogni 14 giorni (insights.compare.poll_reports) | no |
| PIAN-28 | G14 | Notifiche | Promemoria di scadenze e colloqui (notifications.reminders.poll_reminders) | no |
| PIAN-29 | G14 | /profilo | Aggiornamento dei dati ESCO (jobs.esco_install.poll_esco_update) | rete |
| PIAN-30 | G14 | /annunci | Pulizia delle indagini vecchie (inquiry.service.daily_cleanup) | CANC |

## Tolte

| id | elemento | perché |
|---|---|---|
| NAV-53 | Errori (bottone in alto con badge) | il pulsante Errori in testata non esiste più: gli errori stanno in Admin e negli Avvisi |
| AVV-41 | Continua (passo desideri) | il passo dei desideri è l'ultimo e si chiude con «Fine» (AVV-44) |
| AVV-45 | Salta (passo finale) | non c'è più un passo finale separato da saltare |
| IMP-32 | Menu sezioni: Connettori e plugin | la sezione Connettori e plugin non esiste più (Collegamenti) |
| ANN-12 | Aggiorna con i filtri attuali | si cambia la ricerca con «Modifica» (ANN-11) |
| ANN-14 | Rinomina ricerca (finestra: Nome + Salva) | la finestra di rinomina è la finestra «Modifica la ricerca» (ANN-11) |

## Spostate

| id | elemento | pagina vecchia | pagina nuova |
|---|---|---|---|
| NAV-12 | Impostazioni (menu) | barra laterale · menu utente | tutte le pagine |
| NAV-21 | Cerca o esegui (Ctrl K) | palette (Ctrl K) | tutte le pagine |
| PROF-35 | Iscrizione alle categorie protette (L. 68/99) | /profilo | /preferenze |
| IMP-01 | Salva in SearchJob (segnalibro da trascinare) | /importa | /settings/generale |
| AZI-10 | Valuta reputazione | /aziende | API |
| AZI-16 | Trova contatti dell'azienda | /aziende | API |
| AI-01 | Simula 10 minuti (apri) | /candidature | /candidatura/colloquio/<id> |
| AI-02 | Simulazione: Inizia | /candidature | /candidatura/colloquio/<id> |
| AI-03 | Simulazione: La tua risposta + invio | /candidature | /candidatura/colloquio/<id> |
| AI-04 | Negoziazione: Scrivi con l'AI | /candidature | /offerte |
| CAND-23 | Cronologia degli invii ed esportazione delle candidature | /settings/candidature | /candidature |
| CAND-25 | Preparazione al colloquio: Prepara | /candidature | /candidatura/colloquio/<id> |
| CAND-26 | Riflessione dopo il colloquio: Storie usate + Salva la riflessione | /candidature | /candidatura/colloquio/<id> |
| CAND-28 | Offerte: Modifica <azienda> | /candidature | /offerte |
| CAND-29 | Offerta: campi (RAL, benefit, ferie...) + Salva / Annulla | /candidature | /offerte |
| CAND-30 | Offerte: Prepara risposta | /candidature | /offerte |
| CAND-31 | Negoziazione: La tua risposta (campo) | /candidature | /offerte |
| CAND-32 | Negoziazione: Copia | /candidature | /offerte |
| CAND-33 | Negoziazione: Chiudi | /candidature | /offerte |
| CAND-34 | Risposta: Oggetto + Scrivi email | /candidature | /offerte |
| CAND-35 | Offerte: calcola tempi di viaggio | /candidature | /offerte |
| CAND-42 | Finestra «Confermi l'invio?»: Conferma / Annulla | /annunci, / e /candidature | /candidature |
| IMP-02 | Posta: indirizzo email, servizio, password per le app, impostazioni manuali | /settings/candidature | /collegamenti |
| IMP-03 | Posta: Verifica | /settings/candidature | /collegamenti |
| IMP-04 | Posta: Invia prova | /settings/candidature | /collegamenti |
| IMP-05 | Posta: guida Gmail (password per app, 3 passi) | /settings/candidature | /collegamenti |
| IMP-09 | Chiavi AI: Aggiungi chiave | /settings/ai | /settings/sistema |
| IMP-10 | Nuova chiave: Servizio (ricerca), campi, Indirizzo, Nome | /settings/ai | /settings/sistema |
| IMP-11 | Nuova chiave: Verifica | /settings/ai | /settings/sistema |
| IMP-12 | Nuova chiave: Salva | /settings/ai | /settings/sistema |
| IMP-13 | Chiave: Verifica di nuovo | /settings/ai | /settings/sistema |
| IMP-14 | Chiave: Credito caricato (€) + Ho ricaricato | /settings/ai | /settings/sistema |
| IMP-15 | Chiave: Nome | /settings/ai | /settings/sistema |
| IMP-16 | Chiave: Usa per prima | /settings/ai | /settings/sistema |
| IMP-17 | Chiave: Apri la console | /settings/ai | /settings/sistema |
| IMP-18 | Chiave: Elimina / Eliminare la chiave? Elimina / Annulla | /settings/ai | /settings/sistema |
| IMP-19 | Chiave: espandi riga | /settings/ai | /settings/sistema |
| CAND-37 | Risultati: intestazioni ordinabili (Gruppo, Tempo medio, ...) | /candidature | /statistiche |
| CAND-38 | Risultati: Raggruppa per | /candidature | /statistiche |
| CAND-39 | Risultati: Proposte - Applica | /candidature | /statistiche |
| CAND-40 | Risultati: Proposte - Ignora | /candidature | /statistiche |
| CAND-41 | Risultati: Proposte - Annulla | /candidature | /statistiche |
| IMP-102 | Posta e connettori in Collegamenti (vecchi indirizzi) | /settings/candidature | /settings |
| IMP-51 | Ricerca: Soglia di punteggio | /settings/ricerca | /settings/valutazione |
| IMP-62 | Ricerca: Annuncio vecchio dopo (giorni) | /settings/ricerca | /settings/valutazione |
| IMP-63 | Ricerca: Punti tolti a un annuncio vecchio | /settings/ricerca | /settings/valutazione |
| IMP-64 | Ricerca: Ripubblicazioni per l'etichetta «ripubblicato» | /settings/ricerca | /settings/valutazione |
| IMP-65 | Ricerca: Punti tolti a un annuncio ripubblicato | /settings/ricerca | /settings/valutazione |
| IMP-66 | Ricerca: Punteggio massimo con un requisito mancante | /settings/ricerca | /settings/valutazione |
| IMP-67 | Ricerca: Punti tolti sotto i minimi contrattuali | /settings/ricerca | /settings/valutazione |
| IMP-69 | Ricerca: Punti in più per gli annunci L. 68/99 compatibili | /settings/ricerca | /settings/valutazione |
| IMP-70 | Ricerca: Annuncio senza scadenza (punti in meno) | /settings/ricerca | /settings/valutazione |
| IMP-71 | Ricerca: Pagina senza dati strutturati (punti in meno) | /settings/ricerca | /settings/valutazione |
| IMP-72 | Ricerca: Non più sul sito dell'azienda (punti in meno) | /settings/ricerca | /settings/valutazione |
| IMP-73 | Ricerca: Stesso testo in più città (punti in meno) | /settings/ricerca | /settings/valutazione |
| IMP-74 | Ricerca: Prefiltro prima della valutazione AI | /settings/ricerca | /settings/valutazione |
| IMP-75 | Ricerca: Soglia di affinità (%) | /settings/ricerca | /settings/valutazione |
| PIAN-14 | Pulizia azioni vecchie (actions.service.daily_cleanup) | /errori | /admin › Errori |
| MON-01 | Scheda Agenti AI dell'app | /errori | /admin › Errori |
| MON-02 | Scheda Sviluppo (solo con dettagli tecnici) | /errori | /admin › Errori |
| MON-03 | Livello (Tutti i livelli ...) | /errori | /admin › Errori |
| MON-04 | Stato: Aperti / Risolti / Tutti | /errori | /admin › Errori |
| MON-05 | Cerca negli errori | /errori | /admin › Errori |
| MON-06 | Errore: Regola per il ruolo + Ruolo a cui applicarla | /errori | /admin › Errori |
| MON-07 | Errore: Proponi soluzione | /errori | /admin › Errori |
| MON-08 | Errore: Applica | /errori | /admin › Errori |
| MON-09 | Errore: Annulla | /errori | /admin › Errori |
| MON-10 | Regole attive: Disattiva | /errori | /admin › Errori |
| MON-11 | Toast «Non riuscito»: Indaga | /errori | /admin › Errori |
| MON-12 | Toast «Non riuscito»: Ignora | /errori | /admin › Errori |
| MON-13 | Indaga: Chiedi all'Assistente | /errori | /admin › Errori |
| MON-14 | Indaga: azioni suggerite (Apri i collegamenti, Apri le impostazioni email, Sblocca la cassaforte, Apri le chiavi API, Apri le fonti, Chiudi e riprova) | /errori | /admin › Errori |

## Aggiornate sul posto (etichetta, passi, atteso, rotta o esterno)

NAV-07, NAV-13, NAV-14, NAV-23, NAV-27, NAV-31, AVV-33, AVV-34, AVV-35, AVV-36, AVV-37, AVV-38, AVV-39, AVV-42, AVV-43, AVV-44, PROF-26, PROF-27, PROF-28, DOC-12, DOC-22, DOC-32, DOC-35, PROF-48, CV-04, CV-16, CV-26, CV-27, CV-34, CV-36, FON-07, FON-12, FON-21, ANN-09, ANN-10, ANN-11, ANN-13, ANN-15, ANN-17, ANN-19, ANN-20, ANN-21, ANN-22, ANN-23, ANN-24, ANN-25, ANN-26, ANN-27, ANN-39, ANN-41, ANN-42, ANN-60, ANN-65, AZI-15, CAND-02, CAND-04, CAND-10, CAND-13, CAND-18, CAND-19, CAND-36, NAV-41, DASH-11, DASH-15, NAV-45, NAV-46, NAV-47, ORG-01, ORG-03, ORG-05, ORG-08, IMP-100, IMP-105, IMP-106, IMP-27, IMP-29, IMP-30, IMP-37, IMP-77, IMP-78, NAV-49, NAV-50, IMP-113, IMP-114, IMP-122
