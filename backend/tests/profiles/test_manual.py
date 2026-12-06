"""Scheda compilata a mano (spec 2026-11-10 §1): pulizia, limiti, «inserito da te», controllo `before`."""

from typing import Any

import pytest

from searchjob.profiles import manual
from searchjob.profiles.sheet import Patch, Sheet, Source, apply_patch

DOC = "11111111-1111-1111-1111-111111111111"
ITEMS: dict[str, dict[str, Any]] = {
    "work": {"name": "Alfa Srl", "position": "Magazziniere", "startDate": "2022-03",
             "highlights": ["Carico e scarico"]},
    "education": {"institution": "ITIS Finto", "studyType": "Diploma"},
    "skills": {"name": "Muletto", "keywords": ["carrello", "pallet"]},
    "languages": {"language": "Inglese", "fluency": "B1"},
    "certificates": {"name": "ECDL", "issuer": "AICA"},
    "patenti": {"categorie": ["B", "C"], "cqc": True},
    "attestati": {"nome": "Sicurezza generale", "ente": "Ente Finto"},
}


def test_basics_cleaned_and_marked_manual() -> None:
    sheet = Sheet.model_validate({"basics": {"name": "Mario Finto", "email": "m@esempio.it"}})
    out = manual.update_basics(sheet, {"name": "  Mario Finto ", "phone": " 333 000 ", "label": "",
                                       "location": {"city": " Bergamo "}})
    assert out.basics.phone == "333 000" and out.basics.label is None and out.basics.location.city == "Bergamo"
    assert out.basics.email == "m@esempio.it"  # i campi non inviati restano
    # Il nome non è cambiato: non diventa «inserito da te» (regola 143)
    assert sorted(out.basics.manual_fields) == ["location.city", "phone"]


def test_emptied_basics_field_leaves_manual_fields() -> None:
    sheet = manual.update_basics(Sheet(), {"phone": "333", "summary": "Ciao"})
    out = manual.update_basics(sheet, {"phone": "   "})
    assert out.basics.phone is None and out.basics.manual_fields == ["summary"]


def test_all_empty_basics_on_empty_sheet() -> None:
    out = manual.update_basics(Sheet(), {"name": "", "email": None, "location": {"city": " "}})
    assert out.basics.name is None and out.basics.manual_fields == []


def test_client_cannot_set_manual_fields_or_source() -> None:
    out = manual.update_basics(Sheet(), {"manual_fields": ["name", "email"], "source": {"manual": False}})
    assert out.basics.manual_fields == []


def test_invalid_email_and_long_text() -> None:
    with pytest.raises(manual.InvalidValue, match="Controlla l'email"):
        manual.update_basics(Sheet(), {"email": "non-una-email"})
    with pytest.raises(manual.InvalidValue, match="massimo 200 caratteri"):
        manual.update_basics(Sheet(), {"label": "x" * 201})
    with pytest.raises(manual.InvalidValue, match="massimo 2000 caratteri"):
        manual.update_basics(Sheet(), {"summary": "x" * 2001})
    assert manual.update_basics(Sheet(), {"summary": "x" * 2000}).basics.summary


def test_availability() -> None:
    assert manual.set_availability(Sheet(), "  subito, turni ").disponibilita == "subito, turni"
    assert manual.set_availability(Sheet(disponibilita="subito"), "  ").disponibilita is None
    assert manual.set_availability(Sheet(disponibilita="subito"), None).disponibilita is None


@pytest.mark.parametrize("section", list(ITEMS))
def test_add_update_remove_each_section(section: str) -> None:
    sheet = manual.add_item(Sheet(), section, ITEMS[section])
    items = getattr(sheet, section)
    assert len(items) == 1 and items[0].source == Source(manual=True)
    before = manual.public_item(items[0])
    changed = {**before, **({"cqc": False} if section == "patenti" else {})}
    if section != "patenti":
        key = next(k for k, v in before.items() if isinstance(v, str))
        changed[key] = "Nuovo valore"
    sheet = manual.update_item(sheet, section, 0, before, changed)
    assert manual.public_item(getattr(sheet, section)[0]) != before
    assert getattr(sheet, section)[0].source.manual is True
    sheet = manual.remove_item(sheet, section, 0, manual.public_item(getattr(sheet, section)[0]))
    assert getattr(sheet, section) == []


