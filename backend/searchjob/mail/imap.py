"""Lettura IMAP in sola lettura: solo la cartella indicata, nessun messaggio segnato come letto."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from imap_tools import AND, MailBox, MailMessage

MAX_MESSAGES = 200


@dataclass
class AlertMessage:
    sender: str
    subject: str
    html: str
    text: str
    date: datetime | None


def _safe(get: Any, default: Any) -> Any:
    try:
        return get()
    except (LookupError, ValueError, TypeError, UnicodeError):
        return default


def to_alert(msg: MailMessage) -> AlertMessage:
    """Converte un messaggio in AlertMessage; charset sconosciuti o date rotte non sollevano eccezioni."""
    when = _safe(lambda: msg.date, None)
    if when is not None and when.year < 1971:  # imap-tools usa 1900-01-01 per una data illeggibile
        when = None
    return AlertMessage(sender=_safe(lambda: msg.from_, "") or "", subject=_safe(lambda: msg.subject, "") or "",
                        html=_safe(lambda: msg.html, "") or "", text=_safe(lambda: msg.text, "") or "", date=when)


def alert_from_bytes(raw: bytes) -> AlertMessage:
    return to_alert(MailMessage.from_bytes(raw))


def fetch_alert_messages(account: Any, password: str, folder: str, since: date) -> list[AlertMessage]:
    host = account.imap_host or account.smtp_host.replace("smtp.", "imap.", 1)
    with MailBox(host, account.imap_port).login(account.username or account.address, password,
                                                 initial_folder=None) as box:
        box.folder.set(folder, readonly=True)
        return [to_alert(m) for m in box.fetch(AND(date_gte=since), mark_seen=False, bulk=True,
                                               limit=MAX_MESSAGES)]
