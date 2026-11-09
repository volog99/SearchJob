"""Mansione dell'annuncio (spec Dashboard §4.1), senza AI: titolo → professione ESCO in italiano;
se non riconducibile, titolo normalizzato (minuscole, senza «m/f», sedi e codici)."""

import re

from searchjob.jobs.esco import _key, load_index

_GENDER = re.compile(r"\(?\b(?:m|f|x|nb|uomo|donna)(?:\s*/\s*(?:m|f|x|nb|uomo|donna))+\b\)?", re.I)
_CODE = re.compile(r"\b(?:rif\.?|ref\.?|cod\.?|codice|id)\s*[:#]?\s*[\w-]*\d[\w-]*", re.I)
_PLACE = re.compile(r"\s+[-–|·]\s+.*$")
_PLACE_WORDS = re.compile(r"\b(?:sede di|presso|in zona|zona)\b.*$", re.I)
MAX_WORDS = 5


def normalize_title(title: str | None) -> str:
    text = _GENDER.sub(" ", title or "")
    text = _CODE.sub(" ", text)
    text = _PLACE.sub("", text)
    text = _PLACE_WORDS.sub("", text)
    return " ".join(re.sub(r"[^\w\s'/+]", " ", text.lower()).split())


def occupation(title: str | None) -> tuple[str | None, str]:
    """(URI ESCO o None, etichetta). Si cerca il pezzo di titolo più lungo che è un nome di professione."""
    label = normalize_title(title)
    index = load_index()
    if index and label:
        words = _key(label).split()
        for size in range(min(MAX_WORDS, len(words)), 0, -1):
            for start in range(len(words) - size + 1):
                if found := index.codes.get(" ".join(words[start:start + size])):
                    return found[0] or None, found[1]
    return None, label
