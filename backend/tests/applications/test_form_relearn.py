"""Deriva e mappatore (spec invio automatico §4.8, §5, §13 «Deriva» e «Privacy»): strutture finte, provider finto."""

import json
import uuid
from typing import Any

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications.forms import recipe, relearn
from searchjob.applications.forms.drift import Element, entry
from searchjob.applications.forms.fields import FormField, profile_answers
from searchjob.applications.forms.recipe import FieldRule, Locator, RecipeStep
from searchjob.core.config import settings
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

SITE = "lavora.ditta-finta.example"
SHEET = {"basics": {"name": "Lucia Verdi", "email": "lucia.verdi@example.com", "phone": "333 123 4567",
                    "url": "https://www.linkedin.com/in/lucia-finta", "birthDate": "1990-04-12",
                    "location": {"city": "Borgofinto", "address": "Via dei Test 7", "countryCode": "IT"}}}
SECRETS = ("Lucia", "Verdi", "lucia.verdi@example.com", "333 123 4567", "lucia-finta", "1990-04-12", "Borgofinto",
           "Via dei Test", "Mario Rossi", "hr@ditta-finta.example")


def _field(label: str, *, required: bool = True, kind: str = "text", options: list[str] | None = None) -> FormField:
    return FormField(ref="e1", role="textbox", label=label, required=required, kind=kind, options=options or [])


def _element(f: FormField) -> Element:
    return Element(f.role, f.label, f.kind, f.required)


def _seen(*fields: FormField, buttons: tuple[str, ...] = ("Avanti",), css: str = "#c") -> relearn.Seen:
    return relearn.Seen(
        items=[*(_element(f) for f in fields), *(Element("button", b, "button", False) for b in buttons)],
        fields=[(f, [Locator(by="role", value=f.role, name=f.label), Locator(by="css", value=f"{css}{i}")])
                for i, f in enumerate(fields)],
        buttons=list(buttons), submit=next((b for b in buttons if b.startswith("Invia")), None))


def _step(seen: relearn.Seen, canonicals: list[str], advance: str = "Avanti") -> RecipeStep:
    fp_strict, fp_seq = recipe.step_fingerprint(seen.items)
    rules = [FieldRule(key=entry(_element(f)), canonical=c, role=f.role, name=f.label, kind=f.kind,
                       required=f.required, locators=locators, mapped_by="regole")
             for c, (f, locators) in zip(canonicals, seen.fields, strict=True)]
    return RecipeStep(fields=rules, advance=Locator(by="role", value="button", name=advance), end_signal="",
                      fp_strict=fp_strict, fp_seq=fp_seq)


@pytest.fixture()
def env(db: Session, monkeypatch: pytest.MonkeyPatch) -> Any:
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    profile = Profile(owner_id=owner.id, name="Lucia Verdi", sheet=SHEET)
    db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    fake = FakeProvider([])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    tenant = f"{uuid.uuid4().hex[:12]}.{SITE}"

    def save(*steps: RecipeStep) -> Any:
        return recipe.save_version(db, owner.id, "sito", tenant, list(steps))

    def adapt(row: Any, seen: dict[int, relearn.Seen], index: int = 0) -> relearn.Adapted:
        known = [r.text for r in profile_answers(profile).values()]
        return relearn.adapt(db, profile, row, index, seen, known)

    yield {"db": db, "profile": profile, "fake": fake, "save": save, "adapt": adapt}
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.exec(delete(recipe.FormRecipe))  # type: ignore[call-overload]  # anche le ricette di base
    db.delete(profile)
    db.commit()


NAME, MAIL = _field("Nome *"), _field("Email *", kind="email")


def test_a_moved_css_class_is_repaired_without_the_ai(env: dict[str, Any]) -> None:
    row = env["save"](_step(_seen(NAME, MAIL), ["nome", "email"]))
    new = env["adapt"](row, {0: _seen(NAME, MAIL, css="#nuovo")}).row
    assert new is not None and new.version == 2 and new.previous_id == row.id and new.status == "nuova"
    [step] = recipe.steps_of(new)
    assert step.fields[0].locators[1].value == "#nuovo0" and step.fields[0].mapped_by == "regole"
    assert env["fake"].calls == []


