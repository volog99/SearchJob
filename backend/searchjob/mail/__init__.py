from typing import Any


def asks_not_to_contact(subject: str | None, text: str | None, html: str | None) -> bool:
    from searchjob.mail import signals

    return signals.asks_not_to_contact(subject, text, html)


def read_replies(session: Any, profile: Any) -> int:
    """Legge ora le risposte delle aziende (import ritardato: la posta usa le candidature)."""
    from searchjob.mail import replies

    return replies.process_replies(session, profile)
