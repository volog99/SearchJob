"""Agente form contro un finto ATS servito in locale (nessun sito reale)."""

import functools
import http.server
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from searchjob.applications.forms.agent import fill_form
from searchjob.applications.forms.fields import FillPlan, FormField, classify
from searchjob.core.browser import launch_chromium

FORMS = Path(__file__).parents[1] / "fixtures" / "forms"
VALUES = {"nome": "Lucia", "cognome": "Verdi", "email": "candidature.finte@example.com", "telefono": "+393330000000"}


@pytest.fixture(scope="module")
def server() -> Iterator[str]:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(FORMS))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture(scope="module")
def browser() -> Iterator[Any]:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = launch_chromium(p)
        yield b
        b.close()


@pytest.fixture()
def cv(tmp_path: Path) -> dict[str, str]:
    path = tmp_path / "CV_Verdi.pdf"
    path.write_bytes(b"%PDF-1.4 finto")
    return {"cv": str(path)}


def builder(fields: list[FormField], answers: dict[str, str] | None = None) -> FillPlan:
    """Piano finto e deterministico (il vero è plan_fill): valori fissi per tipo di campo."""
    plan = FillPlan()
    for f in fields:
        kind = classify(f)
        if kind in ("sensibile", "identita"):
            plan.sensitive.append(f.label)
        elif kind == "cv" and f.kind == "file":
            plan.files[f.ref] = "cv"
        elif kind == "privacy_consenso":
            if f.required:
                plan.values[f.ref] = "true"
        elif kind in VALUES:
            plan.values[f.ref] = VALUES[kind]
        elif answers and f.label in answers:
            plan.values[f.ref] = answers[f.label]
        elif f.required:
            plan.human.append(f.label)
    return plan


def _run(browser: Any, url: str, files: dict[str, str], *, submit: bool = True, plan_builder: Any = builder,
         **kw: Any) -> Any:
    page = browser.new_page()
    try:
        page.goto(url)
        return fill_form(page, plan_builder, files=files, submit=submit, **kw), page
    finally:
        pass


def test_greenhouse_filled_and_submitted(browser: Any, server: str, cv: dict[str, str]) -> None:
    result, page = _run(browser, f"{server}/greenhouse.html", cv)
    assert result.status == "inviata", result.reason
    assert result.filled["First Name *"] == "Lucia" and result.filled["Email *"] == VALUES["email"]
    assert "Iscriviti alla newsletter" not in result.filled  # consenso facoltativo mai spuntato
    assert len(result.screenshots) >= 2 and all(s[:4] == b"\x89PNG" for s in result.screenshots)
    page.close()


def test_lever_ready_not_submitted_in_approval(browser: Any, server: str, cv: dict[str, str]) -> None:
    answers = {"Sei in possesso della patente B?": "Sì"}
    result, page = _run(browser, f"{server}/lever.html", cv, submit=False,
                        plan_builder=lambda f: builder(f, answers))
    assert result.status == "pronta" and result.filled["Sei in possesso della patente B?"] == "Sì"
    assert "Grazie" not in page.locator("body").inner_text()  # niente invio prima della conferma
    page.close()


def test_multistep_next_then_submit(browser: Any, server: str, cv: dict[str, str]) -> None:
    result, page = _run(browser, f"{server}/multistep.html", cv)
    assert result.status == "inviata", result.reason
    page.close()


def test_captcha_stops_with_screenshot(browser: Any, server: str, cv: dict[str, str]) -> None:
    result, page = _run(browser, f"{server}/captcha.html", cv)
    assert result.status == "serve_intervento" and "CAPTCHA" in (result.reason or "")
    assert result.screenshots and "Grazie" not in page.locator("body").inner_text()
    page.close()


def test_login_page_stops(browser: Any, server: str, cv: dict[str, str]) -> None:
    result, page = _run(browser, f"{server}/login.html", cv)
    assert result.status == "serve_intervento" and "accesso" in (result.reason or "").lower()
    page.close()


def test_identity_upload_requested_stops(browser: Any, server: str, cv: dict[str, str]) -> None:
    result, page = _run(browser, f"{server}/identita.html", cv)
    assert result.status == "serve_intervento" and "Carta d'identità" in (result.reason or "")
    assert "Grazie" not in page.locator("body").inner_text()
    page.close()


def test_unknown_required_field_stops(browser: Any, server: str, cv: dict[str, str]) -> None:
    result, page = _run(browser, f"{server}/sconosciuto.html", cv)
    assert result.status == "serve_intervento" and "Codice candidato interno" in (result.reason or "")
    page.close()


def test_action_limit_stops(browser: Any, server: str, cv: dict[str, str]) -> None:
    result, page = _run(browser, f"{server}/loop.html", cv, max_actions=5)
    assert result.status == "serve_intervento" and "troppi passaggi" in (result.reason or "").lower()
    page.close()


def test_missing_cv_file_for_required_upload_stops(browser: Any, server: str) -> None:
    result, page = _run(browser, f"{server}/greenhouse.html", {})
    assert result.status == "serve_intervento" and "Resume/CV" in (result.reason or "")
    page.close()
