"""Verifica completa di un account email: invio (SMTP) e lettura delle risposte (IMAP), con messaggi in italiano.

Gmail non accetta la password normale: servono la verifica in due passaggi e una «password per le app» di 16
lettere, che Google mostra con gli spazi («abcd efgh ijkl mnop»): qui si tolgono. La password non compare mai nei
messaggi."""

import smtplib
import socket
import ssl
from dataclasses import dataclass
from typing import Any

from imap_tools.errors import MailboxLoginError

from searchjob.applications import mailer
from searchjob.mail import imap

GMAIL_STEPS = ("Gmail vuole una password per le app, non la password normale: 1) attiva la verifica in due "
               "passaggi su myaccount.google.com/security; 2) crea la password su "
               "myaccount.google.com/apppasswords; 3) incollala qui (16 lettere, gli spazi non contano).")
GMAIL_IMAP_OFF = ("Gmail accetta la password ma la lettura è spenta: attiva IMAP in Gmail, Impostazioni → Vedi tutte "
                  "le impostazioni → Inoltro e POP/IMAP → Attiva IMAP, poi verifica di nuovo.")
NETWORK = "Connessione non riuscita: controlla Internet e riprova (il server non ha risposto)."
TLS = "Connessione sicura non riuscita: controlla server, porta e tipo di sicurezza nelle impostazioni manuali."


@dataclass
class MailCheck:
    ok: bool
    smtp_ok: bool
    imap_ok: bool
    message: str


def _is_google(host: str) -> bool:
    return any(h in (host or "").lower() for h in ("gmail", "googlemail", "google"))


def clean_password(password: str, host: str) -> str:
    """Bordi sempre puliti; per Google anche gli spazi interni (password per le app)."""
    password = (password or "").strip()
    return password.replace(" ", "") if _is_google(host) else password


def _explain(exc: BaseException, host: str, stage: str) -> str:
    text = str(exc).lower()
    if isinstance(exc, (socket.timeout, TimeoutError, ConnectionError, socket.gaierror)):
        return NETWORK
    if isinstance(exc, ssl.SSLError):
        return TLS
    if _is_google(host):
        if stage == "imap" and ("imap access is disabled" in text or "web browser" in text or "[alert]" in text):
            return GMAIL_IMAP_OFF
        if isinstance(exc, (smtplib.SMTPAuthenticationError, MailboxLoginError)) or "password" in text:
            return GMAIL_STEPS
    if isinstance(exc, (smtplib.SMTPAuthenticationError, MailboxLoginError)):
        return (f"Il server {host} ha rifiutato l'accesso: controlla indirizzo e password (molti servizi chiedono una "
                f"password per le app) e che l'accesso {'IMAP' if stage == 'imap' else 'SMTP'} sia attivo.")
    if isinstance(exc, OSError):
        return NETWORK
    return f"Il server {host} ha risposto con un errore: riprova più tardi."


def check_account(account: Any, password: str) -> MailCheck:
    """Prima l'invio, poi la lettura: dice quale dei due non va."""
    password = clean_password(password, account.smtp_host)
    try:
        mailer.check_login(account, password)
    except Exception as exc:  # noqa: BLE001 - ogni rifiuto diventa un messaggio comprensibile
        return MailCheck(False, False, False, "Invio non riuscito. " + _explain(exc, account.smtp_host, "smtp"))
    host = imap.imap_host(account)
    try:
        imap.check_login(account, password)
    except Exception as exc:  # noqa: BLE001 - come sopra
        return MailCheck(False, True, False, "L'invio funziona, la lettura delle risposte no. "
                         + _explain(exc, host, "imap"))
    return MailCheck(True, True, True, "Funziona: SearchJob può inviare le candidature e leggere le risposte.")
