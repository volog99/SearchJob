"""Prima ricetta da una corsa vera di `fill_form` (spec invio automatico §4.3, tappa I5b) con Chromium e una pagina
finta: nella ricetta salvata nessun valore del profilo finto né della banca delle risposte, e la corsa dopo la
riesegue senza deriva. Nessun sito reale, nessun invio."""

import json
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pytest
from sqlmodel import Session

from searchjob.applications.forms import first_recipe, relearn
from searchjob.applications.forms.agent import fill_form
from searchjob.applications.forms.fields import plan_fill, profile_answers
from searchjob.applications.forms.replay import replay
from searchjob.profiles import Missing, Resolved
from searchjob.profiles.answers import upsert_answer
from searchjob.profiles.models import Profile
from tests.utils.user import create_random_user

pytestmark = pytest.mark.browser

QUESTION = "Perché vuoi lavorare con noi? *"
ANSWER = "Organizzo magazzini da sei anni e conosco i vostri ricambi"
SHEET = {"basics": {"name": "Lucia Verdi", "email": "lucia.verdi@example.com", "phone": "+39 333 123 4567"}}
SECRETS = ("Lucia", "Verdi", "lucia.verdi@example.com", "333 123 4567", "3331234567", ANSWER)


@pytest.fixture()
def page(browser: Any) -> Iterator[Any]:
    p = browser.new_page()
    yield p
    p.close()


@pytest.fixture()
def cv(tmp_path: Path) -> dict[str, str]:
    path = tmp_path / "CV_finto.pdf"
    path.write_bytes(b"%PDF-1.4 finto")
    return {"cv": str(path)}


def _profile(db: Session, sheet: dict[str, Any]) -> Profile:
    p = Profile(owner_id=create_random_user(db).id, name=f"Prima ricetta {uuid.uuid4().hex[:12]}", sheet=sheet)
    db.add(p)
    db.commit()
    upsert_answer(db, p.id, QUESTION, ANSWER)
    return p


def _learn(page: Any, server: str, db: Session, profile: Profile, cv: dict[str, str]) -> Any:
    known = [r.text for r in profile_answers(profile).values()]  # gli stessi valori di `replay`
    seen: list[relearn.Seen | None] = []
    page.goto(f"{server}/prima_ricetta.html?chi={quote(SHEET['basics']['name'])}")
    result = fill_form(page, lambda fields: plan_fill(db, profile, fields), files=cv, submit=True, deadline_s=60,
                       before_submit=lambda _filled: None,
                       on_step=lambda snap: seen.append(relearn.capture(page, snap, [*known,
                                                                                    *relearn.profile_values(profile)])))
    assert result.status == "inviata", result.reason
    extra = [*relearn.profile_values(profile), *first_recipe.written_values(seen, result.filled)]
    return first_recipe.save_first(db, profile.owner_id, "sito", "127.0.0.1", seen, known, extra)


def test_the_first_recipe_holds_no_value_and_replays_the_form(page: Any, server: str, db: Session,
                                                              cv: dict[str, str]) -> None:
    profile = _profile(db, SHEET)
    row = _learn(page, server, db, profile, cv)
    assert row is not None and row.status == "nuova" and len(row.steps) == 2
    dump = json.dumps(row.steps, ensure_ascii=False).casefold()
    for secret in SECRETS:
        assert secret.casefold() not in dump, secret
    assert [f["canonical"] for f in row.steps[0]["fields"]] == ["nome", "cognome", "email", "telefono"]
    assert [f["canonical"] for f in row.steps[1]["fields"]] == [QUESTION, "cv"]

    # la corsa dopo, senza CV: il caricamento dei file nella riesecuzione arriva con i widget (I6)
    page.goto(f"{server}/prima_ricetta.html?chi={quote(SHEET['basics']['name'])}")
    done = replay(page, row, profile_answers(profile), {}, before_submit=lambda _filled: None,
                  answer=lambda q, _kind: Resolved(ANSWER, "banca", "risposta-1") if q == QUESTION else Missing(q))
    assert done.submitted and done.reason is None, done.reason
    assert page.evaluate("window.__invii") == 1


def test_an_empty_profile_breaks_nothing(page: Any, server: str, db: Session, cv: dict[str, str]) -> None:
    """Profilo vuoto: i campi obbligatori restano al capo, nessuna ricetta e nessun errore."""
    profile = _profile(db, {})
    seen: list[relearn.Seen | None] = []
    page.goto(f"{server}/prima_ricetta.html")
    result = fill_form(page, lambda fields: plan_fill(db, profile, fields), files=cv, submit=True, deadline_s=60,
                       before_submit=lambda _filled: None,
                       on_step=lambda snap: seen.append(relearn.capture(page, snap, [])))
    assert result.status == "serve_intervento" and len(seen) == 1
    assert first_recipe.first_steps(seen, []) is None  # corsa ferma al primo passo: niente da imparare
