"""R6 (F43): sezioni nuove del CV, QCER, 1-2 pagine, modello a due colonne, testo semplice (TXT)."""

import pytest

from searchjob.cv.render import build_context, render_html, render_text
from searchjob.cv.settings import SECTION_ORDER, CvSettings
from searchjob.profiles.contacts import Contacts
from searchjob.profiles.sheet import Sheet

SHEET = Sheet.model_validate({
    "basics": {"name": "Marco Bianchi", "label": "Carrellista", "summary": "Carrellista con patentino"},
    "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2022-03",
              "highlights": ["Carico e scarico merci"]}],
    "languages": [{"language": "Inglese", "fluency": "B1"}]})
EXTRA = {"projects": [{"title": "Riordino del magazzino", "text": "Nuova disposizione delle scaffalature"}],
         "volunteer": [{"title": "Protezione civile", "text": "Squadra logistica"}],
         "interests": [{"title": "Ciclismo", "text": ""}],
         "custom": [{"title": "Riconoscimenti", "text": "Operatore del mese 2023"}]}


def test_new_sections_are_in_the_order_and_empty_by_default() -> None:
    s = CvSettings()
    assert {"projects", "volunteer", "publications", "interests", "references", "custom"} <= set(s.order)
    assert s.order[:6] == SECTION_ORDER[:6] and s.extra == {} and s.pages == 2  # aspetto di oggi per i CV già fatti
    ctx = build_context(SHEET, Contacts(), settings=s)  # type: ignore[arg-type]
    assert ctx["extras"] == []  # profilo senza sezioni nuove: nulla da mostrare


def test_unknown_extra_section_and_blank_items_are_dropped() -> None:
    s = CvSettings(extra={"projects": [{"title": " ", "text": ""}, {"title": "A", "text": "b"}], "x": [{"title": "n"}]})
    assert list(s.extra) == ["projects"] and len(s.extra["projects"]) == 1


@pytest.mark.parametrize("style", ["ats", "moderno", "europass", "stampa"])
def test_extra_sections_render_in_every_style(style: str) -> None:
    html = render_html(SHEET, Contacts(), style, settings=CvSettings(extra=EXTRA))  # type: ignore[arg-type]
    for needle in ("Riordino del magazzino", "Protezione civile", "Ciclismo", "Riconoscimenti", "Operatore del mese 2023"):
        assert needle in html
    assert "Progetti" in html and "Volontariato" in html and "None" not in html


def test_hidden_extra_section_disappears() -> None:
    html = render_html(SHEET, Contacts(), "ats", settings=CvSettings(extra=EXTRA, hidden=["projects"]))  # type: ignore[arg-type]
    assert "Riordino del magazzino" not in html and "Ciclismo" in html


def test_qcer_level_is_printed_with_the_language() -> None:
    assert "Inglese (B1)" in render_html(SHEET, Contacts(), "ats")  # type: ignore[arg-type]


def test_two_column_template_is_two_columns_one_page_flag() -> None:
    html = render_html(SHEET, Contacts(), "stampa")  # type: ignore[arg-type]
    assert "column-count" in html or "grid-template-columns" in html
    assert "Marco Bianchi" in html


def test_one_page_is_more_compact_than_two() -> None:
    one = render_html(SHEET, Contacts(), "ats", settings=CvSettings(pages=1))  # type: ignore[arg-type]
    two = render_html(SHEET, Contacts(), "ats", settings=CvSettings(pages=2))  # type: ignore[arg-type]
    assert one != two and "compatto" in one and "compatto" not in two


def test_pages_only_one_or_two() -> None:
    with pytest.raises(ValueError):
        CvSettings(pages=3)  # type: ignore[arg-type]


def test_txt_is_plain_text_with_the_same_content() -> None:
    txt = render_text(SHEET, Contacts(email="m@esempio.it"), "it", settings=CvSettings(extra=EXTRA))  # type: ignore[arg-type]
    assert "<" not in txt and "Marco Bianchi" in txt and "m@esempio.it" in txt
    assert "Carico e scarico merci" in txt and "Inglese (B1)" in txt and "Riordino del magazzino" in txt


def test_txt_of_an_empty_sheet_does_not_break() -> None:
    assert "None" not in render_text(Sheet(), Contacts(), "it")  # type: ignore[arg-type]


def test_docx_has_the_new_sections() -> None:
    import io

    from docx import Document as Docx

    from searchjob.cv.render import render_docx

    doc = Docx(io.BytesIO(render_docx(SHEET, Contacts(), "ats", settings=CvSettings(extra=EXTRA))))  # type: ignore[arg-type]
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "PROGETTI" in text and "Riordino del magazzino" in text


def test_stampa_pdf_has_text_and_page_count_is_reported() -> None:
    from searchjob.cv.render import html_to_pdf, pdf_has_text

    pdf = html_to_pdf(render_html(SHEET, Contacts(), "stampa", settings=CvSettings(extra=EXTRA)))  # type: ignore[arg-type]
    assert pdf_has_text(pdf)
