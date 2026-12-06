"""Pulizia dei soli due testi che il monitor lascia passare: il nome della fonte e il nome del modello AI.

Tutto il resto degli eventi è fatto di numeri, elenchi chiusi e identificatori (spec del monitor, «Dati personali»).
"""

import re
from typing import Annotated
from urllib.parse import urlsplit

from pydantic import AfterValidator

from searchjob.core.redact import scrub

NAME_MAX = 60
MODEL_MAX = 80
_INPUT_MAX = 2000  # oltre non serve leggere: si taglia prima delle espressioni regolari

_ADDRESS = re.compile(r"\S*://\S*|\bwww\.\S+", re.IGNORECASE)
_BARE_ADDRESS = re.compile(r"\b((?:[a-z0-9\-]+\.)+[a-z]{2,})[/?#]\S*", re.IGNORECASE)  # indeed.it/…, sito.it?…
_EMAIL = re.compile(r"\S*@\S*")
_LONG_NUMBER = re.compile(r"\+?\d(?:[ .\-/]?\d){5,}")  # 6 o più cifre, anche separate (telefoni, codici)
_SPACES = re.compile(r"\s+")


def _host(match: re.Match[str]) -> str:
    address = match.group(0)
    if "://" not in address:
        address = "http://" + address
    try:
        return urlsplit(address).hostname or ""
    except ValueError:
        return ""


def _base(text: str) -> str:
    """Indirizzi ridotti all'host, email tolte, caratteri non stampabili tolti."""
    text = scrub("".join(c if c.isprintable() else " " for c in str(text)[:_INPUT_MAX]))
    return _EMAIL.sub(" ", _ADDRESS.sub(_host, text))


def _join(text: str, limit: int) -> str:
    return _SPACES.sub(" ", text).strip()[:limit].strip()


def clean_name(text: str) -> str:
    """Nome di una fonte o di un sito: solo host degli indirizzi (anche senza `://` né `www.`), niente email né
    numeri di 6 o più cifre."""
    return _join(_LONG_NUMBER.sub(" ", _BARE_ADDRESS.sub(r"\1", _base(text))), NAME_MAX)


def clean_model(text: str) -> str:
    """Nome di un modello: le cifre restano (sono versioni), via email e parti degli indirizzi oltre l'host."""
    return _join(_base(text), MODEL_MAX)


SourceName = Annotated[str, AfterValidator(clean_name)]
ModelName = Annotated[str, AfterValidator(clean_model)]
