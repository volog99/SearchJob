"""Ricetta del modulo e stato dell'apprendimento (spec invio automatico §4.3, §5 «Chiave»): niente browser."""

import json
import uuid

import pytest
from pydantic import ValidationError
from sqlmodel import Session, select

from searchjob.applications.forms import learning, locators, recipe
from searchjob.applications.forms.drift import Element, entry
from searchjob.applications.forms.fields import FormField
from searchjob.applications.forms.recipe import (
    FieldRule,
    FormRecipe,
    Locator,
    RecipeStep,
)
from searchjob.jobs.sources.ats.detect import detect_ats
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.utils.user import create_random_user


@pytest.fixture()
def owner(db: Session) -> User:
    return create_random_user(db)


def rule(canonical: str = "email", mapped_by: str = "regole") -> FieldRule:
    return FieldRule(canonical=canonical, role="textbox", name="Email", kind="email", required=True,
                     locators=[Locator(by="role", value="textbox", name="Email"),
                               Locator(by="css", value='input[name="email"]')],
                     mapped_by=mapped_by)  # type: ignore[arg-type]


def step(commits: bool = True) -> RecipeStep:
    fp_strict, fp_seq = recipe.step_fingerprint([Element("textbox", "Email *", "email", True)])
    return RecipeStep(fields=[rule()], advance=Locator(by="role", value="button", name="Avanti"),
                      end_signal="Passo 2", fp_strict=fp_strict, fp_seq=fp_seq, commits_on_advance=commits)


@pytest.mark.parametrize(("url", "key"), [
    ("https://job-boards.greenhouse.io/acmefinta/jobs/123", ("greenhouse", "acmefinta")),
    ("https://jobs.lever.co/acmefinta/0000-1111/apply", ("lever", "acmefinta")),
    ("https://Lavora.Example.it/candidati?id=4", ("sito", "lavora.example.it")),
    ("", None), (None, None), ("mailto:hr@example.com", None),
])
def test_key_comes_from_detect_ats_or_the_host(url: str | None, key: tuple[str, str] | None) -> None:
    assert recipe.recipe_key(url, detect_ats(url)) == key


@pytest.mark.parametrize("value", ["[ref=e12]", "aria-ref=e3", "#x [ref=e4]", "[ref=f2e7]"])
def test_snapshot_refs_are_never_saved(value: str) -> None:
    with pytest.raises(ValidationError):
        Locator(by="css", value=value)


def test_a_ref_lookalike_in_a_real_label_is_allowed() -> None:
    # falso positivo: un'etichetta che parla di «referenze» non è un riferimento dello snapshot
    assert Locator(by="label", value="Referenze (ref. e-mail del responsabile)").value.startswith("Referenze")


def test_role_locator_needs_a_name_and_other_kinds_need_a_value() -> None:
    with pytest.raises(ValidationError):
        Locator(by="label", value="  ")
    with pytest.raises(ValidationError):
        FieldRule(canonical="email", role="textbox", name="Email", kind="email", required=True, locators=[],
                  mapped_by="regole")


def test_new_version_starts_new_and_every_step_may_commit(db: Session, owner: User) -> None:
    first = recipe.save_version(db, owner.id, "greenhouse", "acmefinta", [step(commits=False)])
    assert (first.version, first.previous_id, first.status, first.ok_runs) == (1, None, "nuova", 0)
    assert [s.commits_on_advance for s in recipe.steps_of(first)] == [True]  # prudente su una ricetta nuova
    second = recipe.save_version(db, owner.id, "greenhouse", "acmefinta", [step(), step()])
    assert (second.version, second.previous_id, second.status) == (2, first.id, "nuova")
    assert recipe.current(db, owner.id, "greenhouse", "acmefinta").id == second.id  # type: ignore[union-attr]


