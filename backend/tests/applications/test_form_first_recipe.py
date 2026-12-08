"""Prima ricetta di un modulo (spec invio automatico §4.3, §5): dalla corsa riuscita di `fill_form` nasce la ricetta
`nuova` dell'azienda, con la sola struttura vista prima di compilare. Strutture finte, nessun browser."""

import json
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from sqlmodel import Session, delete, select

from searchjob.applications.forms import first_recipe, recipe, relearn
from searchjob.applications.forms.drift import Element, entry
from searchjob.applications.forms.fields import FormField
from searchjob.applications.forms.recipe import Locator
from searchjob.core.config import settings
from searchjob.models import User
from searchjob.profiles.models import Profile

SITE = "lavora.ditta-finta.example"
KNOWN = ["Lucia", "Verdi", "lucia.verdi@example.com", "+393331234567"]
ANSWER = "Mi piace organizzare il magazzino"


def _field(label: str, *, required: bool = True, kind: str = "text", options: list[str] | None = None,
           role: str = "textbox") -> FormField:
    return FormField(ref="e1", role=role, label=label, required=required, kind=kind, options=options or [])


def _seen(*fields: FormField, buttons: tuple[str, ...] = ("Avanti",), submit: str | None = None,
          located: bool = True) -> relearn.Seen:
    return relearn.Seen(
        items=[*(Element(f.role, f.label, f.kind, f.required) for f in fields),
               *(Element("button", b, "button", False) for b in buttons)],
        fields=[(f, [Locator(by="role", value=f.role, name=f.label), Locator(by="css", value=f"#c{i}")]
                 if located else []) for i, f in enumerate(fields)],
        buttons=list(buttons), submit=submit)


def _two_steps(*, button: str = "Non sei Lucia Verdi?") -> list[relearn.Seen | None]:
    return [_seen(_field("Nome *"), _field("Email *", kind="email"), _field("Telefono", required=False, kind="tel"),
                  buttons=("Avanti", button)),
            _seen(_field("Perché vuoi lavorare con noi? *", kind="textarea"), _field("Carica il CV", kind="file",
                                                                                        role="button"),
                  buttons=("Invia candidatura",), submit="Invia candidatura")]


# ciò che la corsa di `fill_form` ha scritto (etichetta → valore), come `FormResult.filled`
FILLED = {"Nome *": "Lucia", "Email *": KNOWN[2], "Telefono": KNOWN[3], "Perché vuoi lavorare con noi? *": ANSWER,
          "Carica il CV": "cv", "Data di inizio *": "Subito"}


@pytest.fixture()
def owner(db: Session) -> Iterator[Any]:
    user = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    db.exec(delete(recipe.FormRecipe))  # nemmeno quelle lasciate da altri test
    db.commit()
    yield user.id
    db.exec(delete(recipe.FormRecipe))  # le ricette sono dell'utente dei test
    db.commit()


def test_one_step_per_click_with_the_canonical_names_and_the_buttons_clicked() -> None:
    steps = first_recipe.first_steps(_two_steps(), KNOWN, filled=FILLED)
    assert steps is not None and len(steps) == 2
    first, last = steps
    assert [(f.canonical, f.mapped_by) for f in first.fields] == [("nome", "regole"), ("email", "regole"),
                                                                  ("telefono", "regole")]
    assert first.advance == Locator(by="role", value="button", name="Avanti")
    assert last.advance == Locator(by="role", value="button", name="Invia candidatura")
    assert [(f.canonical, f.mapped_by) for f in last.fields] == [("Perché vuoi lavorare con noi? *", "banca"),
                                                                 ("cv", "regole")]
    assert all(s.commits_on_advance for s in steps)  # prudente finché due corse non dimostrano il contrario
    # l'impronta è quella che `replay` calcolerà alla corsa dopo, con gli stessi valori noti
    assert first.fp_strict == recipe.step_fingerprint(_two_steps()[0].items, KNOWN)[0]  # type: ignore[union-attr]
    assert first.fields[0].key == entry(Element("textbox", "Nome *", "text", True), KNOWN)


@pytest.mark.parametrize("seen", [
    [],  # nessun passo visto
    [_seen(_field("Nome *")), _seen(_field("Nome *"), submit="Avanti")],  # pagina ferma: «Avanti» non è andato avanti
    [_seen(_field("Nome *"), located=False, buttons=("Invia",), submit="Invia")],  # obbligatorio senza localizzatori
    [_seen(_field("Nome *"), buttons=("Invia", "Invia e salva"), submit=None)],  # invio non certo
    [_seen(_field("Nome *"), buttons=("Salta",)), _seen(_field("Email *"), buttons=("Invia",), submit="Invia")],
    [_seen(_field("Nome *"), buttons=("Avanti",)), None],  # un passo che non si è lasciato leggere
])
def test_a_run_that_is_not_enough_to_replay_gives_no_recipe(seen: list[relearn.Seen | None]) -> None:
    assert first_recipe.first_steps(seen, KNOWN, filled=FILLED) is None


def test_optional_fields_without_locators_or_unknown_are_left_out() -> None:
    seen = _seen(_field("Nome *"), _field("Telefono", required=False, kind="tel"), _field("Codice promo", required=False),
                 buttons=("Invia",), submit="Invia")
    seen.fields[1] = (seen.fields[1][0], [])  # il telefono facoltativo non si lascia ritrovare
    steps = first_recipe.first_steps([seen], KNOWN, filled=FILLED)
    assert steps is not None and [f.canonical for f in steps[0].fields] == ["nome"]  # «Codice promo»: sconosciuto