def test_nothing_changed_saves_no_version(env: dict[str, Any]) -> None:
    row = env["save"](_step(_seen(NAME, MAIL), ["nome", "email"]))
    assert env["adapt"](row, {0: _seen(NAME, MAIL)}).row is None
    assert recipe.current(env["db"], row.owner_id, row.ats, row.tenant).version == 1  # type: ignore[union-attr]


def test_one_new_optional_or_a_renamed_optional_is_repaired_without_the_ai(env: dict[str, Any]) -> None:
    site = _field("Sito web personale", required=False)
    row = env["save"](_step(_seen(NAME, MAIL), ["nome", "email"]))
    new = env["adapt"](row, {0: _seen(NAME, MAIL, _field("Soprannome", required=False))}).row
    assert new is not None and [f.canonical for f in recipe.steps_of(new)[0].fields] == ["nome", "email"]
    row = env["save"](_step(_seen(NAME, site), ["nome", "Sito web personale"]))
    new = env["adapt"](row, {0: _seen(NAME, _field("Sito web personale (URL)", required=False))}).row
    # una domanda rinominata si risponde dal testo nuovo, mai con la risposta di quella vecchia
    assert new is not None and recipe.steps_of(new)[0].fields[1].canonical == "Sito web personale (URL)"
    assert env["fake"].calls == []


def test_a_similar_name_never_carries_a_wrong_or_stale_answer(env: dict[str, Any]) -> None:
    # simile ma vietato: «Disabilità» non resta la disponibilità di prima, va al capo
    for old in ("disponibilita", "Disponibilità"):
        row = env["save"](_step(_seen(NAME, _field("Disponibilità", required=False)), ["nome", old]))
        new = env["adapt"](row, {0: _seen(NAME, _field("Disabilità", required=False))}).row
        assert new is not None and [f.canonical for f in recipe.steps_of(new)[0].fields] == ["nome", "sensibile"]
    # simile ma un altro dato del profilo: il nome non riceve il cognome
    row = env["save"](_step(_seen(_field("Cognome *"), MAIL), ["cognome", "email"]))
    new = env["adapt"](row, {0: _seen(NAME, MAIL)}).row
    assert new is not None and [f.canonical for f in recipe.steps_of(new)[0].fields] == ["nome", "email"]
    # domanda rinominata: si chiede quella nuova, non si riusa la risposta sulle trasferte in Italia
    italy, abroad = "Disponibile a trasferte in Italia?", "Disponibile a trasferte all'estero?"
    row = env["save"](_step(_seen(NAME, _field(italy, required=False)), ["nome", italy]))
    new = env["adapt"](row, {0: _seen(NAME, _field(abroad, required=False))}).row
    assert new is not None and [f.canonical for f in recipe.steps_of(new)[0].fields] == ["nome", abroad]
    assert env["fake"].calls == []


def test_a_new_required_field_asks_the_mapper_and_waits_for_the_capo(env: dict[str, Any]) -> None:
    env["fake"].responses = [json.dumps({"fields": [{"index": 0, "canonical": "telefono"},
                                                    {"index": 1, "canonical": None}]})]
    row = env["save"](_step(_seen(NAME), ["nome"]))
    new = env["adapt"](row, {0: _seen(NAME, _field("Recapito rapido"), _field("Hobby"))}).row
    assert new is not None
    fields = recipe.steps_of(new)[0].fields
    assert [(f.canonical, f.mapped_by) for f in fields] == [("nome", "regole"), ("telefono", "llm"),
                                                            ("Hobby", "banca")]
    assert recipe.pending_mapping(new) == [("Recapito rapido", "telefono")]
    recipe.confirm_mapping(env["db"], new.owner_id, new.id)
    env["db"].refresh(new)
    assert recipe.pending_mapping(new) == [] and recipe.steps_of(new)[0].fields[1].mapped_by == "banca"


