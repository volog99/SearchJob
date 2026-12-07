"""Caratterizzazione di render_txt e render_docx: fissa l'uscita prima della riscrittura (dati finti)."""
import io

from docx import Document as Docx

from searchjob.cv.docx import render_docx
from searchjob.cv.render import build_context
from searchjob.cv.settings import CvSettings
from searchjob.cv.text import render_txt
from searchjob.profiles.contacts import Contacts
from searchjob.profiles.sheet import Sheet

SHEET = Sheet.model_validate({
    "basics": {"name": "Marco Bianchi", "label": "Carrellista", "summary": "Esperto di magazzino",
               "location": {"city": "Bergamo"}},
    "work": [{"name": "Logistica Nord", "position": "Carrellista", "location": "Bergamo", "startDate": "2022-03",
              "summary": "Carico e scarico", "highlights": ["Zero incidenti", "Inventari"]},
             {"name": "Orobica", "position": "Magazziniere", "startDate": "2019-05", "endDate": "2021-08"},
             {"name": "Solo nome"}],
    "education": [{"institution": "ITIS", "studyType": "Diploma", "area": "Meccanica", "startDate": "2010",
                   "endDate": "2015"}, {"institution": "Corso", "endDate": "2016-06"}],
    "skills": [{"name": "WMS"}, {"name": "Excel"}],
    "patenti": [{"categorie": ["B", "C"], "cqc": True, "scadenza": "2030-01"}],
    "attestati": [{"nome": "Carrelli", "ente": "BG", "data": "2021-11"}],
    "languages": [{"language": "Inglese", "fluency": "A2"}, {"language": "Francese"}]})
EXTRA = {"projects": [{"title": "Magazzino", "text": "riordino"}, {"title": "Solo titolo", "text": ""}]}
CONTACTS = Contacts(email="m@esempio.it", phone="333 0000000")


def _ctx(**kw):  # type: ignore[no-untyped-def]
    return build_context(SHEET, CONTACTS, settings=CvSettings(extra=EXTRA, **kw))  # type: ignore[arg-type]


def test_txt_full() -> None:
    assert render_txt(_ctx()) == TXT_FULL


def test_txt_hidden_sections_and_privacy() -> None:
    txt = render_txt(build_context(SHEET, CONTACTS, privacy=True,
                                   settings=CvSettings(hidden=["work", "summary", "projects"])))  # type: ignore[arg-type]
    assert "ESPERIENZA" not in txt and "PROFILO" not in txt and "PROGETTI" not in txt
    assert "COMPETENZE" in txt and txt.rstrip().endswith(build_context(SHEET, CONTACTS, privacy=True)["privacy"])


def test_txt_empty() -> None:
    assert render_txt(build_context(Sheet(), Contacts())) == "\n"  # type: ignore[arg-type]


def _paras(ctx):  # type: ignore[no-untyped-def]
    doc = Docx(io.BytesIO(render_docx(ctx, "ats")))
    return [(p.text, p.style.name) for p in doc.paragraphs]


def test_docx_full() -> None:
    assert _paras(_ctx()) == DOCX_FULL


def test_docx_hidden_sections_and_privacy() -> None:
    paras = _paras(build_context(SHEET, CONTACTS, privacy=True,
                                 settings=CvSettings(hidden=["work", "summary", "projects", "certs"])))  # type: ignore[arg-type]
    texts = [t for t, _ in paras]
    assert "ESPERIENZA PROFESSIONALE" not in texts and "PROFILO" not in texts and "PROGETTI" not in texts
    assert "COMPETENZE" in texts and "PATENTI, ATTESTATI E CERTIFICAZIONI" not in texts
    assert texts[-1] == build_context(SHEET, CONTACTS, privacy=True)["privacy"]  # la clausola chiude il documento


def test_docx_empty() -> None:
    assert _paras(build_context(Sheet(), Contacts())) == [("", "Normal")]  # type: ignore[arg-type]


TXT_FULL = (
    "Marco Bianchi\nCarrellista\nm@esempio.it | +393330000000 | Bergamo\n\nPROFILO\nEsperto di magazzino\n\n"
    "COMPETENZE\nWMS, Excel\n\nESPERIENZA PROFESSIONALE\nCarrellista - Logistica Nord - Bergamo | 03/2022 - oggi\n"
    "Carico e scarico\n- Zero incidenti\n- Inventari\nMagazziniere - Orobica | 05/2019 - 08/2021\nSolo nome\n\n"
    "ISTRUZIONE E FORMAZIONE\nDiploma - Meccanica - ITIS - 2010 - 2015\nCorso - 06/2016\n\n"
    "PATENTI, ATTESTATI E CERTIFICAZIONI\nPatente B, C + CQC - scad. 01/2030\nCarrelli - BG - 11/2021\n\n"
    "LINGUE\nInglese (A2), Francese\n\nPROGETTI\nMagazzino: riordino\nSolo titolo\n")
N, B = "Normal", "List Bullet"
DOCX_FULL: list[tuple[str, str]] = [
    ("Marco Bianchi", N), ("Carrellista", N), ("+393330000000 · m@esempio.it · Bergamo", N),
    ("PROFILO", N), ("Esperto di magazzino", N), ("ESPERIENZA PROFESSIONALE", N),
    ("Carrellista — Logistica Nord   03/2022 - oggi", N), ("Carico e scarico", N), ("Zero incidenti", B),
    ("Inventari", B), ("Magazziniere — Orobica   05/2019 - 08/2021", N), ("Solo nome", N),
    ("ISTRUZIONE E FORMAZIONE", N), ("Diploma — Meccanica · ITIS · 2010 - 2015", N), ("Corso · 06/2016", N),
    ("COMPETENZE", N), ("WMS, Excel", N), ("LINGUE", N), ("Inglese (A2), Francese", N),
    ("PATENTI, ATTESTATI E CERTIFICAZIONI", N), ("Patente B, C + CQC · scad. 01/2030", B),
    ("Carrelli · BG · 11/2021", B), ("PROGETTI", N), ("Magazzino: riordino", B), ("Solo titolo", B)]
