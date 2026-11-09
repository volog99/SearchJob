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
    message_id: str = ""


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
    message_id = _safe(lambda: (msg.headers.get("message-id") or ("",))[0], "") or ""
    return AlertMessage(sender=_safe(lambda: msg.from_, "") or "", subject=_safe(lambda: msg.subject, "") or "",
                        html=_safe(lambda: msg.html, "") or "", text=_safe(lambda: msg.text, "") or "", date=when,
                        message_id=message_id.strip())


def alert_from_bytes(raw: bytes) -> AlertMessage:
    return to_alert(MailMessage.from_bytes(raw))


TIMEOUT = 30
_KNOWN_IMAP = {"smtp.office365.com": "outlook.office365.com", "smtp-mail.outlook.com": "outlook.office365.com"}


def imap_host(account: Any) -> str:
    """Server IMAP indicato, altrimenti ricavato da quello SMTP (smtp.x → imap.x, Outlook a parte)."""
    smtp = (account.smtp_host or "").lower()
    return account.imap_host or _KNOWN_IMAP.get(smtp) or smtp.replace("smtp.", "imap.", 1)


def fetch_messages(account: Any, password: str, folder: str, since: date) -> list[AlertMessage]:
    """Dai messaggi più recenti, con un tempo massimo: un server bloccato non ferma il worker."""
    with MailBox(imap_host(account), account.imap_port, timeout=TIMEOUT).login(
            account.username or account.address, password, initial_folder=None) as box:
        box.folder.set(folder, readonly=True)
        return [to_alert(m) for m in box.fetch(AND(date_gte=since), mark_seen=False, bulk=True,
                                               limit=MAX_MESSAGES, reverse=True)]


fetch_alert_messages = fetch_messages  # nome storico usato dagli avvisi dei portali