def test_document_item_edited_loses_document_id() -> None:
    sheet = apply_patch(Sheet(), Patch(op="add", path="work", value=ITEMS["work"],
                                       source=Source(document_id=DOC)))  # type: ignore[arg-type]
    before = manual.public_item(sheet.work[0])
    out = manual.update_item(sheet, "work", 0, before, {**before, "position": "Capo magazzino"})
    assert out.work[0].source == Source(manual=True) and out.work[0].position == "Capo magazzino"


def test_update_replaces_the_whole_item() -> None:
    sheet = manual.add_item(Sheet(), "work", ITEMS["work"])
    before = manual.public_item(sheet.work[0])
    out = manual.update_item(sheet, "work", 0, before, {"name": "Alfa Srl", "highlights": []})
    assert out.work[0].position is None and out.work[0].highlights == []


@pytest.mark.parametrize("before", [{"name": "Altra Srl"}, None])
def test_changed_sheet_or_missing_index_is_a_conflict(before: dict[str, Any] | None) -> None:
    sheet = manual.add_item(Sheet(), "work", ITEMS["work"])
    with pytest.raises(manual.SheetChanged):
        manual.update_item(sheet, "work", 0, before or {}, {"name": "X"})
    with pytest.raises(manual.SheetChanged):
        manual.update_item(sheet, "work", 5, manual.public_item(sheet.work[0]), {"name": "X"})
    with pytest.raises(manual.SheetChanged):
        manual.remove_item(sheet, "work", -1, manual.public_item(sheet.work[0]))


def test_before_ignores_source_and_missing_defaults() -> None:
    sheet = manual.add_item(Sheet(), "skills", {"name": "Muletto"})
    before = {"name": "Muletto", "source": {"manual": False}}  # source inviato dal client: ignorato
    assert manual.remove_item(sheet, "skills", 0, before).skills == []


@pytest.mark.parametrize("value", [{}, {"name": "  ", "keywords": ["", " "]}, {"source": {"manual": True}}])
def test_empty_item_is_rejected(value: dict[str, Any]) -> None:
    with pytest.raises(manual.InvalidValue, match="Scrivi almeno un campo"):
        manual.add_item(Sheet(), "skills", value)


def test_empty_patente_is_rejected_but_cqc_alone_is_kept() -> None:
    with pytest.raises(manual.InvalidValue):
        manual.add_item(Sheet(), "patenti", {"categorie": [], "cqc": False})
    assert manual.add_item(Sheet(), "patenti", {"cqc": True}).patenti[0].cqc is True


def test_item_limits() -> None:
    with pytest.raises(manual.InvalidValue, match="massimo 200 caratteri"):
        manual.add_item(Sheet(), "work", {"name": "x" * 201})
    with pytest.raises(manual.InvalidValue, match="massimo 2000 caratteri"):
        manual.add_item(Sheet(), "work", {"summary": "x" * 2001})
    with pytest.raises(manual.InvalidValue, match="massimo 30"):
        manual.add_item(Sheet(), "work", {"name": "A", "highlights": [f"p{i}" for i in range(31)]})
    with pytest.raises(manual.InvalidValue, match="massimo 200 caratteri"):
        manual.add_item(Sheet(), "work", {"name": "A", "highlights": ["x" * 201]})
    out = manual.add_item(Sheet(), "work", {"name": "A", "highlights": [" uno ", "", "due"]})
    assert out.work[0].highlights == ["uno", "due"]


def test_unknown_section() -> None:
    for call in (lambda: manual.add_item(Sheet(), "segreti", {"x": 1}),
                 lambda: manual.update_item(Sheet(), "basics", 0, {}, {}),
                 lambda: manual.remove_item(Sheet(), "disponibilita", 0, {})):
        with pytest.raises(manual.UnknownSection):
            call()


def test_replace_section_moved_from_studio() -> None:
    sheet = Sheet.model_validate({"work": [{"name": "Alfa", "source": {"document_id": DOC}}]})
    out = manual.replace_section(sheet, "work", [{"name": "Alfa", "source": {"document_id": DOC}}, {"name": "Beta"}])
    assert out.work[0].source.document_id is not None and out.work[1].source.manual is True
    assert manual.replace_section(out, "disponibilita", " subito ").disponibilita == "subito"
    assert manual.replace_section(out, "basics", {"name": "Mario"}).basics.manual_fields == ["name"]
    with pytest.raises(manual.InvalidValue):
        manual.replace_section(out, "work", {"no": 1})
    with pytest.raises(manual.UnknownSection):
        manual.replace_section(out, "segreti", [])


