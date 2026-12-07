"""Campi precompilati dall'ATS con Chromium vero (spec invio automatico §5 «Widget»): restano come sono se il profilo
non ha un valore, non si riscrivono se sono già giusti, il CV già caricato non si ricarica. Nessun invio."""

import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pytest
from sqlmodel import Session

from searchjob.applications.forms.agent import fill_form
from searchjob.applications.forms.fields import plan_fill
from searchjob.profiles.models import Profile
from tests.utils.user import create_random_user

pytestmark = pytest.mark.browser


@pytest.fixture()
def page(browser: Any) -> Iterator[Any]:
    p = browser.new_page()
    yield p
    p.close()


@pytest.fixture()
def cv(tmp_path: Path) -> dict[str, str]:
    path = tmp_path / "CV_Verdi.pdf"
    path.write_bytes(b"%PDF-1.4 finto")
    return {"cv": str(path)}


def make_profile(db: Session, phone: str | None) -> Profile:
    basics: dict[str, Any] = {"name": "Lucia Verdi"} | ({"phone": phone} if phone else {})
    p = Profile(owner_id=create_random_user(db).id, name=f"Precompilato {uuid.uuid4().hex[:12]}",
                sheet={"basics": basics})
    db.add(p)
    db.commit()
    return p


def run(page: Any, db: Session, profile: Profile, files: dict[str, str]) -> Any:
    return fill_form(page, lambda fields: plan_fill(db, profile, fields), files=files, submit=False, deadline_s=60)


def test_profile_without_phone_leaves_the_ats_values_and_the_uploaded_cv(page: Any, server: str, db: Session,
                                                                          cv: dict[str, str]) -> None:
    page.goto(f"{server}/precompilato.html")
    result = run(page, db, make_profile(db, None), cv)
    assert (result.status, result.reason) == ("pronta", None)
    assert page.evaluate("window.changes") == {"t": 0, "s": 0, "cv": 0}  # niente riscritto, CV non ricaricato
    assert page.locator("#t").input_value() == "+39 000 000 0000"
    assert page.locator("#n").input_value() == "Lucia"


def test_a_prefilled_value_is_rewritten_only_when_it_differs_from_the_profile(page: Any, server: str, db: Session,
                                                                              cv: dict[str, str]) -> None:
    profile = make_profile(db, "+39 333 0000000")
    page.goto(f"{server}/precompilato.html?tel={quote('+393330000000')}")
    assert run(page, db, profile, cv).status == "pronta"
    assert page.evaluate("window.changes") == {"t": 0, "s": 0, "cv": 0}  # già giusto: non si tocca
    page.goto(f"{server}/precompilato.html")
    assert run(page, db, profile, cv).status == "pronta"
    assert page.evaluate("window.changes.t") >= 1 and page.locator("#t").input_value() == "+393330000000"
