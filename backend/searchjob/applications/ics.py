"""Evento calendario del colloquio (RFC 5545) scritto a mano: nessuna dipendenza."""

import uuid
from datetime import UTC, datetime, timedelta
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


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", r"\;").replace(",", "\\,").replace("\r\n", "\n").replace("\n", "\\n")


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


def interview_ics(app_id: uuid.UUID, title: str, start: datetime, minutes: int = 60,
                  location: str | None = None, description: str | None = None) -> str:
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//SearchJob//Colloqui//IT", "CALSCALE:GREGORIAN",
             *_VTIMEZONE, "BEGIN:VEVENT", f"UID:{app_id}@searchjob",
             f"DTSTAMP:{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}",
             f"DTSTART;TZID=Europe/Rome:{_local(start)}",
             f"DTEND;TZID=Europe/Rome:{_local(start + timedelta(minutes=minutes))}",
             f"SUMMARY:{_escape(title)}"]
    if location:
        lines.append(f"LOCATION:{_escape(location)}")
    if description:
        lines.append(f"DESCRIPTION:{_escape(description)}")
    lines += ["END:VEVENT", "END:VCALENDAR"]
    return "".join(f"{part}\r\n" for line in lines for part in _fold(line))
