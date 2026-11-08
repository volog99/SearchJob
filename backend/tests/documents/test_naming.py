from datetime import date

from searchjob.documents.naming import archive_name, archive_warnings


def test_archive_name_example() -> None:
    assert archive_name("identita", "Patente-B-C-CQC", "Bianchi", "fronte-retro", date(2026, 12, 1), "pdf") == \
        "Identita_Patente-B-C-CQC_Bianchi_fronte-retro_scad2026-12.pdf"


def test_archive_name_apostrophe_accent() -> None:
    assert archive_name("lavoro", "CV", "D'Angelo", None, None, "pdf") == "Lavoro_CV_DAngelo.pdf"
    assert archive_name("formazione", "Attestato muletto", "Nicolò", "2021", None, "PDF") == \
        "Formazione_Attestato-muletto_Nicolo_2021.pdf"


def test_archive_name_no_surname() -> None:
    assert archive_name("altro", "Documento", None, None, None, "png") == "Altro_Documento.png"
    assert archive_name(None, None, "", None, None, "bin") == "Altro_Documento.bin"


def test_warning_missing_back() -> None:
    assert archive_warnings("identita", sides={"fronte"}, expiry=None, today=date(2026, 11, 8)) == ["Manca retro"]


def test_warning_expiring_within_60_days() -> None:
    today = date(2026, 11, 8)
    assert archive_warnings("lavoro", sides=set(), expiry=date(2027, 1, 6), today=today) == ["Scade presto"]
    assert archive_warnings("lavoro", sides=set(), expiry=date(2027, 1, 8), today=today) == []
    assert archive_warnings("lavoro", sides=set(), expiry=date(2026, 11, 1), today=today) == ["Scaduto"]
