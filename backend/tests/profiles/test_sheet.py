import uuid

from searchjob.profiles.sheet import Patch, Sheet, Source, apply_patch, conflicts

DOC = uuid.uuid4()


def test_empty_sheet_valid() -> None:
    sheet = Sheet.model_validate({})
    assert sheet.work == [] and sheet.basics.name is None


def test_apply_add_work_keeps_source() -> None:
    patch = Patch(op="add", path="work", value={"name": "Logistica Nord S.r.l.", "position": "Carrellista",
                                                 "startDate": "2022-03"}, source=Source(document_id=DOC))
    sheet = apply_patch(Sheet(), patch)
    assert sheet.work[0].name == "Logistica Nord S.r.l." and sheet.work[0].source.document_id == DOC


def test_apply_update_basics_merges() -> None:
    sheet = apply_patch(Sheet(), Patch(op="update", path="basics", value={"name": "Marco Bianchi"}, source=Source(manual=True)))
    sheet = apply_patch(sheet, Patch(op="update", path="basics", value={"email": "m@x.it"}, source=Source(manual=True)))
    assert sheet.basics.name == "Marco Bianchi" and sheet.basics.email == "m@x.it"


def test_conflict_same_company_different_end_date() -> None:
    base = apply_patch(Sheet(), Patch(op="add", path="work", value={
        "name": "Distribuzione Orobica S.p.A.", "position": "Magazziniere", "startDate": "2019-05", "endDate": "2021-12"},
        source=Source(document_id=DOC)))
    proposal = Patch(op="add", path="work", value={
        "name": "DISTRIBUZIONE OROBICA SPA", "position": "Magazziniere", "startDate": "2019-05", "endDate": "2021-08"},
        source=Source(document_id=uuid.uuid4()))
    found = conflicts(base, proposal)
    assert len(found) == 1 and found[0].path == "work/0"
    assert found[0].current["endDate"] == "2021-12" and found[0].proposed["endDate"] == "2021-08"


def test_identical_work_is_not_conflict() -> None:
    value = {"name": "Market Valle", "position": "Addetto", "startDate": "2017"}
    base = apply_patch(Sheet(), Patch(op="add", path="work", value=value, source=Source(manual=True)))
    assert conflicts(base, Patch(op="add", path="work", value=value, source=Source(manual=True))) == []


def test_update_by_index() -> None:
    base = apply_patch(Sheet(), Patch(op="add", path="work", value={"name": "A", "endDate": "2021-12"}, source=Source(manual=True)))
    sheet = apply_patch(base, Patch(op="update", path="work/0", value={"endDate": "2021-08"}, source=Source(manual=True)))
    assert sheet.work[0].endDate == "2021-08" and sheet.work[0].name == "A"


def test_attestato_completo_e_dati_vecchi_senza_i_campi_nuovi() -> None:
    """F37: durata, esito e numero sono facoltativi; una scheda salvata prima si legge com'era."""
    vecchia = Sheet.model_validate({"attestati": [{"nome": "Antincendio", "ente": "Ente Finto", "data": "2022-03"}]})
    assert vecchia.attestati[0].durata is None and vecchia.attestati[0].esito is None
    assert vecchia.attestati[0].numero is None and vecchia.attestati[0].manual_fields == []
    nuova = apply_patch(Sheet(), Patch(op="add", path="attestati", source=Source(manual=True), value={
        "nome": "Antincendio", "durata": "4 ore", "esito": "positivo", "numero": "FSB-2022-0418",
        "scadenza": "2027-03"}))
    item = nuova.attestati[0]
    assert (item.durata, item.esito, item.numero, item.scadenza) == ("4 ore", "positivo", "FSB-2022-0418", "2027-03")
