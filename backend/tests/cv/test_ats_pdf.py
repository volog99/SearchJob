"""Controllo finale del PDF come lo rilegge un filtro (spec Fase 11 §E.2): blocchi che limitano il punteggio."""

from searchjob.cv.ats_pdf import check_pdf
from searchjob.profiles.sheet import Sheet
from tests.utils.docs import make_pdf, make_pdf_at

SHEET = Sheet.model_validate({
    "basics": {"name": "Marco Bianchi", "email": "marco.bianchi@esempio.it", "phone": "+39 333 1234567"},
    "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2022-03"}],
})
GOOD = ["Marco Bianchi", "marco.bianchi@esempio.it - +39 333 1234567", "Esperienza professionale",
        "Carrellista - Logistica Nord - 03/2022 - in corso", "Competenze", "Carrelli elevatori, WMS"]


def test_good_single_column_pdf_passes() -> None:
    result = check_pdf(make_pdf(GOOD), SHEET, "CV_Bianchi.pdf")
    assert result.score == 100 and result.caps == [] and all(c.ok for c in result.checks)


def test_pdf_without_text_is_capped_at_10() -> None:
    result = check_pdf(make_pdf([]), SHEET, "CV_Bianchi.pdf")
    assert result.score == 10 and result.caps[0].startswith("Il PDF non ha testo")


def test_two_columns_capped_at_55() -> None:
    left = [(40, 780 - 16 * i, f"Esperienza voce {i} con testo") for i in range(20)]
    right = [(330, 780 - 16 * i, f"Competenza {i} elenco destra") for i in range(20)]
    head = [(40, 800, "Marco Bianchi marco.bianchi@esempio.it +39 333 1234567 03/2022")]
    result = check_pdf(make_pdf_at(head + left + right), SHEET, "CV_Bianchi.pdf")
    assert result.score == 55 and any("colonne" in c for c in result.caps)


def test_email_split_or_missing_capped_at_50() -> None:
    lines = [ln.replace("marco.bianchi@esempio.it", "marco.bianchi@ esempio.it") for ln in GOOD]
    result = check_pdf(make_pdf(lines), SHEET, "CV_Bianchi.pdf")
    assert result.score == 50 and any("email" in c for c in result.caps)


def test_experience_without_dates_capped_at_60() -> None:
    lines = [ln.replace(" - 03/2022 - in corso", "") for ln in GOOD]
    assert check_pdf(make_pdf(lines), SHEET, "CV_Bianchi.pdf").score == 60


def test_warnings_for_dashes_and_file_name() -> None:
    lines = [ln.replace("03/2022 - in corso", "03/2022 – in corso") for ln in GOOD]
    result = check_pdf(make_pdf(lines), SHEET, "documento1.pdf")
    texts = " ".join(result.warnings)
    assert result.score == 100 and "trattino" in texts and "nome del file" in texts


def test_empty_profile_does_not_break() -> None:
    result = check_pdf(make_pdf(["Curriculum"]), Sheet(), "CV.pdf")
    assert 0 <= result.score <= 100
