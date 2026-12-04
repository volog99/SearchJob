"""Pezzi comuni dei moduli ATS: luogo dell'annuncio e lavoro da remoto."""

REMOTE = "Da remoto"
TIMEOUT = 30


class AtsError(ValueError):
    """Lettura di una bacheca non riuscita: il messaggio è già in italiano per l'utente."""


def place(*parts: object, remote: bool = False) -> str | None:
    """Parti del luogo senza vuoti né doppioni; «Da remoto» se manca il luogo e l'annuncio è da remoto."""
    seen = list(dict.fromkeys(str(p).strip() for p in parts if p and str(p).strip()))
    return ", ".join(seen) or (REMOTE if remote else None)
