"""Date in parole per Ctrl K (F48): «ieri», «3 giorni fa», «3 dicembre», «novembre», «questa settimana»,
«venerdì». Solo parole intere (mai «maggio» dentro «Maggiore»); il resto della frase resta alla ricerca normale."""

import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta

from searchjob.quicksearch.text import fold

MONTHS = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre",
          "novembre", "dicembre"]
WEEKDAYS = ["lunedi", "martedi", "mercoledi", "giovedi", "venerdi", "sabato", "domenica"]


@dataclass(frozen=True)
class DateQuery:
    start: date
    end: date
    label: str  # come l'ha scritta l'utente, per il titolo del gruppo
    rest: str  # le altre parole della frase


def _cut(text: str, pattern: str) -> tuple[re.Match[str], str] | None:
    m = re.search(rf"(?<![\w']){pattern}(?![\w])", text)
    if not m:
        return None
    return m, (text[:m.start()] + " " + text[m.end():]).strip()


def _week(today: date, back: int) -> tuple[date, date]:
    monday = today - timedelta(days=today.weekday()) - timedelta(weeks=back)
    return monday, monday + timedelta(days=6)


def _month(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def _day(today: date, day: int, month: int) -> date | None:
    for year in (today.year, today.year - 1):
        try:
            found = date(year, month, day)
        except ValueError:  # 29 febbraio in un anno non bisestile: si prova l'anno prima
            continue
        if found <= today:
            return found
    return None


def parse(query: str, today: date) -> DateQuery | None:
    text = fold(query)
    if not text:
        return None
    one = {"oggi": 0, "ieri": 1, "altro ieri": 2, "altroieri": 2, "l'altro ieri": 2}
    for word, back in sorted(one.items(), key=lambda kv: -len(kv[0])):
        if cut := _cut(text, re.escape(word)):
            day = today - timedelta(days=back)
            return DateQuery(day, day, word, cut[1])
    if cut := _cut(text, r"(\d{1,3}) giorn[oi] fa"):
        day = today - timedelta(days=int(cut[0].group(1)))
        return DateQuery(day, day, cut[0].group(0), cut[1])
    for words, back in (("questa settimana", 0), ("settimana scorsa", 1)):
        if cut := _cut(text, words):
            return DateQuery(*_week(today, back), words, cut[1])
    for words, back in (("questo mese", 0), ("mese scorso", 1)):
        if cut := _cut(text, words):
            year, month = (today.year, today.month - back) if today.month - back > 0 else (today.year - 1, 12)
            return DateQuery(*_month(year, month), words, cut[1])
    names = "|".join(MONTHS)
    if cut := _cut(text, rf"(\d{{1,2}}) ({names})"):
        found = _day(today, int(cut[0].group(1)), MONTHS.index(cut[0].group(2)) + 1)
        return DateQuery(found, found, cut[0].group(0), cut[1]) if found else None
    if cut := _cut(text, rf"({names})"):
        month = MONTHS.index(cut[0].group(1)) + 1
        year = today.year if month <= today.month else today.year - 1
        return DateQuery(*_month(year, month), cut[0].group(0), cut[1])
    if cut := _cut(text, "(" + "|".join(WEEKDAYS) + ")"):
        wanted = WEEKDAYS.index(cut[0].group(1))
        back = (today.weekday() - wanted) % 7 or 7  # l'ultimo già passato: oggi non conta
        day = today - timedelta(days=back)
        return DateQuery(day, day, cut[0].group(0), cut[1])
    return None
