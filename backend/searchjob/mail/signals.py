"""Riconoscimento locale di rimbalzi e richieste «non contattare» nelle risposte (usato da outreach e rubrica)."""

import re

BOUNCE_FROM = re.compile(r"mailer-daemon|postmaster|mail delivery", re.I)
BOUNCE_SUBJECT = re.compile(r"undeliver|delivery status|mail delivery failed|non recapitat|returned mail|"
                            r"impossibile recapitare|failure notice", re.I)
STOP = re.compile(r"non\s+(?:ci\s+|mi\s+)?contatt|non\s+(?:ci\s+)?scriv|cancell\w*\s+(?:i\s+(?:nostri|miei)\s+dati|"
                  r"dalla\s+lista)|rimuov\w*\s+(?:il\s+nostro|dalla)|non\s+siamo\s+interessati\s+a\s+"
                  r"ricevere", re.I)
QUOTE = re.compile(r"^\s*>|^-{2,}\s*(?:messaggio originale|original message)|^(?:il|on)\b.{0,200}"
                   r"(?:ha scritto|wrote)\s*:", re.I | re.M)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def unquoted(text: str) -> str:
    """Solo la parte nuova della risposta: niente citazione del messaggio inviato."""
    found = QUOTE.search(text)
    return text[:found.start()] if found else text


def is_bounce(sender: str, subject: str | None) -> bool:
    return bool(BOUNCE_FROM.search(sender or "") or BOUNCE_SUBJECT.search(subject or ""))


def asks_not_to_contact(subject: str | None, text: str | None, html: str | None) -> bool:
    body = text or re.sub(r"<[^>]+>", " ", html or "")
    return bool(STOP.search(f"{subject or ''}\n{unquoted(body)}"))