def test_current_falls_back_to_the_base_recipe_of_the_ats(db: Session, owner: User) -> None:
    assert recipe.current(db, owner.id, "lever", "nuova-azienda") is None  # niente ricetta: nessun errore
    base = recipe.save_version(db, owner.id, "lever", "", [step()])
    assert recipe.current(db, owner.id, "lever", "nuova-azienda") is None
    assert recipe.current(db, owner.id, "lever", "nuova-azienda", base=True).id == base.id  # type: ignore[union-attr]
    other = create_random_user(db)
    assert recipe.current(db, other.id, "lever", "", base=True) is None  # mai la ricetta di un altro utente


def test_two_confirmed_runs_make_it_trusted_and_a_failure_sends_it_back(db: Session, owner: User) -> None:
    r = recipe.save_version(db, owner.id, "greenhouse", "fiducia", [step()])
    assert recipe.record_confirmed(db, owner.id, r.id).status == "nuova"
    trusted = recipe.record_confirmed(db, owner.id, r.id)
    assert (trusted.status, trusted.ok_runs) == ("fidata", 2) and trusted.last_ok_at is not None
    trusted.steps = [step(commits=False).model_dump()]
    db.add(trusted)
    db.commit()
    failed = recipe.mark_relearn(db, owner.id, r.id)
    assert (failed.status, failed.ok_runs) == ("da_reimparare", 0)
    assert [s.commits_on_advance for s in recipe.steps_of(failed)] == [True]  # torna prudente a ogni deriva
    # una ricetta da reimparare non torna fidata da sola: serve la versione nuova, che riparte da «nuova»
    assert recipe.record_confirmed(db, owner.id, r.id).status == "da_reimparare"
    assert recipe.record_confirmed(db, owner.id, r.id).status == "da_reimparare"


def test_a_step_is_freed_only_after_two_consecutive_quiet_confirmed_runs(db: Session, owner: User) -> None:
    """§4.3: `commits_on_advance` diventa False solo con tutti i segnali in due corse consecutive `confermata`."""
    r = recipe.save_version(db, owner.id, "greenhouse", "quieta", [step(), step()])

    def commits() -> list[bool]:
        return [s.commits_on_advance for s in recipe.steps_of(recipe._get(db, owner.id, r.id))]

    recipe.record_confirmed(db, owner.id, r.id, quiet=[True, False])
    assert commits() == [True, True]  # una corsa sola non basta
    recipe.record_confirmed(db, owner.id, r.id, quiet=[False, False])  # un segnale mancato: si riparte da capo
    recipe.record_confirmed(db, owner.id, r.id, quiet=[True, False])
    assert commits() == [True, True]
    recipe.record_confirmed(db, owner.id, r.id, quiet=[True, False])
    assert commits() == [False, True]  # l'ultimo passo è l'invio: resta prudente
    recipe.record_confirmed(db, owner.id, r.id)  # corsa senza segnali verificati: torna prudente
    assert commits() == [True, True]


def test_a_freed_step_goes_back_to_prudent_on_relearn_and_new_version(db: Session, owner: User) -> None:
    r = recipe.save_version(db, owner.id, "greenhouse", "deriva", [step(), step()])
    for _ in range(2):
        recipe.record_confirmed(db, owner.id, r.id, quiet=[True, False])
    failed = recipe.mark_relearn(db, owner.id, r.id)
    assert [(s.commits_on_advance, s.quiet_runs) for s in recipe.steps_of(failed)] == [(True, 0), (True, 0)]
    recipe.record_confirmed(db, owner.id, r.id, quiet=[True, False])
    recipe.record_confirmed(db, owner.id, r.id, quiet=[True, False])
    assert recipe.steps_of(recipe._get(db, owner.id, r.id))[0].commits_on_advance  # da reimparare: mai libero


def test_the_submit_request_pattern_is_saved_without_values(db: Session, owner: User) -> None:
    r = recipe.save_version(db, owner.id, "greenhouse", "invio", [step(), step()])
    saved = recipe.record_confirmed(db, owner.id, r.id, submit_request="ats.example/api/lucia.verdi@example.com/x",
                                    known=["Lucia"])
    assert recipe.steps_of(saved)[-1].submit_request == "ats.example/api/x"
    again = recipe.record_confirmed(db, owner.id, r.id, submit_request="ats.example/altro")
    assert recipe.steps_of(again)[-1].submit_request == "ats.example/api/x"  # il primo modello imparato resta


