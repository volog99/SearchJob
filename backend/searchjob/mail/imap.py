"""Lettura IMAP in sola lettura: solo la cartella indicata, nessun messaggio segnato come letto."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from imap_tools import AND, MailBox, MailMessage
from imap_tools.errors import MailboxLoginError

from searchjob.catalog.email import imap_for_smtp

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


def imap_host(account: Any) -> str:
    """Server IMAP indicato, poi quello del gestore in catalogo, altrimenti smtp.x → imap.x."""
    smtp = (account.smtp_host or "").lower()
    return account.imap_host or imap_for_smtp(smtp) or smtp.replace("smtp.", "imap.", 1)


class ImapLoginRefused(Exception):
    """Il server ha rifiutato l'accesso: il messaggio (in italiano, senza segreti) dice cosa controllare."""


def login_error_message(host: str) -> str:
    """Consiglio specifico per il server quando l'accesso IMAP è rifiutato."""
    host = (host or "").lower()
    if "gmail" in host or "googlemail" in host:
        return ("Gmail ha rifiutato l'accesso IMAP: serve una password per le app (non la password normale, "
                "richiede la verifica in due passaggi) e IMAP attivo nelle impostazioni di Gmail "
                "(Impostazioni → Inoltro e POP/IMAP).")
    if any(name in host for name in ("outlook", "office365", "hotmail", "live.com")):
        return ("Outlook ha rifiutato l'accesso IMAP: controlla indirizzo e password; con la verifica in due "
                "passaggi serve una password per le app, e IMAP deve essere attivo nelle impostazioni di Outlook "
                "(Posta → Inoltro e IMAP).")
    return (f"Il server {host or 'IMAP'} ha rifiutato l'accesso: controlla nome utente e password (molti "
            "provider chiedono una password per le app) e che l'accesso IMAP sia attivo nella casella.")


def fetch_messages(account: Any, password: str, folder: str, since: date) -> list[AlertMessage]:
    """Dai messaggi più recenti, con un tempo massimo: un server bloccato non ferma il worker."""
    host = imap_host(account)
    try:
        box = MailBox(host, account.imap_port, timeout=TIMEOUT).login(
            account.username or account.address, password, initial_folder=None)
    except MailboxLoginError:
        raise ImapLoginRefused(login_error_message(host)) from None
    with box:
        box.folder.set(folder, readonly=True)
        return [to_alert(m) for m in box.fetch(AND(date_gte=since), mark_seen=False, bulk=True,
                                               limit=MAX_MESSAGES, reverse=True)]


fetch_alert_messages = fetch_messages  # nome storico usato dagli avvisi dei portali


def check_login(account: Any, password: str) -> None:
    """Solo accesso e uscita (la «Verifica» dell'account): MailboxLoginError se il server rifiuta."""
    box = MailBox(imap_host(account), account.imap_port, timeout=TIMEOUT).login(
        account.username or account.address, password, initial_folder=None)
    box.logout()
