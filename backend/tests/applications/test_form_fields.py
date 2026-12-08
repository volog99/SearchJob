import uuid

import pytest
from sqlmodel import Session, select

from searchjob.applications.forms.fields import FormField, classify, plan_fill
from searchjob.models import User
from searchjob.profiles.answers import upsert_answer
from searchjob.profiles.models import Profile


def _f(label: str, kind: str = "text", required: bool = False, options: list[str] | None = None,
       ref: str | None = None) -> FormField:
    return FormField(ref=ref or f"e{abs(hash(label)) % 1000}", role="textbox", label=label, required=required,
                     options=options or [], kind=kind)


@pytest.mark.parametrize(("label", "kind", "expected"), [
    ("Nome", "text", "nome"), ("First name", "text", "nome"), ("Cognome", "text", "cognome"),
    ("Nome e cognome", "text", "nome_completo"), ("Full name", "text", "nome_completo"),
    ("Last name", "text", "cognome"), ("Indirizzo email", "email", "email"), ("E-mail", "text", "email"),
    ("Numero di cellulare", "tel", "telefono"), ("Phone", "text", "telefono"),
    ("Città di residenza", "text", "citta"), ("Comune", "text", "citta"),
    ("Carica il tuo CV", "file", "cv"), ("Resume/CV", "file", "cv"),
    ("Lettera di presentazione", "file", "lettera"), ("Cover letter", "textarea", "lettera"),
    ("Profilo LinkedIn", "text", "linkedin"),
    ("Ho letto l'informativa sul trattamento dei dati personali", "checkbox", "privacy_consenso"),
    ("Disponibilità a iniziare", "text", "disponibilita"), ("Preavviso", "text", "disponibilita"),
    ("RAL attuale", "text", "ral_attuale"), ("Expected salary", "text", "ral"),
    ("Sei in possesso della patente B?", "radio", "patente"),
    ("Perché vuoi lavorare con noi?", "textarea", "aperta"),
    ("Appartieni alle categorie protette L. 68/99?", "radio", "sensibile"),
    ("Stato civile", "select", "sensibile"), ("Hai figli?", "radio", "sensibile"),
    ("Gender", "select", "sensibile"), ("Data di nascita", "text", "sensibile"),
    ("Codice fiscale", "text", "sensibile"),
    ("Carta d'identità (fronte)", "file", "identita"), ("Passport number", "text", "identita"),
    ("Codice di verifica ricevuto via SMS", "text", "codice"),
    ("Comune di nascita", "text", "sensibile"),
    ("City of birth", "text", "sensibile"),
    ("Città di residenza", "text", "citta"),
])
def test_classify_italian_and_english_labels(label: str, kind: str, expected: str) -> None:
    assert classify(_f(label, kind)) == expected


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="Lucia Verdi",  # type: ignore[union-attr]
                sheet={"basics": {"name": "Lucia Verdi", "email": "lucia.finta@example.com", "phone": "+39 333 0000000",
                                  "location": {"city": "Bergamo"}}},
                contacts={"email": "candidature.finte@example.com"})
    db.add(p)
    db.commit()
    return p


def test_plan_fills_standard_fields_from_profile(db: Session, profile: Profile) -> None:
    fields = [_f("Nome", required=True, ref="e1"), _f("Cognome", required=True, ref="e2"),
              _f("Email", "email", True, ref="e3"), _f("Telefono", "tel", ref="e4"), _f("Città", ref="e5"),
              _f("CV", "file", True, ref="e6"), _f("Accetto l'informativa privacy", "checkbox", True, ref="e7"),
              _f("Iscriviti alla newsletter", "checkbox", ref="e8")]
    plan = plan_fill(db, profile, fields)
    assert plan.values == {"e1": "Lucia", "e2": "Verdi", "e3": "candidature.finte@example.com",
                           "e4": "+393330000000", "e5": "Bergamo", "e7": "true"}
    assert plan.files == {"e6": "cv"} and plan.human == [] and plan.sensitive == [] and plan.open == []


def test_sensitive_never_filled(db: Session, profile: Profile) -> None:
    upsert_answer(db, profile.id, "Appartieni alle categorie protette L. 68/99?", "No")
    fields = [_f("Appartieni alle categorie protette L. 68/99?", "radio", True, ["Sì", "No"], ref="s1"),
              _f("Stato civile", "select", False, ["Celibe", "Coniugato"], ref="s2"),
              _f("Carta d'identità (fronte)", "file", True, ref="s3")]
    plan = plan_fill(db, profile, fields)
    assert plan.values == {} and plan.files == {}
    assert plan.sensitive == ["Appartieni alle categorie protette L. 68/99?", "Stato civile",
                              "Carta d'identità (fronte)"]