def test_missing_or_foreign_recipe_raises_a_lookup_error(db: Session, owner: User) -> None:
    with pytest.raises(LookupError):
        recipe.record_confirmed(db, owner.id, uuid.uuid4())
    r = recipe.save_version(db, owner.id, "greenhouse", "altrui", [step()])
    other = create_random_user(db)
    with pytest.raises(LookupError):  # la ricetta di un altro utente non si tocca
        recipe.record_confirmed(db, other.id, r.id)
    with pytest.raises(LookupError):
        recipe.mark_relearn(db, other.id, r.id)
    assert recipe.current(db, owner.id, "greenhouse", "altrui").ok_runs == 0  # type: ignore[union-attr]


def test_step_for_matches_the_fingerprint_and_uses_the_index_only_as_a_fallback(db: Session, owner: User) -> None:
    first, second = step(), step()
    fp2, seq2 = recipe.step_fingerprint([Element("textbox", "Lettera", "textarea", False)])
    second = second.model_copy(update={"fp_strict": fp2, "fp_seq": seq2, "end_signal": "Fine"})
    r = recipe.save_version(db, owner.id, "greenhouse", "passi", [first, second])
    assert recipe.step_for(r, fp2).end_signal == "Fine"  # type: ignore[union-attr]
    assert recipe.step_for(r, fp2, index=0).end_signal == "Fine"  # type: ignore[union-attr]  # l'impronta vince
    assert recipe.step_for(r, "sconosciuta", index=1).end_signal == "Fine"  # type: ignore[union-attr]
    assert recipe.step_for(r, "sconosciuta") is None
    assert recipe.step_for(r, "sconosciuta", index=7) is None


def test_field_key_is_the_fp_seq_entry(db: Session) -> None:
    assert rule().key == ""  # ricette scritte prima: nessuna chiave, nessun errore
    keyed = rule().model_copy(update={"key": entry(Element("textbox", "Email *", "email", True))})
    assert keyed.key in step().fp_seq


def test_values_and_refs_of_the_profile_never_enter_the_recipe_json(db: Session, owner: User) -> None:
    known = ["Lucia Verdi", "lucia.verdi@example.com", "+39 333 000 0000"]
    leaky = [Locator(by="role", value="button", name="Continua come Lucia Verdi"),
             Locator(by="text", value="lucia.verdi@example.com"), Locator(by="css", value='input[name="email"]')]
    clean = recipe.drop_values(leaky, known)
    assert clean == [Locator(by="css", value='input[name="email"]')]
    # profilo vuoto: il nome resta (non ha una forma riconoscibile), l'email si toglie lo stesso per la sua forma
    assert recipe.drop_values(leaky, ["", None]) == [leaky[0], leaky[2]]  # type: ignore[list-item]
    word = [Locator(by="label", value="Adatto al ruolo?")]
    assert recipe.drop_values(word, ["Ada"]) == word  # falso positivo: il nome dentro un'altra parola resta
    # telefono in un altro formato, email dell'account, indirizzo del profilo: fuori anche se non sono in `known`
    shaped = [Locator(by="text", value="Chiamami al 347 111 2222"), Locator(by="label", value="account@example.com"),
              Locator(by="text", value="https://www.linkedin.com/in/finta"), Locator(by="label", value="Telefono *")]
    assert recipe.drop_values(shaped, known) == [shaped[3]]


