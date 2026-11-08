# Mesi italiani adattati da rendercv/src/rendercv/schema/models/locale/other_locales/italian.yaml
"""Date parziali nei formati usati in CV e documenti italiani."""

import re

from pydantic import BaseModel

MONTHS = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
          "settembre", "ottobre", "novembre", "dicembre"]
ABBR = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]
_ONGOING = {"ad oggi", "oggi", "in corso", "presente", "attuale", "a oggi", "tuttora"}


class PartialDate(BaseModel):
    year: int | None = None
    month: int | None = None
    ongoing: bool = False

    def to_iso(self) -> str | None:
        if self.ongoing or self.year is None:
            return None
        return f"{self.year:04d}-{self.month:02d}" if self.month else f"{self.year:04d}"


def _month_from_word(word: str) -> int | None:
    word = word.lower().rstrip(".")
    if word in MONTHS:
        return MONTHS.index(word) + 1
    return ABBR.index(word[:3]) + 1 if word[:3] in ABBR and len(word) <= 4 else None


def parse_it_date(text: str | None) -> PartialDate | None:
    if not text:
        return None
    s = text.strip().lower()
    if s in _ONGOING:
        return PartialDate(ongoing=True)
    if m := re.fullmatch(r"(?:\d{1,2}[/.-])?(\d{1,2})[/.-](\d{4})", s):
        month, year = int(m.group(1)), int(m.group(2))
        return PartialDate(year=year, month=month) if 1 <= month <= 12 else None
    if m := re.fullmatch(r"(\d{4})-(\d{1,2})(?:-\d{1,2})?", s):
        month = int(m.group(2))
        return PartialDate(year=int(m.group(1)), month=month) if 1 <= month <= 12 else None
    if m := re.fullmatch(r"([a-zà]+\.?)\s+(\d{4})", s):
        month = _month_from_word(m.group(1))
        return PartialDate(year=int(m.group(2)), month=month) if month else None
    if re.fullmatch(r"(19|20)\d{2}", s):
        return PartialDate(year=int(s))
    return None


def months_between(start: PartialDate, end: PartialDate) -> int:
    """Mesi tra due date (mese mancante = gennaio per l'inizio, dicembre per la fine)."""
    assert start.year is not None and end.year is not None
    return (end.year - start.year) * 12 + (end.month or 12) - (start.month or 1)