def test_the_mapper_is_not_asked_for_what_the_rules_or_the_base_know(env: dict[str, Any]) -> None:
    base = _step(_seen(_field("Recapito rapido")), ["telefono"])
    row = env["save"](_step(_seen(NAME), ["nome"]))
    recipe.save_version(env["db"], row.owner_id, row.ats, "", [base])
    new = env["adapt"](row, {0: _seen(NAME, _field("Recapito rapido"), _field("Patente *"),
                                      _field("Codice fiscale *"))}).row
    assert new is not None and env["fake"].calls == []
    assert [f.canonical for f in recipe.steps_of(new)[0].fields] == ["nome", "telefono", "Patente *", "sensibile"]


def test_no_profile_value_or_contact_reaches_the_mapper_prompt(env: dict[str, Any]) -> None:
    env["fake"].responses = [json.dumps({"fields": []})]
    row = env["save"](_step(_seen(NAME), ["nome"]))
    nasty = [_field("Continua come Lucia Verdi (lucia.verdi@example.com)"),
             _field("Referente: Mario Rossi, hr@ditta-finta.example, tel. 333 123 4567"),
             _field("Sede vicina a Borgofinto o Via dei Test 7", options=["Borgofinto", "Milano"]),
             _field("Nato il 1990-04-12? https://www.linkedin.com/in/lucia-finta")]
    env["adapt"](row, {0: _seen(NAME, *nasty)})
    sent = json.dumps(env["fake"].calls[0]["messages"], ensure_ascii=False)
    assert "Continua come" in sent
    for secret in SECRETS:
        assert secret not in sent, secret
    payload = relearn.mapper_payload(nasty, relearn.profile_values(env["profile"]))  # anche per il modello locale
    for secret in SECRETS:
        assert secret not in json.dumps(payload, ensure_ascii=False), secret


def test_without_the_ai_nothing_is_saved(env: dict[str, Any]) -> None:
    env["fake"].responses = ["non è json", "ancora no"]
    row = env["save"](_step(_seen(NAME), ["nome"]))
    assert env["adapt"](row, {0: _seen(NAME, _field("Recapito rapido"))}).row is None
    assert recipe.current(env["db"], row.owner_id, row.ats, row.tenant).version == 1  # type: ignore[union-attr]


def test_a_file_field_is_never_mapped_to_a_text_value(env: dict[str, Any]) -> None:
    env["fake"].responses = [json.dumps({"fields": [{"index": 0, "canonical": "email"},
                                                    {"index": 1, "canonical": "cv"}]})]
    row = env["save"](_step(_seen(NAME), ["nome"]))
    new = env["adapt"](row, {0: _seen(NAME, _field("Allegato", kind="file"), _field("Percorso"))}).row
    assert new is not None
    assert [f.mapped_by for f in recipe.steps_of(new)[0].fields] == ["regole", "banca", "banca"]


def test_a_stuck_page_is_not_learned_as_the_next_step(env: dict[str, Any]) -> None:
    second = _seen(_field("Motivazione *"), buttons=("Invia candidatura",))
    row = env["save"](_step(_seen(NAME), ["nome"]), _step(second, ["Motivazione *"], "Invia candidatura"))
    out = env["adapt"](row, {0: _seen(NAME), 1: _seen(NAME)}, 1)
    assert out.row is None and out.note == relearn.STUCK and env["fake"].calls == []


def test_the_last_step_only_takes_a_sure_submit_button(env: dict[str, Any]) -> None:
    row = env["save"](_step(_seen(NAME, buttons=("Invia candidatura",)), ["nome"], "Invia candidatura"))
    assert env["adapt"](row, {0: _seen(NAME, buttons=("Condividi",))}).row is None
    new = env["adapt"](row, {0: _seen(NAME, buttons=("Condividi", "Invia ora"))}).row
    assert new is not None and recipe.steps_of(new)[0].advance.name == "Invia ora"


def test_an_unseen_step_or_an_empty_profile_does_not_break(env: dict[str, Any]) -> None:
    row = env["save"](_step(_seen(NAME), ["nome"]))
    assert env["adapt"](row, {}).row is None
    assert relearn.profile_values(Profile(owner_id=uuid.uuid4(), name="", sheet={})) == []