def test_initial_sheet_from_full_name() -> None:
    assert manual.initial_sheet(None) == {}
    assert manual.initial_sheet("   ") == {}
    assert manual.initial_sheet(" Mario Finto ") == {"basics": {"name": "Mario Finto", "manual_fields": ["name"]}}


def test_document_patch_cannot_touch_manual_fields() -> None:
    sheet = manual.update_basics(Sheet(), {"name": "Mario"})
    out = apply_patch(sheet, Patch(op="update", path="basics", value={"label": "X", "manual_fields": []},
                                   source=Source(document_id=DOC)))  # type: ignore[arg-type]
    assert out.basics.manual_fields == ["name"] and out.basics.label == "X"


def test_voce_modificata_segna_solo_i_campi_cambiati() -> None:
    """F39: «inserito a mano» sul campo cambiato, non sull'intera voce."""
    sheet = manual.add_item(Sheet(), "attestati", {"nome": "Antincendio", "ente": "Ente Finto"})
    before = {"nome": "Antincendio", "ente": "Ente Finto"}
    out = manual.update_item(sheet, "attestati", 0, before, {"nome": "Antincendio", "ente": "Ente Nuovo",
                                                             "numero": "A-1"})
    assert out.attestati[0].manual_fields == ["ente", "numero"]
    # una seconda modifica tiene i segni di prima e aggiunge il nuovo
    again = manual.update_item(out, "attestati", 0, manual.public_item(out.attestati[0]),
                               {"nome": "Antincendio 2", "ente": "Ente Nuovo", "numero": "A-1"})
    assert again.attestati[0].manual_fields == ["ente", "nome", "numero"]


def test_segno_si_toglie_se_il_campo_si_svuota_e_il_client_non_lo_scrive() -> None:
    sheet = manual.add_item(Sheet(), "attestati", {"nome": "X", "ente": "Y"})
    out = manual.update_item(sheet, "attestati", 0, {"nome": "X", "ente": "Y"},
                             {"nome": "X", "ente": "Z", "manual_fields": ["nome", "inventato"]})
    assert out.attestati[0].manual_fields == ["ente"]  # il client non sceglie i segni
    empty = manual.update_item(out, "attestati", 0, {"nome": "X", "ente": "Z"}, {"nome": "X", "ente": ""})
    assert empty.attestati[0].manual_fields == []


def test_before_ignora_i_segni() -> None:
    """Il client rimanda la voce come l'ha vista, con o senza i segni: non è una scheda «cambiata nel frattempo»."""
    sheet = manual.add_item(Sheet(), "attestati", {"nome": "X"})
    sheet = manual.update_item(sheet, "attestati", 0, {"nome": "X"}, {"nome": "X2"})
    manual.update_item(sheet, "attestati", 0, {"nome": "X2"}, {"nome": "X3"})
    manual.update_item(sheet, "attestati", 0, {"nome": "X2", "manual_fields": ["nome"]}, {"nome": "X3"})


def test_restore_item_rimette_la_voce_com_era_con_il_controllo_before() -> None:
    """R7b: «Annulla» di una modifica: la voce com'era, con provenienza e segni, solo se è ancora quella appena salvata."""
    sheet = apply_patch(Sheet(), Patch(op="add", path="attestati", value={"nome": "Antincendio", "ente": "Ente A"},
                                       source=Source(document_id=DOC)))
    original = sheet.attestati[0].model_dump(mode="json", exclude_none=True)
    edited = manual.update_item(sheet, "attestati", 0, manual.public_item(sheet.attestati[0]),
                                {"nome": "Antincendio", "ente": "Ente B"})
    assert edited.attestati[0].manual_fields == ["ente"]
    back = manual.restore_item(edited, "attestati", 0, manual.public_item(edited.attestati[0]), original)
    assert back.attestati[0].model_dump(mode="json", exclude_none=True) == original
    assert back.attestati[0].manual_fields == [] and str(back.attestati[0].source.document_id) == DOC
    with pytest.raises(manual.SheetChanged):  # nel frattempo cambiata: non si scrive alla cieca
        manual.restore_item(edited, "attestati", 0, {"nome": "Altro", "ente": "Ente B"}, original)
    with pytest.raises(manual.SheetChanged):
        manual.restore_item(edited, "attestati", 4, manual.public_item(edited.attestati[0]), original)
