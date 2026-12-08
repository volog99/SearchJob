"""Calendario RFC 5545 scritto a mano, senza dipendenze: il .ics del colloquio e il feed in abbonamento."""

import re
import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

ROME = ZoneInfo("Europe/Rome")
_VTIMEZONE = [
    "BEGIN:VTIMEZONE", "TZID:Europe/Rome",
    "BEGIN:DAYLIGHT", "TZOFFSETFROM:+0100", "TZOFFSETTO:+0200", "TZNAME:CEST", "DTSTART:19700329T020000",
    "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU", "END:DAYLIGHT",
    "BEGIN:STANDARD", "TZOFFSETFROM:+0200", "TZOFFSETTO:+0100", "TZNAME:CET", "DTSTART:19701025T030000",
    "RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU", "END:STANDARD",
    "END:VTIMEZONE",
]


_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")  # controlli vietati da RFC 5545 (TAB e a capo restano)


def _escape(text: str) -> str:
    """Testo di una proprietà: un \\r da solo diventa un a capo (mai una riga nuova nel file), gli altri caratteri di
    controllo spariscono, poi le sequenze di RFC 5545."""
    text = _CONTROL.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))
    return text.replace("\\", "\\\\").replace(";", r"\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> list[str]:
    """Righe di al massimo 75 ottetti; le continuazioni iniziano con uno spazio (senza spezzare l'UTF-8)."""
    out, current, limit = [], "", 75
    for ch in line:
        if len((current + ch).encode()) > limit:
            out.append(current)
            current, limit = " " + ch, 75
        else:
            current += ch
    return [*out, current]


def _local(value: datetime) -> str:
    value = value if value.tzinfo else value.replace(tzinfo=UTC)
    return value.astimezone(ROME).strftime("%Y%m%dT%H%M%S")


def _stamp() -> str:
    return f"DTSTAMP:{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}"


def _details(title: str, location: str | None, description: str | None, url: str | None) -> list[str]:
    lines = [f"SUMMARY:{_escape(title)}"]
    if location:
        lines.append(f"LOCATION:{_escape(location)}")
    if description:
        lines.append(f"DESCRIPTION:{_escape(description)}")
    if url:
        lines.append(f"URL:{_CONTROL.sub('', url).replace(chr(10), '')}")
    return lines


def timed_event(uid: str, title: str, start: datetime, minutes: int = 60, location: str | None = None,
                description: str | None = None, url: str | None = None) -> list[str]:
    """Un evento con l'ora (colloquio), nell'ora di Roma."""
    return ["BEGIN:VEVENT", f"UID:{uid}", _stamp(), f"DTSTART;TZID=Europe/Rome:{_local(start)}",
            f"DTEND;TZID=Europe/Rome:{_local(start + timedelta(minutes=minutes))}",
            *_details(title, location, description, url), "END:VEVENT"]


def day_event(uid: str, title: str, day: date, location: str | None = None, description: str | None = None,
              url: str | None = None) -> list[str]:
    """Un evento di tutto il giorno (scadenza, sollecito): la fine è il giorno dopo, esclusa (RFC 5545)."""
    return ["BEGIN:VEVENT", f"UID:{uid}", _stamp(), f"DTSTART;VALUE=DATE:{day.strftime('%Y%m%d')}",
            f"DTEND;VALUE=DATE:{(day + timedelta(days=1)).strftime('%Y%m%d')}",
            *_details(title, location, description, url), "END:VEVENT"]


def calendar(events: list[list[str]], prodid: str = "-//SearchJob//Colloqui//IT", extra: tuple[str, ...] = ()) -> str:
    """Il file completo: righe piegate a 75 ottetti, fine riga CRLF."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:{prodid}", "CALSCALE:GREGORIAN", *extra, *_VTIMEZONE,
             *(line for event in events for line in event), "END:VCALENDAR"]
    return "".join(f"{part}\r\n" for line in lines for part in _fold(line))


def interview_uid(app_id: uuid.UUID) -> str:
    """Lo stesso UID nel .ics scaricato e nel feed: il calendario aggiorna l'evento invece di duplicarlo."""
    return f"{app_id}@searchjob"


def interview_ics(app_id: uuid.UUID, title: str, start: datetime, minutes: int = 60,
                  location: str | None = None, description: str | None = None) -> str:
    return calendar([timed_event(interview_uid(app_id), title, start, minutes, location, description)])
