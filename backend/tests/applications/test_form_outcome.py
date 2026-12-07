"""Esito di un invio (spec dell'invio automatico §4.6): verdetto a tre segnali, segnale di pagina e filtro della
richiesta d'invio, senza browser (le pagine finte vere sono in `test_form_outcome_browser.py`)."""

from dataclasses import dataclass, field
from typing import Any

import pytest

from searchjob.applications.forms import outcome
from searchjob.applications.forms.outcome import (
    Evidence,
    RequestWatch,
    page_signal,
    url_model,
    verdict,
)


@pytest.mark.parametrize(("page", "sent", "email", "expected"), [
    (True, True, None, "confermata"),
    (True, True, False, "confermata"),  # pagina e richiesta bastano anche senza email
    (False, False, True, "confermata"),  # l'email dell'azienda da sola basta
    (True, False, True, "confermata"),
    (True, False, None, "in_attesa"),  # un solo segnale: si aspetta l'email
    (False, True, None, "in_attesa"),
    (True, False, False, "incerto"),  # un solo segnale e nessuna email in 30 minuti
    (False, True, False, "incerto"),
    (False, False, None, "incerto"),  # mai «confermata» dal solo clic
    (False, False, False, "incerto"),
])
def test_verdict_needs_two_signals_or_the_email(page: bool, sent: bool, email: bool | None, expected: str) -> None:
    assert verdict(Evidence(page=page, request=sent, email=email)) == expected


def test_page_signal_counts_only_new_confirmation_text() -> None:
    form = "Candidati\nNome\nInvia"
    assert page_signal(form, form + "\nGrazie! La tua candidatura è stata inviata.", "https://x.it/a", "https://x.it/a")
    # «Grazie» c'era già prima del clic (piè di pagina): non è una conferma
    old = form + "\nGrazie per l'interesse verso la nostra azienda"
    assert not page_signal(old, old, "https://x.it/a", "https://x.it/a")


@pytest.mark.parametrize("after", ["https://ditta.it/lavora/thank-you", "https://ditta.it/apply?status=success",
                                   "https://ditta.it/candidatura/grazie", "https://ditta.it/apply/confirmation"])
def test_page_signal_from_a_confirmation_url(after: str) -> None:
    assert page_signal("Modulo", "Modulo", "https://ditta.it/lavora/apply", after)


def test_page_signal_ignores_a_confirmation_word_already_in_the_url() -> None:
    """Falso positivo: l'annuncio «Customer Success Manager» ha «success» nell'indirizzo già prima del clic."""
    before = "https://ditta.it/lavora/customer-success-manager/apply"
    assert not page_signal("Modulo", "Modulo", before, before)
    assert not page_signal("Modulo", "Modulo", before, before + "/passo-2")


def test_url_model_drops_query_and_ids() -> None:
    model = url_model("https://ats.example.com/jobs/48213/apply/3f2a9c1e-1b2c-4d5e-8f90-a1b2c3d4e5f6?email=x@y.it#t")
    assert model == "https://ats.example.com/jobs/*/apply/*"
    assert url_model("") == ""


@dataclass
class _Req:
    url: str
    method: str = "POST"
    resource_type: str = "fetch"


@dataclass
class _Resp:
    url: str
    status: int = 200
    method: str = "POST"
    resource_type: str = "fetch"
    body: Any = None
    headers: dict[str, str] = field(default_factory=dict)

    @property
    def request(self) -> _Req:
        return _Req(self.url, self.method, self.resource_type)

    def json(self) -> Any:
        if isinstance(self.body, Exception):
            raise self.body
        return self.body


class _Page:
    def __init__(self) -> None:
        self.handlers: dict[str, Any] = {}

    def on(self, event: str, handler: Any) -> None:
        self.handlers[event] = handler

    def remove_listener(self, event: str, handler: Any) -> None:
        assert self.handlers.pop(event) == handler  # metodo legato: uguale, non lo stesso oggetto


class _Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


FORM = "https://lavora.ditta-finta.it/candidati"


def _watch(*responses: _Resp, clock: _Clock | None = None, form_url: str = FORM) -> RequestWatch:
    page = _Page()
    with RequestWatch(page, form_url, clock=clock or _Clock()) as watch:
        for r in responses:
            page.handlers["response"](r)
    assert not page.handlers  # l'ascolto finisce con il blocco
    return watch


def test_request_signal_from_a_same_site_post() -> None:
    watch = _watch(_Resp("https://api.ditta-finta.it/v1/candidature/91", 201, headers={"content-type": "json"},
                         body={"id": 91}))
    assert watch.signal and watch.found is not None
    assert watch.found.url_model == "https://api.ditta-finta.it/v1/candidature/*" and watch.found.status == 201


@pytest.mark.parametrize("response", [
    _Resp("https://lavora.ditta-finta.it/api/apply", 422),  # errore di validazione
    _Resp("https://lavora.ditta-finta.it/api/apply", 500),
    _Resp("https://lavora.ditta-finta.it/graphql", 200, headers={"content-type": "application/json"},
          body={"data": None, "errors": [{"message": "Campo obbligatorio"}]}),  # GraphQL: 200 con `errors`
    _Resp("https://lavora.ditta-finta.it/api/apply", 200, headers={"content-type": "application/json"},
          body=ValueError("JSON rotto")),
])
def test_a_failed_first_request_is_no_signal(response: _Resp) -> None:
    assert not _watch(response, _Resp("https://lavora.ditta-finta.it/api/apply", 200)).signal  # conta la prima


@pytest.mark.parametrize("noise", [
    _Resp("https://www.google-analytics.com/g/collect", 204),  # altro sito
    _Resp("https://lavora.ditta-finta.it/analytics/collect", 204),  # analytics dello stesso sito
    _Resp("https://lavora.ditta-finta.it/api/track", 200),
    _Resp("https://lavora.ditta-finta.it/api/apply", 200, resource_type="ping"),  # sendBeacon
    _Resp("https://lavora.ditta-finta.it/api/apply", 200, method="GET"),
    _Resp("https://ditta-finta.it.truffa.com/api/apply", 200),  # solo il nome somiglia
])
def test_noise_does_not_count_and_does_not_hide_the_real_request(noise: _Resp) -> None:
    assert not _watch(noise).signal
    watch = _watch(noise, _Resp("https://lavora.ditta-finta.it/api/apply", 302))
    assert watch.signal and watch.found is not None and watch.found.status == 302


def test_request_to_the_ats_of_an_embedded_form_counts() -> None:
    assert _watch(_Resp("https://boards-api.greenhouse.io/v1/boards/ditta/jobs/7/applications", 200, method="PUT"),
                  ).signal


def test_a_request_after_15_seconds_does_not_count() -> None:
    clock = _Clock()
    page = _Page()
    with RequestWatch(page, FORM, clock=clock) as watch:
        clock.now += outcome.REQUEST_WINDOW_S + 0.1
        page.handlers["response"](_Resp("https://lavora.ditta-finta.it/api/apply", 200))
    assert not watch.signal and watch.found is None


def test_empty_form_url_counts_only_ats_requests() -> None:
    assert not _watch(_Resp("https://lavora.ditta-finta.it/api/apply"), form_url="").signal
    assert _watch(_Resp("https://jobs.lever.co/ditta/1/apply"), form_url="").signal
