"""Impronta del passo e metrica della deriva (spec invio automatico §5): i cinque esempi e i casi limite."""

from searchjob.applications.forms.drift import (
    Element,
    compare,
    elements,
    entry,
    fingerprint,
    normalize_name,
)
from searchjob.applications.forms.fields import FormField
from searchjob.applications.forms.snapshot import Snapshot, _parse

# Un passo di 6 elementi, in ordine di documento
STEP = [Element("textbox", "Nome *", "text", True), Element("textbox", "Cognome *", "text", True),
        Element("textbox", "Email *", "email", True), Element("button", "Carica il CV", "file", True),
        Element("textbox", "Telefono", "tel", False), Element("button", "Avanti", "button", False)]


def seq(items: list[Element]) -> list[str]:
    return fingerprint(items)[1]


def test_css_class_changed_gives_the_same_fingerprint() -> None:
    # il CSS non entra mai: gli stessi elementi danno la stessa impronta, anche con nomi scritti in modo diverso
    same = [e._replace(name=e.name.upper().replace(" *", "*  ")) for e in STEP]
    assert fingerprint(same) == fingerprint(STEP)
    assert compare(seq(STEP), seq(same)).verdict == "uguale"


def test_phone_moved_under_email_is_one_difference_and_is_repaired() -> None:
    moved = [STEP[0], STEP[1], STEP[2], STEP[4], STEP[3], STEP[5]]
    assert fingerprint(moved)[0] != fingerprint(STEP)[0]
    assert compare(seq(STEP), seq(moved)).verdict == "riparare"


def test_one_optional_field_more_is_repaired() -> None:
    more = [*STEP[:5], Element("textbox", "Sito web", "text", False), STEP[5]]
    assert compare(seq(STEP), seq(more)).verdict == "riparare"


def test_one_required_field_more_needs_relearning() -> None:
    more = [*STEP[:5], Element("textbox", "Patente *", "text", True), STEP[5]]
    assert compare(seq(STEP), seq(more)).verdict == "reimparare"


def test_two_renamed_labels_need_relearning() -> None:
    renamed = [STEP[0], STEP[1], STEP[2], STEP[3], Element("textbox", "Cellulare", "tel", False),
               Element("button", "Continua", "button", False)]
    assert compare(seq(STEP), seq(renamed)).verdict == "reimparare"


def test_one_renamed_optional_label_is_repaired_but_a_renamed_required_one_is_not() -> None:
    optional = [*STEP[:4], Element("textbox", "Cellulare", "tel", False), STEP[5]]
    required = [Element("textbox", "Il tuo nome *", "text", True), *STEP[1:]]
    assert compare(seq(STEP), seq(optional)).verdict == "riparare"
    assert compare(seq(STEP), seq(required)).verdict == "reimparare"  # obbligatorio nuovo: prudente


def test_optional_field_that_becomes_required_needs_relearning() -> None:
    now_required = [*STEP[:4], STEP[4]._replace(required=True), STEP[5]]
    assert compare(seq(STEP), seq(now_required)).verdict == "reimparare"


def test_a_removed_field_is_repaired() -> None:
    assert compare(seq(STEP), seq([*STEP[:4], STEP[5]])).verdict == "riparare"


def test_two_moved_or_a_move_plus_an_addition_need_relearning() -> None:
    two_moved = [STEP[1], STEP[0], STEP[2], STEP[4], STEP[3], STEP[5]]
    assert compare(seq(STEP), seq(two_moved)).verdict == "reimparare"
    moved_and_added = [STEP[0], STEP[1], STEP[2], STEP[4], STEP[3], Element("textbox", "Sito", "text", False),
                       STEP[5]]
    assert compare(seq(STEP), seq(moved_and_added)).verdict == "reimparare"


def test_empty_steps_do_not_break() -> None:
    assert fingerprint([]) == fingerprint([])
    assert compare([], []).verdict == "uguale"
    assert compare([], seq([STEP[4]])).verdict == "riparare"
    assert compare([], seq([STEP[0]])).verdict == "reimparare"


