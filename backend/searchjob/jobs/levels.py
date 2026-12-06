"""Criteri e affidabilità a 4 livelli (spec ridisegno §3.3): Non conta · Poco · Conta · Molto.

Il livello (0-3) è ciò che l'utente sceglie, i punti li calcola SearchJob da questa tabella.
Adattato da docs/design/prototipo/index.src.html (`LVV`). Il collegamento al punteggio è in R9 (F3-F6).
"""
from typing import Any

LEVEL_NAMES = ("Non conta", "Poco", "Conta", "Molto")

# punti dei 4 livelli per criterio (w.* = criteri del punteggio, a.* = annunci poco affidabili);
# w.req è il tetto al punteggio con un requisito obbligatorio mancante: 100 = nessun tetto
POINTS: dict[str, tuple[int, int, int, int]] = {
    "w.ct": (0, 3, 5, 10), "w.mode": (0, 5, 10, 20), "w.lv": (0, 5, 10, 20), "w.tu": (0, 3, 5, 10),
    "w.tux": (0, 5, 10, 20), "w.km": (0, 6, 12, 20), "w.pay": (0, 5, 10, 20), "w.req": (100, 70, 50, 30),
    "w.fresh": (0, 2, 4, 8), "w.ben": (0, 2, 4, 8), "w.plus": (0, 3, 5, 10), "w.exp": (0, 5, 10, 20),
    "w.agz": (0, 3, 6, 12), "w.ora": (0, 5, 10, 20),
    "a.old": (0, 5, 10, 20), "a.rep": (0, 3, 5, 10), "a.min": (0, 8, 15, 25), "a.gone": (0, 8, 15, 25),
    "a.city": (0, 3, 5, 10), "a.due": (0, 1, 2, 5), "a.ld": (0, 2, 3, 6), "a.nopay": (0, 2, 4, 8),
    "a.vague": (0, 3, 5, 10), "a.mail": (0, 2, 4, 8),
}
CRITERIA_KEYS = tuple(k for k in POINTS if k.startswith("w."))
RELIABILITY_KEYS = tuple(k for k in POINTS if k.startswith("a."))

# livello di serie (decisione della regia, 06/12/2026): finché la pagina Valutazione non c'è (R9b) il profilo di
# serie dà ESATTAMENTE i voti di prima. I criteri che esistono già stanno sul livello che ne dà il valore di oggi
# (vedi `LEGACY_EFFECT`: finché il livello è quello di serie, valgono i punti di oggi); i criteri nuovi e i segnali
# nuovi di affidabilità stanno su «Non conta». «Distanza» è «Molto» (oggi −20), non «Conta» come nel prototipo.
_DEFAULT_CRITERIA = {"w.ct": 2, "w.mode": 0, "w.lv": 0, "w.tu": 2, "w.tux": 2, "w.km": 3, "w.pay": 2, "w.req": 2,
                     "w.fresh": 0, "w.ben": 0, "w.plus": 0, "w.exp": 0, "w.agz": 0, "w.ora": 0}
_DEFAULT_RELIABILITY = {"a.old": 2, "a.rep": 2, "a.min": 2, "a.gone": 2, "a.city": 2, "a.due": 2, "a.ld": 2,
                        "a.nopay": 0, "a.vague": 0, "a.mail": 0}
# (bonus, malus) di oggi dei criteri già esistenti, validi finché il livello è quello di serie
LEGACY_EFFECT: dict[str, tuple[int, int]] = {"w.pay": (5, 15), "w.km": (5, 20), "w.ct": (0, 10), "w.tu": (0, 0),
                                             "w.tux": (0, 5)}

# peso che hanno oggi i criteri già esistenti (il più grande dei due versi), per la prova dei predefiniti
TODAY: dict[str, int] = {"w.ct": 10, "w.tu": 5, "w.pay": 15, "w.km": 20, "w.req": 50, "a.old": 10, "a.rep": 5,
                         "a.min": 15, "a.gone": 15, "a.city": 5, "a.due": 2, "a.ld": 3}


def default_criteria_levels() -> dict[str, int]:
    return dict(_DEFAULT_CRITERIA)


def default_reliability_levels() -> dict[str, int]:
    return dict(_DEFAULT_RELIABILITY)


def points(key: str, level: int) -> int:
    return POINTS[key][level]


