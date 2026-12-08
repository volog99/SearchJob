"""Email «incerta» (spec dell'invio automatico §4.6, «Email»): un rifiuto del server prima o dopo il DATA torna
indietro come oggi; un timeout o una connessione persa dopo il DATA tengono il segno `invio_in_corso` e la candidatura
passa al capo con «potrebbe essere già partita», mai un secondo invio da soli.

Il server SMTP è finto (un socket locale che recita il protocollo): nessun invio reale."""

import smtplib
import socket
import threading

import pytest
from sqlmodel import select

from searchjob.applications import mailer as mailer_mod
from searchjob.applications import quick_apply as qa
from searchjob.applications.models import ApplicationEvent, MailAccount
from searchjob.applications.send import send_preview
from tests.applications import test_quick_apply as _quick
from tests.fakes.fake_mailer import FakeMailer

env = _quick.env
_account = _quick._account


def _fake_server(mode: str) -> tuple[int, threading.Thread]:
    """Server SMTP finto per una sola connessione. `mode`: ok, rcpt (destinatario rifiutato), data (DATA
    rifiutato), rejected (messaggio rifiutato dopo il testo), drop (connessione chiusa dopo il testo), silent
    (nessuna risposta dopo il testo), quit (nessuna risposta al QUIT dopo il 250), quit_err (QUIT rifiutato)."""
    listener = socket.create_server(("127.0.0.1", 0))
    port = listener.getsockname()[1]

    def run() -> None:
        conn, _ = listener.accept()
        stream = conn.makefile("rb")

        def say(line: str) -> None:
            conn.sendall(line.encode() + b"\r\n")

        try:
            say("220 finto")
            for raw in stream:
                cmd = raw.decode(errors="replace").strip().upper()
                if cmd.startswith(("EHLO", "HELO")):
                    conn.sendall(b"250-finto\r\n250 AUTH PLAIN LOGIN\r\n")
                elif cmd.startswith("AUTH"):
                    say("235 ok")
                elif cmd.startswith("RCPT"):
                    say("550 sconosciuto" if mode == "rcpt" else "250 ok")
                elif cmd == "DATA":
                    if mode == "data":
                        say("554 non ora")
                        continue
                    say("354 avanti")
                    for line in stream:
                        if line == b".\r\n":
                            break
                    if mode == "drop":
                        return
                    if mode == "silent":
                        stream.readline()  # aspetta che il client chiuda per il timeout
                        return
                    say("554 rifiutata" if mode == "rejected" else "250 accettata")
                elif cmd == "QUIT":
                    if mode == "quit":
                        stream.readline()
                        return
                    say("421 chiudo" if mode == "quit_err" else "221 ciao")
                    return
                else:
                    say("250 ok")
        finally:
            conn.close()
            listener.close()

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return port, thread


def _send(mode: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mailer_mod, "SEND_TIMEOUT", 1)
    port, thread = _fake_server(mode)
    account = MailAccount(address="marco@mail.it", smtp_host="127.0.0.1", smtp_port=port, security="none")
    try:
        mailer_mod.SmtpMailer().send(account, "app-password", "hr@azienda.it", "Candidatura", "Testo", [])
    finally:
        thread.join(timeout=5)


@pytest.mark.parametrize("mode", ["drop", "silent"])
def test_lost_after_data_is_uncertain(mode: str, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(mailer_mod.DeliveryUncertain):
        _send(mode, monkeypatch)


@pytest.mark.parametrize(("mode", "error"), [("rcpt", smtplib.SMTPRecipientsRefused),
                                             ("data", smtplib.SMTPDataError),
                                             ("rejected", smtplib.SMTPDataError)])
def test_refused_by_the_server_is_not_sent(mode: str, error: type[Exception], monkeypatch: pytest.MonkeyPatch) -> None:
    """Il server ha risposto con un rifiuto: l'email non è partita, si può riprovare (non è «incerto»)."""
    with pytest.raises(error):
        _send(mode, monkeypatch)


@pytest.mark.parametrize("mode", ["ok", "quit", "quit_err"])
def test_accepted_is_sent_even_if_the_goodbye_is_lost(mode: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Dopo il 250 l'email è partita: un QUIT senza risposta non la fa sembrare fallita (prima: secondo invio)."""
    _send(mode, monkeypatch)


def _markers(db, app) -> int:  # type: ignore[no-untyped-def]
    return len(db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id,
                                                      ApplicationEvent.kind == "invio_in_corso")).all())


def test_uncertain_send_keeps_the_marker_and_never_sends_twice(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    db, profile = env["db"], env["profile"]
    _account(db, profile.owner_id)
    app = qa.quick_apply(db, profile, env["job"].id)
    shown = _quick.preview.latest(db, app)
    assert shown is not None
    monkeypatch.setattr(qa.mailer_mod, "mailer", FakeMailer(fail=mailer_mod.DeliveryUncertain()))
    stopped = send_preview(db, profile, app, shown.id, user_email="u")
    assert stopped.status == "serve_intervento" and stopped.reason == qa.MAYBE_SENT and stopped.sent_at is None
    assert _markers(db, stopped) == 1  # il segno resta: è la chiave di idempotenza
    monkeypatch.setattr(qa.mailer_mod, "mailer", env["mail"])
    again = qa.quick_apply(db, profile, env["job"].id)  # un nuovo clic chiede la conferma esplicita
    assert again.status == "serve_intervento" and again.reason == qa.MAYBE_SENT and env["mail"].sent == []


def test_uncertain_send_still_says_who_sent_it(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Email forse partita: «Andamento» sa chi l'ha fatta partire, anche se l'esito lo decide il capo."""
    db, profile = env["db"], env["profile"]
    _account(db, profile.owner_id)
    app = qa.quick_apply(db, profile, env["job"].id)
    shown = _quick.preview.latest(db, app)
    assert shown is not None
    monkeypatch.setattr(qa.mailer_mod, "mailer", FakeMailer(fail=mailer_mod.DeliveryUncertain()))
    stopped = send_preview(db, profile, app, shown.id, user_email="u")
    db.refresh(stopped)
    assert stopped.stop_code == "esito_incerto" and stopped.sent_by == "capo"


def test_refused_send_drops_the_marker_and_goes_back_to_the_preview(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    db, profile = env["db"], env["profile"]
    _account(db, profile.owner_id)
    app = qa.quick_apply(db, profile, env["job"].id)
    shown = _quick.preview.latest(db, app)
    assert shown is not None
    monkeypatch.setattr(qa.mailer_mod, "mailer", FakeMailer(fail=smtplib.SMTPDataError(554, b"rifiutata")))
    back = send_preview(db, profile, app, shown.id, user_email="u")
    assert back.status == "anteprima" and _markers(db, back) == 0
