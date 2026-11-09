"""Invio email via SMTP (password per app nella cassaforte)."""

import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol

from searchjob.applications.models import MailAccount


@dataclass
class Attachment:
    filename: str
    data: bytes
    mime: str = "application/pdf"


class Mailer(Protocol):
    def send(self, account: MailAccount, password: str, to: str, subject: str, body: str,
             attachments: list[Attachment]) -> None: ...


class SmtpMailer:
    def send(self, account: MailAccount, password: str, to: str, subject: str, body: str,
             attachments: list[Attachment]) -> None:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = account.address, to, subject
        msg.set_content(body)
        for a in attachments:
            maintype, subtype = a.mime.split("/", 1)
            msg.add_attachment(a.data, maintype=maintype, subtype=subtype, filename=a.filename)
        with _connect(account, timeout=30) as server:
            server.login(account.username or account.address, password)
            server.send_message(msg)


def _connect(account: MailAccount, timeout: int) -> smtplib.SMTP:
    context = ssl.create_default_context()
    if account.security == "ssl":
        return smtplib.SMTP_SSL(account.smtp_host, account.smtp_port, context=context, timeout=timeout)
    server = smtplib.SMTP(account.smtp_host, account.smtp_port, timeout=timeout)
    if account.security == "starttls":
        server.starttls(context=context)
    return server


def check_login(account: MailAccount, password: str) -> None:
    """Accesso al server di invio senza mandare nulla («Verifica» dei connettori email). Errore → eccezione."""
    with _connect(account, timeout=15) as server:
        server.login(account.username or account.address, password)


mailer: Mailer = SmtpMailer()