def effect(key: str, level: int) -> tuple[int, int]:
    """(bonus, malus) di un criterio. Livello di serie di un criterio che esiste già: i punti di oggi; altrimenti
    quelli del livello (a metà per lo stipendio, a un quarto per la distanza: come il prototipo, solo malus per gli altri)."""
    if key in LEGACY_EFFECT and level == _DEFAULT_CRITERIA[key]:
        return LEGACY_EFFECT[key]
    p = POINTS[key][level]
    return {"w.pay": (p // 2, p), "w.km": (p // 4, p), "w.tu": (p, 0)}.get(key, (0, p))


def check_levels(value: dict[str, Any] | None, keys: tuple[str, ...]) -> dict[str, int] | None:
    """Solo criteri conosciuti e livelli da 0 a 3 (altrimenti ValueError con testo per l'utente)."""
    if value is None:
        return None
    unknown = set(value) - set(keys)
    if unknown:
        raise ValueError(f"Criteri sconosciuti: {', '.join(sorted(unknown))}")
    for key, level in value.items():
        if isinstance(level, bool) or not isinstance(level, int) or not 0 <= level <= 3:
            raise ValueError(f"Livello non valido per «{key}»: serve un numero da 0 a 3")
    return value


# affidabilità: criterio → campo di `AppSettings` che oggi porta lo stesso peso
RELIABILITY_FIELDS = {"a.old": "stale_malus", "a.rep": "repost_malus", "a.min": "minimi_malus",
                      "a.gone": "ghost_gone_malus", "a.city": "ghost_multicity_malus",
                      "a.due": "ghost_no_deadline_malus", "a.ld": "ghost_unstructured_malus"}


def reliability_view(cfg: Any, levels: dict[str, int] | None) -> Any:
    """Copia delle impostazioni con i pesi dell'affidabilità decisi dai livelli (F6). Un livello ancora quello di
    serie lascia il valore salvato (chi aveva personalizzato un peso non lo perde); uno cambiato vale i suoi punti.
    Senza livelli, `cfg` così com'è."""
    if not levels:
        return cfg
    from types import SimpleNamespace

    base = default_reliability_levels()
    values = cfg.model_dump() if hasattr(cfg, "model_dump") else dict(vars(cfg))
    for key, field in RELIABILITY_FIELDS.items():
        level = levels.get(key, base[key])
        if level != base[key]:
            values[field] = points(key, level)
    return SimpleNamespace(**values)


def requirement_cap(cfg: Any, levels: dict[str, int] | None) -> int:
    """Tetto al punteggio con un requisito obbligatorio mancante: il livello, se non è quello di serie."""
    level = (levels or {}).get("w.req", _DEFAULT_CRITERIA["w.req"])
    return int(cfg.requirement_cap) if level == _DEFAULT_CRITERIA["w.req"] else points("w.req", level)


# testi della pagina Valutazione (Impostazioni): (criterio, nome, spiegazione, gruppo, segno)
CATALOG: tuple[tuple[str, str, str, str, str], ...] = (
    ("w.tu", "Turni che preferisci", "I turni che hai scelto nelle preferenze.", "A favore: aggiungono punti", "+"),
    ("w.fresh", "Annuncio appena uscito", "Pubblicato da meno di 2 giorni: rispondi tra i primi.",
     "A favore: aggiungono punti", "+"),
    ("w.ben", "Benefit", "Buoni pasto, mensa, straordinari pagati, welfare.", "A favore: aggiungono punti", "+"),
    ("w.plus", "Competenze in più", "Hai qualcosa che chiedono come «gradito», per esempio il patentino.",
     "A favore: aggiungono punti", "+"),
    ("w.ct", "Contratto diverso dal tuo", "Il contratto non è quello che preferisci.", "Contro: tolgono punti", "−"),
    ("w.km", "Troppo lontano", "Oltre il raggio che hai scelto.", "Contro: tolgono punti", "−"),
    ("w.tux", "Turni che non vuoi", "Per esempio notte o tre turni.", "Contro: tolgono punti", "−"),
    ("w.pay", "Stipendio basso", "Sotto il minimo che hai messo nelle preferenze.", "Contro: tolgono punti", "−"),
    ("w.ora", "Orario diverso", "Part-time se cerchi tempo pieno, o il contrario.", "Contro: tolgono punti", "−"),
    ("w.exp", "Esperienza richiesta più alta", "Chiedono più anni di quelli che hai.", "Contro: tolgono punti", "−"),
    ("w.mode", "Modo di lavorare diverso", "In sede, ibrido o da remoto, diverso dalle tue preferenze.",
     "Contro: tolgono punti", "−"),
    ("w.lv", "Livello diverso", "Junior, intermedio o senior, diverso da quello che cerchi.",
     "Contro: tolgono punti", "−"),
    ("w.agz", "Annuncio di un'agenzia", "Lo pubblica un'agenzia per il lavoro, non l'azienda.",
     "Contro: tolgono punti", "−"),
    ("w.req", "Requisito obbligatorio mancante", "Per esempio una patente che non hai: il punteggio non supera il tetto.",
     "Tetto al punteggio", "tetto"),
    ("a.old", "Annuncio vecchio", "Pubblicato da molto tempo.", "Annunci fermi o vecchi", "−"),
    ("a.rep", "Ripubblicato tante volte", "Più volte in 3 mesi: forse il posto non si riempie.",
     "Annunci fermi o vecchi", "−"),
    ("a.gone", "Sparito dal sito dell'azienda", "Il link dell'annuncio non funziona più.", "Annunci fermi o vecchi", "−"),
    ("a.due", "Senza scadenza", "Non dice fino a quando si può rispondere.", "Annunci fermi o vecchi", "−"),
    ("a.vague", "Testo vago", "Non dice bene la mansione o cosa chiedono.", "Annunci fatti male", "−"),
    ("a.nopay", "Stipendio non indicato", "Nessuna cifra, né il contratto nazionale.", "Annunci fatti male", "−"),
    ("a.mail", "Contatto solo con email personale",
     "Per esempio un indirizzo Gmail invece di quello dell'azienda.", "Annunci fatti male", "−"),
    ("a.min", "Paga sotto i minimi di legge", "Più bassa del contratto nazionale del settore.",
     "Annunci fatti male", "−"),
    ("a.city", "Stesso testo in tante città", "Lo stesso annuncio in 3 città o più.", "Annunci fatti male", "−"),
    ("a.ld", "Pagina poco ordinata", "Il sito non indica in modo chiaro i dati dell'annuncio.",
     "Annunci fatti male", "−"),
)


def catalog() -> list[dict[str, Any]]:
    return [{"key": k, "label": label, "hint": hint, "group": group, "sign": sign, "points": list(POINTS[k]),
             "default": (_DEFAULT_CRITERIA | _DEFAULT_RELIABILITY)[k]}
            for k, label, hint, group, sign in CATALOG]
