"""Ora italiana per i conteggi «del mese» (regola 57): il mese inizia a mezzanotte di Roma, non in UTC."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

ROME = ZoneInfo("Europe/Rome")


def month_start(now: datetime | None = None) -> datetime:
    """Inizio del mese corrente a Roma, espresso in UTC (per confrontarlo con le date salvate)."""
    local = (now or datetime.now(UTC)).astimezone(ROME)
    return local.replace(day=1, hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)


def month_key(now: datetime | None = None) -> str:
    """Mese corrente a Roma come «AAAA-MM»."""
    return (now or datetime.now(UTC)).astimezone(ROME).strftime("%Y-%m")


def today_rome(now: datetime | None = None) -> date:
    """Data di oggi in Italia (regola 57): alle 23:30 UTC in Italia è già domani."""
    return (now or datetime.now(UTC)).astimezone(ROME).date()


def day_start(now: datetime | None = None) -> datetime:
    """Mezzanotte di oggi a Roma, espressa in UTC (per «oggi» nelle query sulle date salvate)."""
    local = (now or datetime.now(UTC)).astimezone(ROME)
    return local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)


def local_date(value: datetime) -> date:
    """Giorno a Roma di un istante salvato (senza fuso = UTC, come le date di SQLite)."""
    return (value if value.tzinfo else value.replace(tzinfo=UTC)).astimezone(ROME).date()
