"""Impronta e localizzatori su una pagina finta con Chromium vero (spec invio automatico §5, §13 «Privacy»):
nessun sito reale, nessun invio."""

from collections.abc import Iterator
from typing import Any
from urllib.parse import urlencode

import pytest

from searchjob.applications.forms import locators
from searchjob.applications.forms.drift import elements, fingerprint
from searchjob.applications.forms.recipe import FieldRule, Locator, RecipeStep
from searchjob.applications.forms.snapshot import read_fields

pytestmark = pytest.mark.browser

LUCIA = {"nome": "Lucia", "cognome": "Verdi", "email": "lucia.verdi@example.com", "tel": "+39 333 000 0000",
         "intro": "Sono Lucia Verdi"}
MARCO = {"nome": "Marco", "cognome": "Neri", "email": "marco.neri@example.com", "tel": "+39 347 111 1111",
         "intro": "Sono Marco Neri"}


def known(profile: dict[str, str]) -> list[str]:
    return [*profile.values(), f"{profile['nome']} {profile['cognome']}"]


@pytest.fixture()
def page(browser: Any) -> Iterator[Any]:
    p = browser.new_page()
    yield p
    p.close()


def open_form(page: Any, server: str, **query: str) -> Any:
    page.goto(f"{server}/ricetta.html?{urlencode(query)}")
    return read_fields(page)


def test_css_change_and_two_profiles_give_the_same_fingerprint(page: Any, server: str) -> None:
    plain = fingerprint(elements(open_form(page, server)))
    assert fingerprint(elements(open_form(page, server, css="1"))) == plain  # il CSS non entra
    lucia = fingerprint(elements(open_form(page, server, **LUCIA)), known(LUCIA))
    marco = fingerprint(elements(open_form(page, server, **MARCO)), known(MARCO))
    assert lucia == marco  # campi precompilati e saluto per nome: stessa impronta
    text = " ".join(lucia[1]).lower()
    assert all(v.lower() not in text for v in ("lucia", "verdi", "example.com", "333"))
    # i campi precompilati restano nell'impronta: solo il pulsante di saluto è in più rispetto al modulo vuoto
    assert set(plain[1]) <= set(lucia[1]) and len(lucia[1]) == len(plain[1]) + 1


def test_every_locator_finds_its_element_once_and_carries_no_value(page: Any, server: str) -> None:
    filled = {k: v for k, v in LUCIA.items() if k != "intro"}
    snap = open_form(page, server, **filled)
    rules = []
    for field in snap.fields:
        locs = locators.locators_for(page, field, known(LUCIA))
        assert locs and locs[0].by == "role", field.label
        for loc in locs:
            assert locators.find(page, loc).count() == 1, (field.label, loc)
        rules.append(FieldRule(canonical=field.label, role=field.role, name=field.label, kind=field.kind,
                               required=field.required, locators=locs, mapped_by="regole"))
    step = RecipeStep(fields=rules, advance=Locator(by="role", value="button", name="Avanti"), end_signal="",
                      fp_strict="x", fp_seq=[])
    text = step.model_dump_json().lower()
    assert all(v.lower() not in text for v in ("lucia", "verdi", "example.com", "333", "ref=e"))
    assert locators.find(page, step.advance).count() == 1


def test_random_ids_are_not_used_and_labels_skip_the_text_inside_a_field(page: Any, server: str) -> None:
    snap = open_form(page, server, intro="Testo scritto dalla candidata")
    by_label = {f.label.strip(): f for f in snap.fields}
    city = locators.locators_for(page, by_label["Città"])
    assert Locator(by="css", value="#ugy05:visible") not in city
    assert {(loc.by, loc.value) for loc in city} == {("role", "textbox"), ("label", "Città")}
    email = locators.locators_for(page, by_label["Email *"])
    assert Locator(by="css", value='input[name="email"]:visible') in email
    intro = next(f for label, f in by_label.items() if label.startswith("Presentati"))
    raw = locators.fallback_locators(page.get_by_ref(intro.ref))
    assert Locator(by="label", value="Presentati") in raw
    assert "candidata" not in " ".join(loc.value for loc in raw)