def test_answers_bank_reused(db: Session, profile: Profile) -> None:
    upsert_answer(db, profile.id, "Sei in possesso della patente B?", "Sì")
    upsert_answer(db, profile.id, "Perché vuoi lavorare con noi?", "Mi interessa la logistica.")
    fields = [_f("Sei in possesso della patente B?", "radio", True, ["Sì", "No"], ref="p1"),
              _f("Perché vuoi lavorare con noi?", "textarea", True, ref="p2"),
              _f("Quale software gestionale conosci?", "textarea", True, ref="p3"),
              _f("Campo misterioso", "text", True, ref="p4"), _f("Altro campo", "text", False, ref="p5")]
    plan = plan_fill(db, profile, fields)
    assert plan.values == {"p1": "Sì", "p2": "Mi interessa la logistica."}
    assert [f.ref for f in plan.open] == ["p3"] and plan.human == ["Campo misterioso"]


def test_answers_carry_the_ref_of_resolve(db: Session, profile: Profile) -> None:
    """Il piano chiede la risposta a `resolve` (§4.5): il `ref` è quello che legge il cancello (`answer:<id>`)."""
    saved = upsert_answer(db, profile.id, "Disponibilità a iniziare", "Subito")
    plan = plan_fill(db, profile, [_f("Disponibilità a iniziare", "text", True, ref="d1")])
    assert plan.values == {"d1": "Subito"} and plan.origins["d1"] == ("disponibilita", "banca", f"answer:{saved.id}")


def test_in_auto_a_similar_question_is_missing_and_goes_to_the_boss(db: Session, profile: Profile) -> None:
    """Spec §4.5: banca con una domanda simile ma non uguale → `Missing`, nessun invio da solo."""
    from searchjob.profiles import resolve

    upsert_answer(db, profile.id, "Qual è la tua disponibilità a iniziare?", "Fra un mese")
    similar = _f("Qual è la tua disponibilità per iniziare?", "text", True, ref="d1")
    by_hand = plan_fill(db, profile, [similar])  # il clic del capo accetta la somiglianza, citata come tale
    assert by_hand.values == {"d1": "Fra un mese"} and by_hand.origins["d1"][1] == "somiglianza"
    auto = plan_fill(db, profile, [similar], answer=lambda q, k: resolve(db, profile, q, k, auto=True))
    assert auto.values == {} and auto.human == ["Qual è la tua disponibilità per iniziare?"]


def test_open_questions_use_the_answer_function_with_their_kind(db: Session, profile: Profile) -> None:
    """La domanda aperta va alla funzione di risposta (che sa scrivere dalla lettera) con il suo tipo canonico."""
    from searchjob.profiles import Missing, Resolved

    asked: list[tuple[str, str]] = []

    def answer(question: str, kind: str) -> Resolved | Missing:
        asked.append((question, kind))
        return Resolved("Mi interessa il magazzino.", "lettera", "lettera:abc") if kind == "aperta" else Missing(question)

    plan = plan_fill(db, profile, [_f("Perché vuoi lavorare con noi?", "textarea", True, ref="m1"),
                                   _f("Patente posseduta", "text", False, ref="m2")], answer=answer)
    assert asked == [("Perché vuoi lavorare con noi?", "aperta"), ("Patente posseduta", "patente")]
    assert plan.values == {"m1": "Mi interessa il magazzino."} and plan.origins["m1"] == ("aperta", "lettera",
                                                                                          "lettera:abc")
    assert plan.open == [] and plan.human == []


def test_option_not_matching_answer_needs_human(db: Session, profile: Profile) -> None:
    upsert_answer(db, profile.id, "Disponibilità a iniziare", "Subito")
    plan = plan_fill(db, profile, [_f("Disponibilità a iniziare", "select", True, ["1 mese", "3 mesi"], ref="d1")])
    assert plan.values == {} and plan.human == ["Disponibilità a iniziare"]


def test_empty_profile_plan_no_crash(db: Session) -> None:
    owner = db.exec(select(User)).first()
    empty = Profile(owner_id=owner.id, name="")  # type: ignore[union-attr]
    db.add(empty)
    db.commit()
    plan = plan_fill(db, empty, [_f("Nome", required=True, ref="n1"), _f("Email", "email", True, ref="n2"),
                                 _f("Telefono", "tel", False, ref="n3")])
    assert plan.values == {} and plan.human == ["Nome", "Email"]
    assert uuid.UUID(str(empty.id))


