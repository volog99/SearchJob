"""Email finte in italiano (nessuna reale) per la classificazione delle risposte: (oggetto, testo, categoria)."""

CASES: list[tuple[str, str, str]] = [
    ("Invito a colloquio - Magazziniere", "Gentile candidata, la invitiamo a un colloquio il 20 novembre alle 10:30 presso la nostra sede.", "colloquio"),
    ("Colloquio conoscitivo", "Buongiorno, saremmo lieti di fissare un colloquio. Ci indichi la sua disponibilità.", "colloquio"),
    ("Candidatura Addetto picking", "Vorremmo conoscerla di persona: è disponibile per un incontro conoscitivo martedì 18/11/2026 ore 9.00?", "colloquio"),
    ("Re: candidatura", "Grazie per la candidatura, abbiamo il piacere di invitarla a un colloquio telefonico.", "colloquio"),
    ("Interview invitation", "We would like to invite you to an interview next week.", "colloquio"),
    ("Selezione Operaio", "Il suo profilo ci interessa, vorremmo fissare un appuntamento per un colloquio.", "colloquio"),
    ("Convocazione", "La convochiamo per un colloquio di selezione il giorno 3 dicembre alle ore 15.", "colloquio"),
    ("Esito candidatura", "Grazie per l'interesse. Purtroppo la sua candidatura non è stata selezionata.", "rifiuto"),
    ("Aggiornamento sulla selezione", "Abbiamo deciso di proseguire con altri candidati il cui profilo è più in linea.", "rifiuto"),
    ("Candidatura Magazziniere", "Grazie per aver inviato il CV. Al momento non potremo procedere con la sua candidatura.", "rifiuto"),
    ("Your application", "Unfortunately we have decided not to move forward with your application.", "rifiuto"),
    ("Esito", "La ringraziamo, ma la posizione è stata assegnata ad altri candidati.", "rifiuto"),
    ("Selezione chiusa", "Il suo profilo non rientra nei requisiti richiesti per questa posizione.", "rifiuto"),
    ("Risposta candidatura", "Le comunichiamo che non è stato selezionato per il proseguimento dell'iter.", "rifiuto"),
    ("Documenti richiesti", "Per proseguire le chiediamo di inviarci copia dei documenti e dell'attestato di sicurezza.", "documenti"),
    ("Integrazione candidatura", "Ci servirebbero alcuni documenti: certificato dei carichi pendenti e attestati.", "documenti"),
    ("Richiesta certificazioni", "Può allegare le certificazioni del patentino del muletto?", "documenti"),
    ("Documentazione", "Per completare la pratica ci invii i documenti richiesti entro venerdì.", "documenti"),
    ("Conferma ricezione candidatura", "Abbiamo ricevuto la sua candidatura, la valuteremo al più presto.", "conferma"),
    ("Grazie per la tua candidatura", "Grazie per aver applicato! Abbiamo ricevuto il tuo CV.", "conferma"),
    ("Application received", "Thank you for applying. We have received your application.", "conferma"),
    ("Ricezione CV", "Questa è una conferma automatica di ricezione della candidatura.", "conferma"),
    ("Candidatura ricevuta", "La sua candidatura è stata ricevuta correttamente dal nostro sistema.", "conferma"),
    ("Le offerte della settimana", "Scopri le nuove posizioni aperte. Per non ricevere più queste email: annulla iscrizione.", "altro"),
    ("Newsletter Acme", "Novità dal mondo Acme. Disiscriviti in qualsiasi momento.", "altro"),
    ("Aggiornamento privacy", "Abbiamo aggiornato la nostra informativa privacy. Unsubscribe.", "altro"),
    ("Sondaggio", "Ci aiuti a migliorare il nostro processo di selezione? Annulla iscrizione qui.", "altro"),
    ("Conferma", "Abbiamo ricevuto la tua candidatura. Purtroppo, dato l'elevato numero, risponderemo solo ai selezionati.", "conferma"),
    ("Re: colloquio", "Purtroppo martedì non riusciamo: spostiamo il colloquio a giovedì.", "colloquio"),
]
AMBIGUOUS: list[tuple[str, str]] = [
    ("Re: candidatura", "Buongiorno, la ricontatteremo nei prossimi giorni."),
    ("Info", "Ci può richiamare al numero indicato in firma?"),
    ("Aggiornamento", "La selezione è ancora in corso, le faremo sapere."),
    ("Candidatura", "La sua candidatura è in esame: la valuteremo insieme a quella degli altri candidati."),
]
# Conferme automatiche che citano anche altro: mai uno stato deciso dalle sole parole chiave
MIXED: list[tuple[str, str]] = [
    ("Candidatura ricevuta", "Abbiamo ricevuto il tuo CV: se in linea verrai contattato per un colloquio."),
    ("Conferma ricezione", "Abbiamo ricevuto la tua candidatura: la contatteremo per un colloquio, purtroppo non a tutti."),
]
