"""T9 (spec funzioni prima del collaudo §2.8): cittadinanza e albi nella scheda, facoltativi."""

from searchjob.profiles import manual
from searchjob.profiles.sheet import Sheet


def test_empty_sheet_has_no_citizenship_nor_albi() -> None:
    sheet = Sheet()
    assert sheet.basics.citizenship is None and sheet.albi == []


def test_citizenship_saved_from_the_basics_form() -> None:
    sheet = manual.update_basics(Sheet(), {"citizenship": "Utopiana"})
    assert sheet.basics.citizenship == "Utopiana"
    assert "citizenship" in sheet.basics.manual_fields
    assert manual.update_basics(sheet, {"citizenship": None}).basics.citizenship is None


def test_albi_list_section_with_optional_fields() -> None:
    sheet = manual.replace_section(Sheet(), "albi", [
        {"nome": "Albo dei Periti Finti", "provincia": "Valdinera", "numero": "PF-4471"}, {"nome": "Ordine Finto"}])
    first, second = sheet.albi
    assert (first.nome, first.provincia, first.numero) == ("Albo dei Periti Finti", "Valdinera", "PF-4471")
    assert second.provincia is None and second.numero is None and first.source.manual