def test_values_never_enter_the_fingerprint() -> None:
    # pulsanti che salutano l'utente o mostrano l'email: i valori del profilo e i contatti si tolgono
    a = [Element("button", "Continua come Lucia Verdi", "button", False),
         Element("textbox", "Email (lucia.verdi@example.com)", "email", True),
         Element("button", "Richiama al 333 000 0000", "button", False)]
    b = [Element("button", "Continua come Marco Neri", "button", False),
         Element("textbox", "Email (marco.neri@example.com)", "email", True),
         Element("button", "Richiama al 347 111 1111", "button", False)]
    fp_a = fingerprint(a, known=["Lucia", "Verdi", "Lucia Verdi"])
    fp_b = fingerprint(b, known=["Marco Neri", "Marco", "Neri"])
    assert fp_a == fp_b
    text = " ".join(fp_a[1]).lower()
    assert "lucia" not in text and "verdi" not in text and "example" not in text and "333" not in text


def test_known_values_that_are_empty_or_too_short_change_nothing() -> None:
    # profilo vuoto: nessun valore da togliere, nessun errore
    assert fingerprint(STEP, known=["", " ", "a", None]) == fingerprint(STEP)  # type: ignore[list-item]


def test_known_value_inside_a_word_is_not_removed() -> None:
    # falso positivo: «Ada» (nome) non deve mangiare «Adatto», né «Neri» il campo «Generico»
    assert normalize_name("Adatto al ruolo?", known=["Ada"]) == "adatto al ruolo?"
    assert normalize_name("Generico", known=["Neri"]) == "generico"


def test_compare_returns_the_difference() -> None:
    moved = compare(seq(STEP), seq([STEP[0], STEP[1], STEP[4], STEP[2], STEP[3], STEP[5]]))
    assert moved.verdict == "riparare"
    assert (moved.added, moved.removed, moved.moved) == ([], [], ["textbox|telefono|tel|0"])
    renamed = compare(seq(STEP), seq([*STEP[:4], Element("textbox", "Cellulare", "tel", False), STEP[5]]))
    assert (renamed.added, renamed.removed, renamed.moved) == (["textbox|cellulare|tel|0"],
                                                               ["textbox|telefono|tel|0"], [])
    assert compare(seq(STEP), seq(STEP)) == ("uguale", [], [], [])


def test_duplicate_entries_never_allow_a_repair() -> None:
    # due «Telefono» uguali: non si sa quale sia quale, si reimpara (fail closed)
    twice = [*STEP[:5], STEP[4], STEP[5]]
    assert compare(seq(STEP), seq(twice)).verdict == "reimparare"
    assert compare(seq(twice), seq([*twice[:6]])).verdict == "reimparare"
    assert compare(seq(twice), seq(twice)).verdict == "uguale"


def test_entry_is_the_normalized_item_of_fp_seq() -> None:
    assert entry(Element("textbox", "Email (lucia.verdi@example.com) *", "email", True)) == "textbox|email|email|1"
    assert entry(Element("button", "Continua come Lucia", "button", False), ["Lucia"]) == "button|continua come|button|0"
    assert [entry(e) for e in STEP] == seq(STEP)


def test_a_prefilled_field_stays_in_the_snapshot_without_its_value() -> None:
    nodes = _parse('- textbox "Nome *" [ref=e3]: Lucia\n- textbox "Email" [ref=e4]\n- group "Sesso" [ref=e5]:\n'
                   '- paragraph [ref=e6]: Ciao Lucia')
    assert [(n["role"], n["name"], n["ref"]) for n in nodes] == [
        ("textbox", "Nome *", "e3"), ("textbox", "Email", "e4"), ("group", "Sesso", "e5"), ("paragraph", "", "e6")]


def test_refs_with_the_frame_prefix_are_read() -> None:
    # dopo una navigazione nella stessa pagina Playwright numera i riferimenti come `f1e3`: prima sparivano tutti
    nodes = _parse('- textbox "Nome *" [ref=f1e3]\n- button "Avanti" [ref=f12e40]')
    assert [n["ref"] for n in nodes] == ["f1e3", "f12e40"]


def test_elements_follow_document_order_of_fields_and_buttons() -> None:
    snap = Snapshot(fields=[FormField(ref="e2", role="textbox", label="Email", required=True, kind="email"),
                            FormField(ref="e4", role="textbox", label="Note")],
                    buttons={"Carica": "e3", "Avanti": "e5"}, order=["e2", "e3", "e4", "e5"])
    assert [e.name for e in elements(snap)] == ["Email", "Carica", "Note", "Avanti"]
    old = Snapshot(fields=snap.fields, buttons=snap.buttons)  # senza ordine: prima i campi, poi i pulsanti
    assert [e.name for e in elements(old)] == ["Email", "Note", "Carica", "Avanti"]
