"""Registro delle richieste di scrittura durante la riesecuzione (spec invio automatico §4.3, segnali per
`commits_on_advance=False`): risposte finte, nessun browser."""

from dataclasses import dataclass

import pytest

from searchjob.applications.forms import network

FORM = "https://boards.ats.example/ditta-finta/lavora"


@dataclass
class _Request:
    method: str
    url: str
    post_data_buffer: bytes | None = b"x=1"


@dataclass
class _Response:
    request: _Request
    status: int = 200


def _write(log: network.RequestLog, url: str, *, method: str = "POST", status: int = 200,
           body: bytes | None = b"x=1") -> None:
    log.seen(_Response(_Request(method, url, body), status))


def test_only_writes_with_a_body_to_the_form_site_count() -> None:
    log = network.RequestLog(FORM)
    log.mark(0)
    _write(log, "https://api.ats.example/salva", method="GET")  # lettura
    _write(log, "https://www.google-analytics.com/collect")  # altro sito
    _write(log, "https://ats.example/analytics/collect")  # analytics dello stesso sito
    _write(log, "https://ats.example/ping", body=None)  # nessun corpo
    _write(log, "https://ats.example/salva", status=422)  # rifiutata
    assert not log.committed(0)
    _write(log, "https://ats.example/candidature/123/bozza", method="PATCH", status=302)
    assert log.committed(0) and not log.committed(1)


def test_a_write_before_any_advance_belongs_to_no_step() -> None:
    log = network.RequestLog(FORM)
    _write(log, "https://ats.example/autosave")
    assert not log.committed(0)


def test_the_site_of_the_page_after_a_redirect_counts_too() -> None:
    log = network.RequestLog(FORM)
    log.mark(0, "https://jobs.altro-ats.example/passo-2")
    _write(log, "https://altro-ats.example/salva")
    assert log.committed(0)


def test_url_pattern_drops_query_and_ids() -> None:
    a = network.url_pattern("https://ats.example/api/jobs/4512/applications?token=abc&email=a@b.it")
    b = network.url_pattern("https://ats.example/api/jobs/98/applications")
    assert a == b == "ats.example/api/jobs/{n}/applications"
    assert "@" not in a and "token" not in a


def _log_with(final_url: str | None, *, early: str | None = None) -> network.RequestLog:
    log = network.RequestLog(FORM)
    log.mark(0)
    if early:
        _write(log, early)
    log.mark(1)
    if final_url:
        _write(log, final_url)
    return log


def test_quiet_steps_need_all_three_signals() -> None:
    sub = "https://ats.example/api/jobs/1/applications"
    pattern = network.url_pattern(sub)
    assert network.quiet_steps(_log_with(sub), 2, pattern, email_before_final=False) == [True, False]
    # 1. una scrittura dopo l'«Avanti»
    assert network.quiet_steps(_log_with(sub, early="https://ats.example/bozza"), 2, pattern,
                               email_before_final=False) == [False, False]
    # 2. l'email di conferma prima del clic finale
    assert network.quiet_steps(_log_with(sub), 2, pattern, email_before_final=True) == [False, False]
    # 3. la richiesta d'invio non vista al clic finale, o modello sconosciuto
    assert network.quiet_steps(_log_with(None), 2, pattern, email_before_final=False) == [False, False]
    assert network.quiet_steps(_log_with(sub), 2, None, email_before_final=False) == [False, False]


@pytest.mark.parametrize("n", [0, 1])
def test_quiet_steps_never_frees_the_last_step(n: int) -> None:
    assert network.quiet_steps(network.RequestLog(FORM), n, "x", email_before_final=False) == [False] * n


def test_submit_pattern_is_the_first_accepted_write_of_the_final_click() -> None:
    log = network.RequestLog(FORM)
    log.mark(1)
    _write(log, "https://ats.example/api/jobs/7/applications", status=500)
    _write(log, "https://ats.example/api/jobs/7/applications/9", status=201)
    assert log.submit_pattern(1) == "ats.example/api/jobs/{n}/applications/{n}"
    assert network.RequestLog(FORM).submit_pattern(1) is None
