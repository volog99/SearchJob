"""Privacy: il log dell'invio email non contiene la risposta SMTP (può riportare il destinatario)."""

import logging

from searchjob import utils


class _FakeResponse:
    status_code = 250

    def __repr__(self) -> str:
        return "<SMTPResponse to=destinatario@example.com status=250>"


class _FakeMessage:
    def __init__(self, **_: object) -> None:
        pass

    def send(self, **_: object) -> _FakeResponse:
        return _FakeResponse()


def test_send_email_non_scrive_la_risposta_smtp_nel_log(monkeypatch, caplog):
    monkeypatch.setattr(utils.settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(utils.settings, "EMAILS_FROM_EMAIL", "mittente@example.com")
    monkeypatch.setattr(utils.emails.message, "Message", _FakeMessage)

    with caplog.at_level(logging.INFO, logger=utils.logger.name):
        utils.send_email(email_to="destinatario@example.com", subject="Oggetto")

    assert "destinatario@example.com" not in caplog.text
    assert "SMTPResponse" not in caplog.text
    assert "250" in caplog.text  # resta l'esito, utile per capire se l'invio è riuscito

