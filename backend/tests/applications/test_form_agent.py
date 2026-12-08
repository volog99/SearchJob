"""Agente form contro un finto ATS servito in locale (nessun sito reale)."""

from pathlib import Path
from typing import Any

import pytest

from searchjob.applications.forms.agent import fill_form
from searchjob.applications.forms.fields import FillPlan, FormField, classify
from searchjob.applications.forms.outcome import verdict

pytestmark = pytest.mark.browser

FORMS = Path(__file__).parents[1] / "fixtures" / "forms"
VALUES = {"nome": "Lucia", "cognome": "Verdi", "email": "candidature.finte@example.com", "telefono": "+393330000000"}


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
        kw.setdefault("before_submit", lambda filled: None)  # il cancello qui dice sempre sì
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


def test_captcha_shown_only_after_submit_stops(browser: Any, server: str, cv: dict[str, str]) -> None:
    """reCAPTCHA invisibile apre la sfida solo al clic su «Invia»: `_blocker` la vede subito dopo."""
    result, page = _run(browser, f"{server}/captcha_dopo_invio.html", cv)
    assert result.status == "serve_intervento" and "CAPTCHA" in (result.reason or ""), result.reason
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


WIDGETS = {"Città *": "Milano", "Regione": "Lombardia", "Disponibile dal": "15/01/2027", "Turno preferito": "Pomeriggio"}


def test_widgets_are_filled_and_read_back_without_a_recipe(browser: Any, server: str, cv: dict[str, str]) -> None:
    """Compilazione senza ricetta con i widget (spec dell'invio §5): menu a tendina che scrive in un campo nascosto,
    select nativo, data nel formato del campo, radio, file e casella, ognuno riletto dalla pagina."""
    result, page = _run(browser, f"{server}/widget_misti.html", cv, submit=False,
                        plan_builder=lambda f: builder(f, WIDGETS))
    assert result.status == "pronta", result.reason
    assert page.locator("#city-value").input_value() == "Milano" and page.locator("#reg").input_value() == "1"
    assert page.locator("#day").input_value() == "2027-01-15"
    assert page.locator("input[value=p]").is_checked() and page.locator("input[name=gdpr]").is_checked()
    assert page.locator("#cv").evaluate("e => e.files[0].name") == "CV_Verdi.pdf"
    assert result.filled["Città *"] == "Milano" and result.filled["Turno preferito"] == "Pomeriggio"
    page.close()


def test_a_widget_that_does_not_take_the_value_stops_on_that_field(browser: Any, server: str,
                                                                   cv: dict[str, str]) -> None:
    """Nessuna opzione per «Napoli»: ci si ferma con il nome del campo, mai un testo scritto e preso per buono."""
    result, page = _run(browser, f"{server}/widget_misti.html", cv,
                        plan_builder=lambda f: builder(f, WIDGETS | {"Città *": "Napoli"}))
    assert result.status == "serve_intervento" and not result.clicked
    assert "«Città *»" in (result.reason or "") and "Città *" not in result.filled
    assert "Grazie" not in page.locator("body").inner_text()
    page.close()


def test_action_limit_stops(browser: Any, server: str, cv: dict[str, str]) -> None:
    result, page = _run(browser, f"{server}/loop.html", cv, max_actions=5)
    assert result.status == "serve_intervento" and "troppi passaggi" in (result.reason or "").lower()
    page.close()


def test_missing_cv_file_for_required_upload_stops(browser: Any, server: str) -> None:
    result, page = _run(browser, f"{server}/greenhouse.html", {})
    assert result.status == "serve_intervento" and "Resume/CV" in (result.reason or "")
    page.close()


def test_wrong_buttons_and_old_thanks_ignored(browser: Any, server: str, cv: dict[str, str]) -> None:
    ko, page = _run(browser, f"{server}/trappola_ko.html", cv, outcome_wait_s=1)
    assert ko.clicked and ko.evidence is not None and not ko.evidence.page  # «Grazie» c'era già prima
    assert verdict(ko.evidence) == "incerto"
    page.close()
    ok, page = _run(browser, f"{server}/trappola_ok.html", cv)
    assert ok.status == "inviata" and ok.evidence is not None and ok.evidence.page, ok.reason
    assert "La tua candidatura è stata inviata" in page.locator("body").inner_text()  # pulsante giusto
    page.close()


def test_the_confirmation_text_alone_never_confirms(browser: Any, server: str, cv: dict[str, str]) -> None:
    """«inviata» vuol dire solo «clic fatto»: con il solo testo di conferma l'esito resta in attesa dell'email."""
    result, page = _run(browser, f"{server}/greenhouse.html", cv, outcome_wait_s=1)
    assert result.status == "inviata" and result.clicked and result.evidence is not None
    assert result.evidence.page and not result.evidence.request and verdict(result.evidence) == "in_attesa"
    page.close()


def test_a_rejection_after_the_click_is_uncertain_and_clicked_once(browser: Any, server: str,
                                                                  cv: dict[str, str]) -> None:
    """v3 o un controllo invisibile: nessuna sfida a vista, il sito rifiuta dopo il clic → incerto, un solo clic."""
    result, page = _run(browser, f"{server}/rifiuto_dopo_invio.html", cv)
    page.get_by_text("Invio non riuscito").wait_for()
    assert result.clicked and result.evidence is not None and verdict(result.evidence) == "incerto"
    assert page.evaluate("window.__invii") == 1
    page.close()


def test_a_challenge_after_the_click_is_marked_as_clicked(browser: Any, server: str, cv: dict[str, str]) -> None:
    result, page = _run(browser, f"{server}/captcha_dopo_invio.html", cv)
    assert result.status == "serve_intervento" and result.clicked and result.code == "captcha"
    page.close()


def test_browser_never_reaches_private_hosts(browser: Any, server: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.applications.forms.run import guard_requests
    from searchjob.core.config import settings

    monkeypatch.setattr(settings, "ALLOW_PRIVATE_URLS", False)
    page = browser.new_page()
    guard_requests(page, f"{server}/greenhouse.html")  # il sito di partenza è già stato verificato
    page.goto(f"{server}/greenhouse.html")
    fetch = "u => fetch(u).then(r => r.status).catch(() => 'bloccata')"
    assert page.evaluate(fetch, f"{server}/lever.html") == 200
    other = server.replace("127.0.0.1", "localhost")  # stesso server, ma un altro host della rete locale
    assert page.evaluate(fetch, f"{other}/lever.html") == "bloccata"
    page.close()
