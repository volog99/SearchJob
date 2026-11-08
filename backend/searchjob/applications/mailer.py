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
        context = ssl.create_default_context()
        if account.security == "ssl":
            server: smtplib.SMTP = smtplib.SMTP_SSL(account.smtp_host, account.smtp_port, context=context, timeout=30)
        else:
            server = smtplib.SMTP(account.smtp_host, account.smtp_port, timeout=30)
            if account.security == "starttls":
                server.starttls(context=context)
        with server:
            server.login(account.username or account.address, password)
            server.send_message(msg)


mailer: Mailer = SmtpMailer()
