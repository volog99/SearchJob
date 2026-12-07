"""Nomi in italiano dei lavori in background (pannello «Attività», registro delle azioni, Assistente)."""

LABELS = {
    "document.extract": "Lettura di un documento", "document.analyze": "Analisi di un documento",
    "search.run": "Ricerca annunci", "discovery.run": "Ricerca di nuove fonti",
    "job.import": "Importazione di un annuncio", "application.form": "Compilazione del modulo di candidatura",
    "interview.prep": "Preparazione al colloquio", "profile.checks": "Controllo del profilo",
    "cv.refresh": "Aggiornamento del CV", "letter.refresh": "Aggiornamento della lettera", "autoapply.prepare": "Candidature inviate da sole",
    "sources.find": "Ricerca di nuove fonti", "backup.run": "Backup dei dati",
    "affinita.scarica": "Scaricamento del modello di affinità", "devmode.run": "Modifica in modalità sviluppo",
    "inquiry.run": "Indagine su chi assume",
}


def label_of(kind: str) -> str:
    return LABELS.get(kind, "Operazione in corso")
