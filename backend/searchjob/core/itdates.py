"""Date scritte in italiano dentro un testo («15 dicembre 2026», «30/11/26»), in ora di Roma (regola 57).

Spostato da mail/replies.py per riusarlo anche nei corsi (scadenza delle iscrizioni)."""

import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ROME = ZoneInfo("Europe/Rome")
MONTHS = {m: i + 1 for i, m in enumerate(["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
                                           "agosto", "settembre", "ottobre", "novembre", "dicembre"])}


def future_dates(t: str, sent: datetime) -> list[tuple[int, datetime]]:
    """(posizione, data) di ogni data futura nel testo; le date passate (es. «candidatura del 03/11») si scartano."""
    found: list[tuple[int, int, int, int | None]] = []
    for m in re.finditer(r"\b(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2,4}))?\b", t):
        found.append((m.start(), int(m.group(1)), int(m.group(2)), int(m.group(3)) if m.group(3) else None))
    for m in re.finditer(r"\b(\d{1,2}) (" + "|".join(MONTHS) + r")\b(?: (\d{4}))?", t):
        found.append((m.start(), int(m.group(1)), MONTHS[m.group(2)], int(m.group(3)) if m.group(3) else None))
    out = []
    for pos, day, month, year in found:
        try:
            when = datetime((year + 2000 if year and year < 100 else year) or sent.year, month, day, tzinfo=ROME)
        except ValueError:
            continue
        if when.date() < sent.date() and year is None:
            when = when.replace(year=when.year + 1)  # «3 gennaio» scritto a dicembre
            if when - sent > timedelta(days=120):
                continue  # data passata: si parla d'altro
        if when.date() >= sent.date():
            out.append((pos, when))
    return out
