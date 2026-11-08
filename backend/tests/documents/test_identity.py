import io

from pypdf import PdfReader

from searchjob.documents.identity import (
    detect_identity,
    merge_front_back_pdf,
    parse_mrz_text,
)
from tests.utils.docs import make_pdf, make_png

TD1 = "I<UTOD231458907<<<<<<<<<<<<<<<\n7408122F1204159UTO<<<<<<<<<<<6\nERIKSSON<<ANNA<MARIA<<<<<<<<<<"


def test_merge_front_back_two_pages() -> None:
    merged = merge_front_back_pdf(make_png(), make_pdf(["retro"]))
    assert len(PdfReader(io.BytesIO(merged)).pages) == 2


def test_mrz_parses_fixture_td1() -> None:
    data = parse_mrz_text("testo prima\n" + TD1)
    assert data is not None and data["surname"] == "ERIKSSON" and data["number"] == "D23145890"
    assert data["expiration_date"] == "2012-04-15"


def test_cv_with_patente_is_not_identity() -> None:
    cv = "CURRICULUM VITAE\n" + "Esperienze di lavoro come magazziniere. " * 80 + "\nPatente di guida B"
    assert detect_identity(cv) is None