def test_the_first_recipe_is_new_prudent_and_without_any_value(db: Session, owner: Any) -> None:
    extra = [*KNOWN, ANSWER]
    seen = _two_steps()
    question, found = seen[1].fields[0]  # type: ignore[union-attr]
    seen[1].fields[0] = (question, [*found, Locator(by="text", value=f"Bozza: {ANSWER}")])  # type: ignore[union-attr]
    row = first_recipe.save_first(db, owner, "sito", SITE, seen, KNOWN, extra, filled=FILLED)
    assert row is not None and row.status == "nuova" and row.version == 1 and row.previous_id is None
    dump = json.dumps(row.steps, ensure_ascii=False).casefold()
    for value in extra:
        assert value.casefold() not in dump
    assert recipe.pending_mapping(row) == []  # solo regole e banca: nessun campo da confermare


def test_an_empty_profile_still_saves_the_structure(db: Session, owner: Any) -> None:
    seen = _two_steps(button="Esci")
    row = first_recipe.save_first(db, owner, "sito", SITE, seen, [], [], filled=FILLED)
    assert row is not None and len(row.steps) == 2


def test_a_recipe_in_use_or_waiting_for_the_capo_is_never_replaced(db: Session, owner: Any) -> None:
    first = first_recipe.save_first(db, owner, "sito", SITE, _two_steps(), KNOWN, [], filled=FILLED)
    assert first is not None
    assert first_recipe.save_first(db, owner, "sito", SITE, _two_steps(), KNOWN, [], filled=FILLED) is None
    recipe.mark_relearn(db, owner, first.id)
    again = first_recipe.save_first(db, owner, "sito", SITE, _two_steps(), KNOWN, [], filled=FILLED)
    assert again is not None and again.version == 2 and again.previous_id == first.id and again.status == "nuova"


def test_a_written_answer_inside_the_structure_refuses_the_recipe(db: Session, owner: Any) -> None:
    """Un valore scritto che compare nella struttura (qui il nome di un pulsante) cambierebbe l'impronta tra una corsa
    e l'altra: la ricetta non si salva, e nessun valore finisce nel database."""
    seen = _two_steps(button=f"Salva «{ANSWER}»")
    assert first_recipe.save_first(db, owner, "sito", SITE, seen, KNOWN, [ANSWER], filled=FILLED) is None
    assert recipe.current(db, owner, "sito", SITE) is None


def test_written_values_keep_only_free_text() -> None:
    seen = [_seen(_field("Nome *"), _field("Disponibilità", kind="select", options=["Subito", "Un mese"]),
                  _field("Privacy *", kind="checkbox", role="checkbox"), buttons=("Avanti",)),
            _seen(_field("Perché noi? *", kind="textarea"), _field("CV", kind="file", role="button"),
                  buttons=("Invia",), submit="Invia")]
    filled = {"Nome *": "Lucia", "Disponibilità": "Subito", "Privacy *": "true", "Perché noi? *": ANSWER, "CV": "cv",
              "Patente": "B"}
    assert first_recipe.written_values(seen, filled) == ["Lucia", ANSWER]


def test_optional_fields_left_empty_in_the_run_stay_out_of_the_recipe() -> None:
    """Il telefono facoltativo non scritto in questa corsa non entra: nessuno sa se si ritrova o come si compila."""
    filled = {k: v for k, v in FILLED.items() if k != "Telefono"}
    steps = first_recipe.first_steps(_two_steps(), KNOWN, filled=filled)
    assert steps is not None and [f.canonical for f in steps[0].fields] == ["nome", "email"]
    assert [f.canonical for f in steps[1].fields] == ["Perché vuoi lavorare con noi? *", "cv"]  # obbligatori e file


def _profile(name: str) -> Profile:
    return Profile(owner_id=uuid.uuid4(), name=name, sheet={"basics": {"name": name, "email": "anna.dm@example.com"}})


def test_refusal_values_are_whole_values_and_long_name_words_only() -> None:
    values = first_recipe.refusal_values(_profile("Anna Di Marco"))
    assert "Anna Di Marco" in values and "anna.dm@example.com" in values
    assert "Marco" in values and "Anna" in values
    assert "Di" not in values  # una particella del cognome non è un dato
    other = first_recipe.refusal_values(_profile("Anna Della Li"))
    assert "Anna Della Li" in other and "Anna" in other
    assert "Della" not in other  # particella lunga: «Ufficio della logistica» resta com'è
    assert "Li" not in other  # parola corta: resta solo dentro il valore intero
    assert first_recipe.refusal_values(Profile(owner_id=uuid.uuid4(), name="", sheet={})) == []  # profilo vuoto


def test_name_particles_never_block_the_recipe(db: Session, owner: Any) -> None:
    """«Data di inizio» contiene «di» come «Anna Di Marco»: la ricetta si salva lo stesso."""
    profile = _profile("Anna Di Marco")
    known = ["Anna", "Di Marco", "anna.dm@example.com"]  # i valori di `replay` (nome e cognome interi)
    seen = [_seen(_field("Nome *"), _field("Data di inizio *"), buttons=("Invia",), submit="Invia")]
    row = first_recipe.save_first(db, owner, "sito", SITE, seen, known, first_recipe.refusal_values(profile),
                                  filled=FILLED | {"Nome *": "Anna"})
    assert row is not None and "data di inizio" in json.dumps(row.steps, ensure_ascii=False).casefold()


def test_a_long_name_word_inside_the_structure_refuses_the_recipe(db: Session, owner: Any) -> None:
    profile = _profile("Anna Di Marco")
    seen = [_seen(_field("Nome *"), buttons=("Non sei Marco?", "Invia"), submit="Invia")]
    assert first_recipe.save_first(db, owner, "sito", SITE, seen, ["Anna", "Di Marco"],
                                   first_recipe.refusal_values(profile), filled={"Nome *": "Anna"}) is None
    assert recipe.current(db, owner, "sito", SITE) is None