def test_save_version_cleans_contacts_by_their_shape_even_without_known_values(db: Session, owner: User) -> None:
    shaped_rule = FieldRule(
        canonical="Telefono (+39 347 111 2222)", role="textbox", name="Email account@example.com", kind="tel",
        required=True, options=["0347 1112222", "Altro"],
        locators=[Locator(by="label", value="account@example.com"), Locator(by="css", value='input[name="tel"]')],
        mapped_by="regole")
    shaped = RecipeStep(fields=[shaped_rule], advance=Locator(by="role", value="button", name="Avanti"),
                        end_signal="Ti scriveremo a account@example.com o su https://www.linkedin.com/in/finta",
                        fp_strict="x", fp_seq=[],
                        submit_request="https://ats.example.com/apply?tel=3471112222&email=account@example.com")
    r = recipe.save_version(db, owner.id, "sito", "forma.example.it", [shaped], known=[])
    text = json.dumps(db.get(FormRecipe, r.id).steps).lower()  # type: ignore[union-attr]
    assert "account@" not in text and "347" not in text and "linkedin.com/in" not in text
    saved = recipe.steps_of(r)[0]
    assert saved.fields[0].options == ["Altro"] and saved.fields[0].locators == [shaped_rule.locators[1]]
    assert saved.submit_request is not None and saved.submit_request.startswith("https://ats.example.com/apply")



def test_save_version_drops_or_rejects_every_profile_value(db: Session, owner: User) -> None:
    known = ["Lucia Verdi", "Lucia", "lucia.verdi@example.com", "+39 333 000 0000"]
    _, seq = recipe.step_fingerprint([Element("button", "Continua come Lucia Verdi", "button", False)])
    leaky_rule = FieldRule(
        canonical="Perché Lucia Verdi vuole questo lavoro?", role="textbox", name="Email (lucia.verdi@example.com)",
        kind="email", required=True, options=["lucia.verdi@example.com", "Altro"], frame=["iframe[title=\"Lucia\"]"],
        locators=[Locator(by="text", value="Lucia Verdi"), Locator(by="css", value='input[name="email"]')],
        mapped_by="regole")
    leaky = RecipeStep(fields=[leaky_rule], advance=Locator(by="role", value="button", name="Avanti"),
                       end_signal="Grazie Lucia, passo 2", fp_strict="vecchia", fp_seq=seq,
                       submit_request="https://ats.example.com/apply?email=lucia.verdi@example.com")
    r = recipe.save_version(db, owner.id, "sito", "lavora.example.it", [leaky], known=known)
    text = json.dumps(db.get(FormRecipe, r.id).steps).lower()  # type: ignore[union-attr]
    assert "lucia" not in text and "verdi" not in text and "333" not in text and "ref=" not in text
    saved = recipe.steps_of(r)[0]
    assert saved.fields[0].options == ["Altro"] and saved.fields[0].locators == [leaky_rule.locators[1]]
    assert saved.fp_seq == ["button|continua come|button|0"] and saved.fp_strict == recipe.seq_hash(saved.fp_seq)
    # un campo o un «Avanti» che si ritrova solo grazie a un valore del profilo: la ricetta si rifiuta
    only_value = leaky_rule.model_copy(update={"locators": [Locator(by="text", value="Lucia Verdi")]})
    for bad in (leaky.model_copy(update={"fields": [only_value]}),
                leaky.model_copy(update={"advance": Locator(by="text", value="Continua come Lucia")}),
                leaky.model_copy(update={"fields": [leaky_rule.model_copy(update={"canonical": "Lucia Verdi"})]})):
        with pytest.raises(ValueError, match="profilo"):
            recipe.save_version(db, owner.id, "sito", "rifiuto.example.it", [bad], known=known)
    assert recipe.current(db, owner.id, "sito", "rifiuto.example.it") is None
    # profilo vuoto: nessun valore da togliere, la ricetta si salva com'è
    assert recipe.steps_of(recipe.save_version(db, owner.id, "sito", "vuoto.example.it", [step()],
                                               known=["", None]))[0].fields == step().fields


