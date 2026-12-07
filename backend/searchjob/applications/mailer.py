"""Invio email via SMTP (password per app nella cassaforte)."""

import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Any, Protocol

from searchjob.applications.models import MailAccount


@dataclass
class Attachment:
    filename: str
    data: bytes
    mime: str = "application/pdf"


class Mailer(Protocol):
    def send(self, account: MailAccount, password: str, to: str, subject: str, body: str,
             attachments: list[Attachment]) -> None: ...


SEND_TIMEOUT = 30  # secondi per ogni risposta del server


class DeliveryUncertain(Exception):  # noqa: N818 - nome di dominio, come `VaultLocked`
    """Connessione persa o scaduta dopo il comando DATA (spec dell'invio §4.6): l'email potrebbe essere partita.
    Chi la riceve tiene il segno `invio_in_corso` e non ritenta da solo."""

    def __init__(self) -> None:
        super().__init__("Il server di posta non ha confermato l'invio: l'email potrebbe essere partita")


class _Smtp(smtplib.SMTP):
    """Segna l'inizio del DATA: da lì un errore di rete non dice più se il server ha accettato l'email."""
    data_started = False

    def data(self, msg: Any) -> tuple[int, bytes]:
        self.data_started = True
        return super().data(msg)


class _SmtpSsl(_Smtp, smtplib.SMTP_SSL):
    pass


class SmtpMailer:
    def send(self, account: MailAccount, password: str, to: str, subject: str, body: str,
             attachments: list[Attachment]) -> None:
        """Un rifiuto del server (codice di errore, anche dopo il testo) solleva l'errore SMTP: non è partita. Un
        timeout o una connessione persa dopo il DATA sollevano `DeliveryUncertain`. Dopo il 250 è partita: gli errori
        del congedo (QUIT) non contano."""
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = account.address, to, subject
        msg.set_content(body)
        for a in attachments:
            maintype, subtype = a.mime.split("/", 1)
            msg.add_attachment(a.data, maintype=maintype, subtype=subtype, filename=a.filename)
        server = _connect(account, timeout=SEND_TIMEOUT)
        try:
            server.login(account.username or account.address, password)
            try:
                server.send_message(msg)
            except smtplib.SMTPResponseException:
                raise  # il server ha risposto con un rifiuto: l'email non è partita
            except (OSError, smtplib.SMTPException) as exc:
                if isinstance(server, _Smtp) and server.data_started:
                    raise DeliveryUncertain from exc
                raise
        finally:
            _close(server)


def _close(server: smtplib.SMTP) -> None:
    try:
        server.quit()
    except (OSError, smtplib.SMTPException):
        server.close()


def _connect(account: MailAccount, timeout: int) -> smtplib.SMTP:
    context = ssl.create_default_context()
    if account.security == "ssl":
        return _SmtpSsl(account.smtp_host, account.smtp_port, context=context, timeout=timeout)
    server = _Smtp(account.smtp_host, account.smtp_port, timeout=timeout)
    if account.security == "starttls":
        server.starttls(context=context)
    return server


def check_login(account: MailAccount, password: str) -> None:
    """Accesso al server di invio senza mandare nulla («Verifica» dei connettori email). Errore → eccezione."""
    with _connect(account, timeout=15) as server:
        server.login(account.username or account.address, password)


mailer: Mailer = SmtpMailer()
