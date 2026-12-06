"""Sezioni di Impostazioni e Profilo trovabili da Ctrl K, con i sinonimi (F48). Un solo elenco: quando le
Impostazioni cambiano sezioni (tappa R9) si aggiorna qui, e il test confronta gli indirizzi con quelli veri."""

from searchjob.quicksearch.text import fold

LIMIT = 6

# (indirizzo, titolo, parole che l'utente può usare)
_ROWS: list[tuple[str, str, str]] = [
    ("/settings/generale", "Impostazioni › Generale", "aspetto lingua tema backup copia dati scorciatoie"),
    ("/settings/sicurezza", "Impostazioni › Account e sicurezza",
     "password cassaforte blocco privacy account pseudonimi documenti identita"),
    ("/settings/ai", "Impostazioni › Intelligenza artificiale",
     "ai chiave api key provider anthropic openrouter modello spesa budget costi tetto soldi euro limite"),
    ("/settings/sistema", "Impostazioni › Sistema", "manutenzione database aggiornamenti compatta uso ai"),
    ("/settings/ricerca", "Impostazioni › Ricerca annunci",
     "fonti fonte siti indeed lever soglia punteggio minimo affinita valutazione frequenza"),
    ("/settings/candidature", "Impostazioni › Candidature", "posta email limiti portali spontanee esperimenti invio"),
    ("/settings/valutazione", "Impostazioni › Valutazione degli annunci",
     "soglia voto criteri pesi livelli punteggio affidabilita truffa prefiltro"),
    ("/settings/registro", "Impostazioni › Registro delle modifiche", "registro modifiche annulla esporta importa"),
    ("/settings/notifiche", "Impostazioni › Notifiche", "avvisi notifiche email eventi"),
    ("/settings/avanzate", "Impostazioni › Avanzate", "avanzate dettagli tecnici sviluppo connettori collegamenti mcp calendario"),
    ("/profilo", "Profilo › Dati personali", "indirizzo casa via telefono email nome dati anagrafica"),
    ("/profilo", "Profilo › Documenti", "documento documenti carica caricare attestato diploma pdf file identita"),
    ("/profilo", "Profilo › Esperienze e competenze", "esperienze lavoro competenze lingue studi formazione"),
    ("/preferenze", "Preferenze", "turni stipendio contratto zona distanza ruoli orari"),
    ("/obblighi", "Obblighi e Registro del Centro per l'impiego", "cpi naspi registro scadenze convocazione"),
]

SECTIONS: list[dict[str, str]] = [{"id": a, "title": t, "keywords": k} for a, t, k in _ROWS]


def find(query: str) -> list[dict[str, str]]:
    """Le sezioni in cui ogni parola della ricerca compare (nel titolo o nei sinonimi)."""
    words = [w for w in fold(query).split() if len(w) >= 2]
    if not words:
        return []
    found = []
    for s in SECTIONS:
        hay = fold(f"{s['title']} {s['keywords']}")
        if all(w in hay for w in words):
            found.append(s)
    return found[:LIMIT]
