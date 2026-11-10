import io

import pytest
from docx import Document as Docx
from pypdf import PdfReader
from sqlmodel import Session, select

from searchjob.core import files
from searchjob.core.vault import vault
from searchjob.cv.render import (
    generate_cv,
    html_to_pdf,
    pdf_has_text,
    render_docx,
    render_html,
)
from searchjob.models import User
from searchjob.profiles.contacts import Contacts
from searchjob.profiles.models import Profile
from searchjob.profiles.sheet import Sheet

SHEET = Sheet.model_validate({
    "basics": {"name": "Marco Bianchi", "label": "Carrellista", "location": {"city": "Bergamo"}},
    "work": [{"name": "Logistica Nord S.r.l.", "position": "Carrellista", "startDate": "2022-03"},
             {"name": "Distribuzione Orobica", "position": "Magazziniere", "startDate": "2019-05", "endDate": "2021-08"}],
    "skills": [{"name": "Gestione WMS"}], "patenti": [{"categorie": ["B", "C"], "cqc": True}],
    "attestati": [{"nome": "Conduzione carrelli elevatori", "ente": "Formazione BG", "data": "2021-11"}],
    "languages": [{"language": "Inglese", "fluency": "A2"}]})


@pytest.mark.parametrize("style", ["ats", "moderno", "europass"])
def test_empty_sheet_renders_without_error(style: str) -> None:
    html = render_html(Sheet(), Contacts(), style)  # type: ignore[arg-type]
    assert "<html" in html and "None" not in html


@pytest.mark.parametrize("style", ["ats", "moderno", "europass"])
def test_missing_contacts_omits_header_lines(style: str) -> None:
    html = render_html(SHEET, Contacts(), style)  # type: ignore[arg-type]
    assert "@" not in html.split("<body>")[1] and "Marco Bianchi" in html
    with_contacts = render_html(SHEET, Contacts(email="m@x.it", phone="3330000000"), style)  # type: ignore[arg-type]
    assert "m@x.it" in with_contacts and "+393330000000" in with_contacts


def test_html_contains_periods_and_italian_titles() -> None:
    html = render_html(SHEET, Contacts(), "moderno")
    assert "03/2022 - oggi" in html and "05/2019 - 08/2021" in html and "Esperienza" in html
    assert "Patente B, C + CQC" in html and "Regolamento UE 2016/679" not in html  # clausola solo se richiesta
    with_clause = render_html(SHEET, Contacts(), "moderno", "it", privacy=True)
    assert "Regolamento UE 2016/679" in with_clause and "D.Lgs. 101/2018" in with_clause


def test_pdf_has_extractable_text() -> None:
    pdf = html_to_pdf(render_html(SHEET, Contacts(), "moderno"))
    assert pdf_has_text(pdf) and "Logistica Nord" in PdfReader(io.BytesIO(pdf)).pages[0].extract_text()


@pytest.mark.parametrize("style", ["ats", "moderno"])
def test_single_column_styles_pass_the_final_pdf_check(style: str) -> None:
    from searchjob.cv.ats_pdf import check_pdf

    contacts = Contacts(email="marco.bianchi@esempio.it", phone="3331234567")
    sheet = SHEET.model_copy(update={"skills": [*SHEET.skills, *Sheet.model_validate(
        {"skills": [{"name": "WMS"}, {"name": "Picking"}]}).skills]})
    pdf = html_to_pdf(render_html(sheet, contacts, style))  # type: ignore[arg-type]
    result = check_pdf(pdf, sheet, "CV_Bianchi.pdf")
    assert result.caps == [] and result.score == 100
    assert "Gestione WMS, WMS, Picking" in PdfReader(io.BytesIO(pdf)).pages[0].extract_text()


def test_docx_contains_work_titles() -> None:
    doc = Docx(io.BytesIO(render_docx(SHEET, Contacts(), "europass")))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "Logistica Nord S.r.l." in text and "Carrellista" in text


def test_version_increments(db: Session, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="CV", sheet=SHEET.model_dump(mode="json"))  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    first = generate_cv(db, p, "moderno")
    second = generate_cv(db, p, "moderno")
    assert (first.version, second.version) == (1, 2)
    assert second.pdf_document_id and second.docx_document_id
    assert second.report["ats_pdf"]["score"] == 100  # controllo finale del PDF come un filtro (spec Fase 11 §E.2)
    report = second.report["qualita"]  # controllo di qualità senza AI salvato con il CV
    assert 0 <= report["score"] <= 100 and isinstance(report["suggestions"], list)
