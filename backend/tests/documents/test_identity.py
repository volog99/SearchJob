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


def test_short_cv_citing_the_driving_licence_is_not_identity() -> None:
    """Testo breve: la parola chiave in testa non basta, serve un segno proprio dell'identità (o la MRZ)."""
    cv = "Marco Bianchi\nPatente di guida B, automunito\nEsperienza: magazziniere dal 2019\nCompetenze: WMS"
    assert detect_identity(cv) is None
    assert detect_identity("PATENTE DI GUIDA\nRepubblica Italiana\nBianchi Marco") == "Patente"


def test_identity_title_with_ocr_errors() -> None:
    """L'OCR sbaglia una o due lettere del titolo: il documento resta d'identità (analisi S1)."""
    assert detect_identity("REPUBBLICA ITALIANA\nCARTA Dl IDENTlTA\nCognome FINTI Nome MARIO") == "Carta d'identità"
    assert detect_identity("PERMESS0 DI SOGGIORNO\nTitolare FINTI MARIO") == "Permesso di soggiorno"


def test_identity_long_scan_without_mrz() -> None:
    """Scansione lunga senza MRZ: titolo più due segni propri di un documento d'identità."""
    noise = "Ministero dell'Interno. " * 150
    text = f"{noise}\nCARTA DI IDENTITA\nRilasciata da Comune di Bergamo\nData di scadenza 12/08/2031\nStatura 175"
    assert len(text) > 2500 and detect_identity(text) == "Carta d'identità"


def test_long_cv_with_personal_data_is_not_identity() -> None:
    cv = ("CURRICULUM VITAE\nLuogo di nascita Bergamo, cittadinanza italiana\n" + "Esperienze come magazziniere. " * 120
          + "\nPatente di guida B rilasciata nel 2010, in corso di validita")
    assert detect_identity(cv) is None


def test_fiscal_code_card_is_identity() -> None:
    assert detect_identity("TESSERA SANITARIA\nCodice fiscale FNTMRA80A01A794X\nData di scadenza 01/01/2030") == "Tessera sanitaria"
    assert detect_identity("TESSERINO DEL CODICE FISCALE\nAgenzia delle Entrate") == "Codice fiscale"
