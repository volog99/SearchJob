"""I6: compilazione dei widget su pagine finte (spec 2026-12-07 §5 «Widget», §13)."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from searchjob.applications.forms import widgets
from searchjob.applications.forms.widgets import fill_widget, match_option


@pytest.mark.parametrize(("options", "value", "expected"), [
    (["Sì", "No"], "si", "Sì"),
    (["Female", "Male"], "male", "Male"),
    (["Bachelor's degree", "Master's degree"], "Bachelors", "Bachelor's degree"),
    (["B1 - base", "B2 - intermedio"], "B2", "B2 - intermedio"),
    (["Lombardia", "Piemonte"], "Milano, Lombardia", "Lombardia"),
    # incerto o contrario: non si sceglie
    (["Laurea triennale", "Laurea magistrale"], "Laurea", None),
    (["Non disponibile", "Da concordare"], "disponibile", None),
    (["Java", "Python"], "nessuna esperienza con Java", None),
    (["Non lo so", "Forse"], "Sì", None),
    (["Laurea triennale"], "Laurea magistrale", None),
    (["1,5 anni", "10 anni"], "5", None),
    (["Female"], "male", None),
    (["Irlanda del Nord", "Francia"], "Irlanda", None),
    (["Guinea-Bissau"], "Guinea", None),
    (["Congo, Repubblica Democratica"], "Congo", None),
    (["South Sudan"], "Sudan", None),
    (["Sì, ho la patente", "No"], "sì", "Sì, ho la patente"),
    (["Meno di 3 anni", "Da 3 a 5"], "3 anni", None),
    (["Oltre 5 anni"], "5 anni", None),
    (["More than 5 years"], "less than 5 years", None),
    (["5 anni+"], "5 anni", None),
    (["Irlanda", "Francia"], "Irlanda del Nord", None),
    (["I dont have a licence", "Other"], "have a licence", None),
    (["Ich habe kein Auto"], "Auto", None),
    (["Nicht verfügbar"], "verfügbar", None),
    (["Sì", "No"], "", None),
])
def test_match_option(options: list[str], value: str, expected: str | None) -> None:
    assert match_option(options, value) == expected


@pytest.fixture
def page(browser: Any) -> Iterator[Any]:
    p = browser.new_page()
    p.set_default_timeout(3000)
    yield p
    p.close()


def _open(page: Any, server: str, name: str) -> None:
    page.goto(f"{server}/widgets/{name}.html")


def test_select_picks_and_rereads(page: Any, server: str) -> None:
    _open(page, server, "select")
    done = fill_widget(page.locator("#reg"), "select", "piemonte")
    assert done.ok and done.readback == "Piemonte" and page.locator("#reg").input_value() == "2"
    assert not fill_widget(page.locator("#reg"), "select", "Sicilia").ok
    assert not fill_widget(page.locator("#reg"), "select", "Scegli").ok  # il segnaposto non è una risposta
    assert not fill_widget(page.locator("#rim"), "select", "Lombardia").ok  # la pagina non l'ha tenuta


def test_combobox_types_chooses_and_rereads(page: Any, server: str) -> None:
    _open(page, server, "combobox")
    done = fill_widget(page.locator("#city"), "combobox", "Milano")
    assert done.ok and done.readback == "Milano" and page.locator("#chosen").inner_text() == "Milano"
    assert fill_widget(page.locator("#city"), "combobox", "Torino, Piemonte").readback == "Torino"  # elenco intero
    missing = fill_widget(page.locator("#city"), "combobox", "Napoli")
    assert not missing.ok and page.locator("#city").input_value() == ""  # niente testo libero lasciato lì
    assert not fill_widget(page.locator("#dead"), "combobox", "Roma").ok


def test_combobox_inside_an_iframe(page: Any, server: str) -> None:
    _open(page, server, "iframe")
    frame = page.frame_locator("#f")
    assert fill_widget(frame.locator("#city"), "combobox", "Monza").ok
    assert frame.locator("#chosen").inner_text() == "Monza"


@pytest.mark.parametrize(("selector", "written"), [("#native", "2027-03-04"), ("#us", "03/04/2027"),
                                                   ("#it", "04-03-2027"), ("#bare", "04/03/2027")])
def test_date_format(page: Any, server: str, selector: str, written: str) -> None:
    _open(page, server, "date")
    for value in ("2027-03-04", "04/03/2027"):
        assert fill_widget(page.locator(selector), "date", value).ok
        assert page.locator(selector).input_value() == written


def test_date_that_cannot_be_written_goes_to_the_boss(page: Any, server: str) -> None:
    _open(page, server, "date")
    for selector, value in (("#locked", "2027-03-04"), ("#eats", "2027-03-04"), ("#bare", "da subito"),
                            ("#bare", "2027-02-30")):
        result = fill_widget(page.locator(selector), "date", value)
        assert not result.ok and result.reason
    page.evaluate("document.documentElement.lang = ''")
    assert not fill_widget(page.locator("#bare"), "date", "2027-03-04").ok  # formato ignoto: non si indovina


def test_combobox_that_only_keeps_the_typed_text_is_not_done(page: Any, server: str) -> None:
    _open(page, server, "combobox")
    result = fill_widget(page.locator("#keeps"), "combobox", "Roma")
    assert not result.ok and page.locator("#keeps").input_value() == ""
    done = fill_widget(page.locator("#hidden"), "combobox", "Roma")  # il valore finisce nel campo nascosto
    assert done.ok and page.locator("#hidden-value").input_value() == "Roma"
    assert fill_widget(page.locator("#aria"), "combobox", "Roma").ok  # l'opzione risulta selezionata


@pytest.mark.parametrize("kind", ["text", "checkbox", "combobox", "date", "select", "file"])
def test_never_clicks_a_submit_button(page: Any, server: str, kind: widgets.WidgetKind, tmp_path: Path) -> None:
    _open(page, server, "file")
    cv = tmp_path / "cv-finto.pdf"
    cv.write_bytes(b"finto")
    for button in ("#send", "#implicit", "#implicit span"):
        assert not fill_widget(page.locator(button), kind, str(cv) if kind == "file" else "sì").ok
    assert page.title() != "INVIATO"


def test_combobox_option_that_submits_is_not_clicked(page: Any, server: str) -> None:
    _open(page, server, "combobox")
    assert not fill_widget(page.locator("#trapcombo"), "combobox", "Roma").ok
    assert page.title() != "INVIATO"


def test_generic_english_date_goes_to_the_boss(page: Any, server: str) -> None:
    _open(page, server, "date")
    page.evaluate("document.documentElement.lang = 'en'")
    assert not fill_widget(page.locator("#bare"), "date", "2027-03-04").ok
    page.evaluate("document.documentElement.lang = 'en-US'")
    assert fill_widget(page.locator("#bare"), "date", "2027-03-04").readback == "03/04/2027"


def test_file_upload_direct_and_through_chooser(page: Any, server: str, tmp_path: Path) -> None:
    _open(page, server, "file")
    cv = tmp_path / "cv-finto.pdf"
    cv.write_bytes(b"%PDF-1.4 finto")
    for selector in ("#cv", "#pick"):
        done = fill_widget(page.locator(selector), "file", str(cv))
        assert done.ok and done.readback == "cv-finto.pdf", done
    assert page.locator("#shown").inner_text() == "cv-finto.pdf"
    page.evaluate("document.querySelector('#shown').textContent = ''")
    assert not fill_widget(page.locator("#refuse"), "file", str(cv)).ok
    assert not fill_widget(page.locator("#cv"), "file", str(tmp_path / "manca.pdf")).ok
    for button in ("#send", "#implicit"):  # un pulsante che invia il modulo non si clicca mai
        assert not fill_widget(page.locator(button), "file", str(cv)).ok
    assert page.title() != "INVIATO"


def test_checkbox_native_and_hidden_behind_label(page: Any, server: str) -> None:
    _open(page, server, "checkbox")
    for selector in ("#plain", "#styled"):
        assert fill_widget(page.locator(selector), "checkbox", "Sì").ok and page.locator(selector).is_checked()
        assert fill_widget(page.locator(selector), "checkbox", "no").ok and not page.locator(selector).is_checked()
    assert not fill_widget(page.locator("#plain"), "checkbox", "forse").ok


@pytest.mark.parametrize(("first", "question", "labels"), [
    ("input[name=patente]", "Hai la patente B?", ["Sì", "No"]),
    ("input[name=turni]", "Turni che puoi fare", ["Giorno", "Notte"]),
    ("input[name=senza]", None, ["A", "B"]),  # la domanda di un altro gruppo non si prende
    ("[role=radio]", "Preferisci il lavoro da remoto?", ["Da remoto", "In sede"]),
])
def test_group_question_and_one_locator_per_option(page: Any, server: str, first: str, question: str | None,
                                                   labels: list[str]) -> None:
    _open(page, server, "checkbox")
    group = widgets.read_group(page.locator(first).first)
    assert group.question == question and [o.label for o in group.options] == labels
    for option in group.options:
        assert option.selector and page.locator(option.selector).count() == 1
    last = page.locator(group.options[-1].selector or "")
    assert fill_widget(last, "checkbox", "sì").ok and last.is_checked()


def test_text_overwrites_the_ats_prefill_and_rereads(page: Any, server: str) -> None:
    _open(page, server, "text")
    assert fill_widget(page.locator("#name"), "text", "Mario Finto").readback == "Mario Finto"
    assert fill_widget(page.locator("#tel"), "text", "+39 000 1112223").ok  # il sito toglie spazi e «+»
    assert not fill_widget(page.locator("#short"), "text", "Mario").ok


@pytest.mark.parametrize(("selector", "kind"), [("#hp1", "text"), ("#hp2", "text"), ("#hp3", "text"),
                                                ("#hp4", "checkbox"),
                                                ("#hp5", "text"), ("#hp6", "text"), ("#hp7", "text"),
                                                ("#hp8", "checkbox"), ("#hp9", "combobox")])
def test_trap_fields_are_left_empty(page: Any, server: str, selector: str, kind: widgets.WidgetKind) -> None:
    _open(page, server, "text")
    assert widgets.is_trap(page.locator(selector))
    result = fill_widget(page.locator(selector), kind, "sì")
    assert not result.ok and result.reason == "Campo nascosto: controllalo tu"
    assert page.locator(selector).evaluate("e => e.type === 'checkbox' ? !e.checked : e.value === ''")


def test_real_fields_are_not_traps(page: Any, server: str) -> None:
    _open(page, server, "checkbox")
    assert not widgets.is_trap(page.locator("#styled")) and not widgets.is_trap(page.locator("#plain"))
    _open(page, server, "text")
    assert not widgets.is_trap(page.locator("#name"))
    assert not widgets.is_trap(page.locator("#sr-box"))  # casella sr-only con l'etichetta in vista