def test_learning_is_one_row_per_ats_and_tenant_with_clean_capped_events(db: Session, owner: User) -> None:
    profile = Profile(owner_id=owner.id, name=f"Ricette {uuid.uuid4().hex[:12]}")
    db.add(profile)
    db.commit()
    row = learning.start(db, owner.id, profile.id, "greenhouse", "acmefinta")
    assert learning.start(db, owner.id, profile.id, "greenhouse", "acmefinta").id == row.id
    assert learning.for_key(db, owner.id, "greenhouse", "acmefinta").id == row.id  # type: ignore[union-attr]
    assert learning.for_key(db, owner.id, "greenhouse", "altra") is None
    other = create_random_user(db)
    with pytest.raises(LookupError):  # il profilo di un altro utente non avvia nulla
        learning.start(db, other.id, profile.id, "greenhouse", "altra")
    with pytest.raises(LookupError):  # né si aggiorna la riga di un altro
        learning.update(db, other.id, row.id, status="finita")
    for i in range(learning.MAX_EVENTS + 5):
        row = learning.update(db, owner.id, row.id, event=f"passo {i} https://example.com/a?token=segreto", step=1)
    assert len(row.events) == learning.MAX_EVENTS and row.events[-1]["n"] == learning.MAX_EVENTS + 5
    assert "segreto" not in json.dumps(row.events) and row.step == 1
    with pytest.raises(LookupError):
        learning.update(db, owner.id, uuid.uuid4(), status="finita")


def test_recipes_and_learning_go_away_with_the_user_and_the_profile(db: Session, owner: User) -> None:
    profile = Profile(owner_id=owner.id, name=f"Via {uuid.uuid4().hex[:12]}")
    db.add(profile)
    db.commit()
    recipe_id = recipe.save_version(db, owner.id, "greenhouse", "da-cancellare", [step()]).id
    row_id, owner_id = learning.start(db, owner.id, profile.id, "greenhouse", "da-cancellare").id, owner.id
    db.delete(db.get(Profile, profile.id))
    db.commit()
    db.expunge_all()  # le righe vanno via in CASCADE nel database: niente copie rimaste nella sessione
    assert db.exec(select(learning.FormLearning).where(learning.FormLearning.id == row_id)).first() is None
    assert recipe.current(db, owner_id, "greenhouse", "da-cancellare") is not None  # la ricetta è dell'utente
    db.delete(db.get(User, owner_id))
    db.commit()
    db.expunge_all()
    assert db.exec(select(FormRecipe).where(FormRecipe.id == recipe_id)).first() is None


class _Scope:
    """Pagina finta: registra come si cerca l'elemento e risponde ai localizzatori di riserva come `locators.js`."""

    def __init__(self, fallback: list[dict[str, str]]) -> None:
        self.calls: list[tuple[str, tuple[object, ...], dict[str, object]]] = []
        self.fallback = fallback

    def __getattr__(self, name: str) -> object:
        def call(*args: object, **kw: object) -> object:
            self.calls.append((name, args, kw))
            return self
        return call

    def evaluate(self, js: str) -> list[dict[str, str]]:
        assert js.lstrip().startswith("(el) =>")  # i commenti del file non arrivano a Playwright
        return self.fallback


def test_find_uses_role_label_text_and_css_without_xpath() -> None:
    scope = _Scope([])
    for loc in (Locator(by="role", value="textbox", name="Email *"), Locator(by="label", value="Email *"),
                Locator(by="text", value="Avanti"), Locator(by="css", value='input[name="email"]')):
        locators.find(scope, loc)
    assert scope.calls == [("get_by_role", ("textbox",), {"name": "Email *", "exact": True}),
                           ("get_by_label", ("Email *",), {"exact": True}),
                           ("get_by_text", ("Avanti",), {"exact": True}),
                           ("locator", ('input[name="email"]',), {})]


def test_locators_for_puts_the_role_first_and_drops_values_and_bad_items() -> None:
    page = _Scope([{"by": "label", "value": "Email *"}, {"by": "css", "value": "[ref=e3]"}, {"by": "label"},
                   {"by": "text", "value": "Lucia Verdi"}, {"by": "label", "value": "Email *"}])
    field = FormField(ref="e3", role="textbox", label="Email *", required=True, kind="email")
    assert locators.locators_for(page, field, ["Lucia Verdi"]) == [
        Locator(by="role", value="textbox", name="Email *"), Locator(by="label", value="Email *")]
    unnamed = FormField(ref="e4", role="textbox", label="  ")
    assert locators.locators_for(_Scope([]), unnamed) == []  # nessun nome, nessun localizzatore: nessun errore