def _pre(ref: str, label: str, kind: str = "text", required: bool = False, role: str = "textbox") -> FormField:
    return FormField(ref=ref, role=role, label=label, required=required, kind=kind, prefilled=True)


def test_prefilled_fields_without_a_value_are_left_as_they_are(db: Session) -> None:
    # profilo vuoto: telefono obbligatorio preso dal CV, nota facoltativa scritta dall'ATS, CV già caricato
    owner = db.exec(select(User)).first()
    empty = Profile(owner_id=owner.id, name="")  # type: ignore[union-attr]
    db.add(empty)
    db.commit()
    plan = plan_fill(db, empty, [_pre("p1", "Telefono", "tel", True), _pre("p2", "Note per il recruiter", "textarea"),
                                 _pre("p3", "Carica il CV", "file", True, role="button"), _f("Nome", ref="p4"),
                                 _f("Email", "email", True, ref="p5")])
    assert plan.values == {} and plan.files == {} and plan.open == [] and plan.human == ["Email"]


def test_prefilled_field_with_a_profile_value_is_checked_against_the_profile(db: Session, profile: Profile) -> None:
    plan = plan_fill(db, profile, [_pre("q1", "Telefono", "tel", True), _pre("q2", "Data di nascita")])
    assert plan.values == {"q1": "+393330000000"}  # il valore del profilo, non quello scritto dall ATS
    assert plan.sensitive == ["Data di nascita"]  # un dato sensibile scritto dall'ATS resta da guardare a mano


def test_full_name_and_strict_option_pick(db: Session, profile: Profile) -> None:
    from searchjob.applications.forms.fields import _pick
    plan = plan_fill(db, profile, [_f("Nome e cognome", required=True, ref="e1")])
    assert plan.values == {"e1": "Lucia Verdi"}
    assert _pick(["Sì", "No"], "Immediata, non ho preavviso") is None  # «no» dentro «non» non conta
    assert _pick(["", "Milano", "Roma"], "Torino") is None  # l'opzione vuota non è una risposta
    assert _pick(["Sì, subito", "No"], "Sì") == "Sì, subito"  # parola intera all'inizio dell'opzione


def test_required_consent_as_choice(db: Session, profile: Profile) -> None:
    radio = _f("Consenso al trattamento dei dati", "radio", True, ["Acconsento", "Non acconsento"], ref="e1")
    select = _f("Informativa privacy", "select", True, ["", "No", "Sì, accetto"], ref="e2")
    odd = _f("Privacy", "select", True, ["Opzione A", "Opzione B"], ref="e3")
    plan = plan_fill(db, profile, [radio, select, odd])
    assert plan.values == {"e1": "Acconsento", "e2": "Sì, accetto"}  # mai «true» su un menu o una scelta
    assert plan.human == ["Privacy"]  # nessuna opzione chiara: decide l'utente


def test_a_learned_recipe_answers_the_consent_with_the_same_fixed_rule() -> None:
    """Riesecuzione (I11): il consenso obbligatorio della ricetta ha lo stesso «sì» della prima corsa e non chiede
    nulla; un consenso facoltativo o senza un «sì» chiaro non si compila da solo (falso positivo)."""
    from searchjob.applications.forms import replay
    from searchjob.applications.forms.recipe import FieldRule, Locator
    from searchjob.profiles import Missing

    def rule(kind: str, required: bool, options: list[str] | None = None) -> FieldRule:
        return FieldRule(canonical="Accetto l'informativa privacy", role="checkbox", name="Accetto l'informativa "
                         "privacy", kind=kind, required=required, options=options or [],
                         locators=[Locator(by="label", value="Accetto")], mapped_by="regole")

    asked: list[str] = []

    def answer(question: str, kind: str) -> Missing:
        asked.append(question)
        return Missing(question)

    box, choice = (replay._value(rule("checkbox", True), {}, {}, answer),
                   replay._value(rule("radio", True, ["Acconsento", "Non acconsento"]), {}, {}, answer))
    assert isinstance(box, tuple) and isinstance(choice, tuple)
    assert (box[0], box[1].canonical, box[1].source, box[1].ref) == ("true", "privacy_consenso", "profilo", "consenso")
    assert choice[0] == "Acconsento"
    assert isinstance(replay._value(rule("select", True, ["Opzione A", "Opzione B"]), {}, {}, answer), Missing)
    assert isinstance(replay._value(rule("checkbox", False), {}, {}, answer), Missing)
    assert asked == []  # il consenso non va mai nella banca risposte
