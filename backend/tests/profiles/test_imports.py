"""Profilo dall'archivio LinkedIn ed Europass (spec connettori e carriera §2.4): lettura, anteprima, scelta, esportazione.

Solo file finti in `tests/fixtures/linkedin` e `tests/fixtures/europass`; nessuna AI, nessun accesso a LinkedIn.
"""

import io
import json
import zipfile
import zlib
from pathlib import Path
from typing import Any

import pytest
from pypdf import PdfWriter

from searchjob.profiles import Sheet, imports
from searchjob.profiles.imports import ImportChoice, UnsupportedImport, europass

FIXTURES = Path(__file__).parents[1] / "fixtures"
LINKEDIN = FIXTURES / "linkedin"
EUROPASS = FIXTURES / "europass"


def linkedin_zip(only: list[str] | None = None, extra: dict[str, bytes] | None = None, folder: str = "") -> bytes:
    """Archivio come quello di «Scarica i tuoi dati»: CSV in UTF-8 con BOM e righe CRLF."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for path in sorted(LINKEDIN.glob("*.csv")):
            if only is None or path.name in only:
                text = path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\n", "\r\n")
                z.writestr(folder + path.name, b"\xef\xbb\xbf" + text.encode())
        for name, data in (extra or {}).items():
            z.writestr(folder + name, data)
    return buf.getvalue()


def values(result: imports.ImportResult, path: str) -> list[dict[str, Any]]:
    return [i.value for i in result.items if i.path == path]


def basics(result: imports.ImportResult) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for value in values(result, "basics"):
        out.update(value)
    return out


def test_linkedin_archive_full() -> None:
    result = imports.read_import("Basic_LinkedInDataExport.zip", linkedin_zip())
    assert result.format == "linkedin"
    b = basics(result)
    assert b["name"] == "Mario Rossi" and b["label"] == "Magazziniere con patentino del muletto"
    assert b["summary"].startswith("Lavoro in logistica") and "Preciso" in b["summary"]
    assert b["email"] == "mario.rossi@example.com" and b["phone"] == "+39 333 000 0000"
    assert b["url"] == "https://example.com/mario-rossi" and b["birthDate"] == "1985-03-10"
    assert b["location"] == {"city": "Milano", "postalCode": "20100"}
    work = values(result, "work")
    assert [(w["name"], w["position"], w.get("startDate"), w.get("endDate")) for w in work] == [
        ("Logistica Finta Srl", "Capo magazzino", "2021-01", None),
        ("Trasporti Esempio Spa", "Magazziniere", "2015-03", "2020-12"),
        ("Trasporti Esempio Spa", "Aiuto magazziniere", "2013", "2015-02")]
    assert work[0]["summary"] == "Coordino 5 persone e i turni." and work[0]["location"] == "Milano, Lombardia, Italia"
    assert values(result, "education") == [{"institution": "ITIS Fittizio", "studyType": "Diploma di perito meccanico",
                                            "startDate": "2000", "endDate": "2005"}]
    assert [s["name"] for s in values(result, "skills")] == ["Gestione magazzino", "Muletto"]  # doppione tolto
    assert values(result, "languages") == [{"language": "Inglese", "fluency": "Professionale"},
                                           {"language": "Italiano", "fluency": "Madrelingua"}]
    assert values(result, "certificates") == [{"name": "Patentino carrelli elevatori",
                                               "issuer": "Ente Formazione Finto", "date": "2016-05"}]
    assert "Bianchi" not in result.model_dump_json()  # i dati di terzi (collegamenti) non entrano mai


def test_linkedin_missing_and_empty_files_do_not_break() -> None:
    data = linkedin_zip(only=["Profile.csv"], extra={"Positions.csv": b"", "Skills.csv": b"Name\r\n"})
    result = imports.read_import("export.zip", data)
    assert values(result, "work") == [] and values(result, "skills") == []
    notes = " ".join(result.notes)
    assert "Positions.csv" in notes and "Education.csv" in notes and "Languages.csv" in notes
    header_only = linkedin_zip(only=[], extra={"Profile.csv": b"First Name,Last Name\r\n"})
    assert imports.read_import("export.zip", header_only).items == []


def test_linkedin_archive_in_a_folder_and_detection() -> None:
    data = linkedin_zip(folder="Basic_LinkedInDataExport_01-01-2026/")
    assert imports.is_linkedin_archive(data) and imports.is_linkedin_archive(linkedin_zip())
    assert basics(imports.read_import("x.zip", data))["name"] == "Mario Rossi"
    other = io.BytesIO()
    with zipfile.ZipFile(other, "w") as z:
        z.writestr("cv.pdf", b"%PDF")
    assert not imports.is_linkedin_archive(other.getvalue()) and not imports.is_linkedin_archive(b"non zip")
    with pytest.raises(UnsupportedImport, match="LinkedIn"):
        imports.read_import("altro.zip", other.getvalue())


def test_europass_candidate_xml() -> None:
    result = imports.read_import("cv.xml", (EUROPASS / "candidate.xml").read_bytes())
    assert result.format == "europass"
    b = basics(result)
    assert b["name"] == "Giulia Verdi" and b["email"] == "giulia.verdi@example.com"
    assert b["phone"] == "+39 3330000001" and b["url"] == "https://example.com/giulia"
    assert b["birthDate"] == "1990-05-12"
    assert b["location"] == {"address": "Via di Prova 1", "city": "Bologna", "postalCode": "40100", "countryCode": "IT"}
    assert b["summary"] == "Impiegata amministrativa\nFatture, prima nota & scadenzari."
    work = values(result, "work")
    assert work[0] == {"name": "Meccanica Finta Srl", "position": "Impiegata amministrativa", "startDate": "2019-09",
                       "location": "Bologna", "summary": "Contabilità generale.",
                       "highlights": ["Registrare le fatture.", "Riconciliare gli estratti conto."]}
    assert work[1]["endDate"] == "2019-08"
    assert values(result, "education") == [{"institution": "Università Finta", "startDate": "2010", "endDate": "2014",
                                            "studyType": "Laurea triennale in Economia aziendale", "score": "105/110"}]
    assert values(result, "languages") == [{"language": "Italiano", "fluency": "Madrelingua"},
                                           {"language": "Inglese", "fluency": "B2"},
                                           {"language": "Lingua dei segni"}]
    assert [s["name"] for s in values(result, "skills")] == ["Excel avanzato", "SAP FI"]
    assert values(result, "patenti") == [{"categorie": ["B", "AM"]}]


def test_europass_pdf_with_embedded_xml() -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.add_attachment("attachment.xml", (EUROPASS / "candidate.xml").read_bytes())
    buf = io.BytesIO()
    writer.write(buf)
    result = imports.read_import("Europass CV.pdf", buf.getvalue())
    assert basics(result)["name"] == "Giulia Verdi"
    plain = io.BytesIO()
    PdfWriter().write(plain)
    with pytest.raises(UnsupportedImport, match="Europass"):
        imports.read_import("altro.pdf", plain.getvalue())


def test_europass_v3_xml_and_json_agree() -> None:
    from_xml = imports.read_import("cv.xml", (EUROPASS / "skillspassport-v3.xml").read_bytes())
    from_json = imports.read_import("cv.json", (EUROPASS / "skillspassport-v3.json").read_bytes())
    assert from_xml.items == from_json.items
    b = basics(from_xml)
    assert b["name"] == "Anna Neri" and b["label"] == "Cuoca" and b["birthDate"] == "1988-03-10"
    assert b["location"] == {"address": "Via Finta 2", "city": "Torino", "postalCode": "10100", "countryCode": "IT"}
    assert values(from_xml, "work") == [{"name": "Trattoria Finta", "position": "Capo partita", "startDate": "2016-04",
                                         "location": "Torino", "summary": "Primi piatti e dolci."}]
    assert values(from_xml, "education") == [{"institution": "IPSSAR Esempio", "studyType": "Diploma alberghiero",
                                              "startDate": "2002", "endDate": "2007"}]
    assert values(from_xml, "languages") == [{"language": "Italiano", "fluency": "Madrelingua"},
                                             {"language": "Francese", "fluency": "A2"}]
    assert values(from_xml, "patenti") == [{"categorie": ["B"]}]


@pytest.mark.parametrize("data", [
    b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><Candidate>&a;</Candidate>',
    b"<Candidate><non chiuso>", b'{"altro": 1}', b"\x00\x01"])
def test_unsupported_or_unsafe_files(data: bytes) -> None:
    name = "cv.json" if data.startswith(b"{") else "cv.xml"
    with pytest.raises(UnsupportedImport):
        imports.read_import(name, data)
    with pytest.raises(UnsupportedImport, match="Formato"):
        imports.read_import("cv.docx", data)


def _sheet() -> Sheet:
    return Sheet.model_validate({
        "basics": {"name": "Mario Rossi", "email": "altra@example.com"},
        "work": [{"name": "Logistica Finta Srl", "position": "Operaio", "source": {"manual": True}}],
        "skills": [{"name": "Muletto"}]})


def test_preview_marks_new_duplicate_and_conflict() -> None:
    result = imports.read_import("x.zip", linkedin_zip())
    by_key = {(i.path, json.dumps(i.value, sort_keys=True)): i for i in imports.preview(_sheet(), result.items)}
    status = {k: i.status for k, i in by_key.items()}
    assert status[("basics", '{"name": "Mario Rossi"}')] == "doppione"
    assert status[("basics", '{"email": "mario.rossi@example.com"}')] == "conflitto"
    assert status[("skills", '{"name": "Muletto"}')] == "doppione"
    work = [i for i in by_key.values() if i.path == "work" and i.value["name"] == "Logistica Finta Srl"][0]
    assert work.status == "conflitto" and work.current is not None and work.current["position"] == "Operaio"
    assert {i.status for i in imports.preview(Sheet(), result.items)} == {"nuovo"}  # scheda vuota: tutto nuovo


def test_apply_never_overwrites_without_confirmation() -> None:
    sheet = _sheet()
    choices = [ImportChoice(path="basics", value={"email": "mario.rossi@example.com"}),
               ImportChoice(path="work", value={"name": "Logistica Finta Srl", "position": "Capo magazzino"}),
               ImportChoice(path="skills", value={"name": "Muletto"}),
               ImportChoice(path="skills", value={"name": "Inventario"})]
    after, summary = imports.apply_choices(sheet, "linkedin", choices)
    assert after.basics.email == "altra@example.com" and after.work[0].position == "Operaio"
    assert [s.name for s in after.skills] == ["Muletto", "Inventario"]
    assert after.skills[1].source.origin == "linkedin" and after.work[0].source.manual  # la voce scritta a mano resta
    assert (summary.added, summary.replaced, summary.skipped) == (1, 0, 3)
    confirmed = [c.model_copy(update={"replace": True}) for c in choices[:2]]
    after, summary = imports.apply_choices(sheet, "linkedin", confirmed)
    assert after.basics.email == "mario.rossi@example.com" and after.basics.name == "Mario Rossi"
    assert len(after.work) == 1 and after.work[0].position == "Capo magazzino"
    assert after.work[0].source.origin == "linkedin" and (summary.added, summary.replaced) == (0, 2)


def test_apply_on_empty_sheet_and_empty_values() -> None:
    after, summary = imports.apply_choices(Sheet(), "europass", [])
    assert after == Sheet() and (summary.added, summary.skipped) == (0, 0)
    after, summary = imports.apply_choices(Sheet(), "europass", [
        ImportChoice(path="basics", value={"email": "", "location": {}}), ImportChoice(path="skills", value={"name": ""}),
        ImportChoice(path="work", value={"name": "Ditta", "position": None})])
    assert after.basics.email is None and after.skills == [] and [w.name for w in after.work] == ["Ditta"]
    with pytest.raises(ValueError):
        imports.apply_choices(Sheet(), "europass", [ImportChoice(path="disponibilita", value={"value": "x"})])


def test_export_round_trip() -> None:
    sheet = Sheet.model_validate({
        "basics": {"name": "Giulia Verdi", "email": "giulia.verdi@example.com", "phone": "+39 3330000001",
                   "url": "https://example.com/giulia", "summary": "Contabile & precisa", "birthDate": "1990-05-12",
                   "location": {"address": "Via di Prova 1", "city": "Bologna", "postalCode": "40100",
                                "countryCode": "IT"}},
        "work": [{"name": "Meccanica Finta Srl", "position": "Impiegata", "startDate": "2019-09",
                  "summary": "Contabilità <generale>", "highlights": ["Fatture"], "location": "Bologna"}],
        "education": [{"institution": "Università Finta", "studyType": "Laurea", "startDate": "2010",
                       "endDate": "2014", "score": "105/110"}],
        "skills": [{"name": "Excel"}, {"name": "excel"}],
        "languages": [{"language": "Italiano", "fluency": "Madrelingua"}, {"language": "Inglese", "fluency": "B2"}],
        "patenti": [{"categorie": ["B"]}],
        "certificates": [{"name": "Corso sicurezza", "issuer": "Ente", "date": "2020"}]})
    xml = imports.to_europass_xml(sheet)
    assert xml.startswith(b"<?xml") and b"SectionsOrder" in xml and b"CountryDialing>39<" in xml
    back = imports.read_import("europass.xml", xml)
    b = basics(back)
    assert {k: b[k] for k in ("name", "email", "phone", "url", "summary", "birthDate", "location")} == {
        "name": "Giulia Verdi", "email": "giulia.verdi@example.com", "phone": "+39 3330000001",
        "url": "https://example.com/giulia", "summary": "Contabile & precisa", "birthDate": "1990-05-12",
        "location": {"address": "Via di Prova 1", "city": "Bologna", "postalCode": "40100", "countryCode": "IT"}}
    assert values(back, "work") == [{"name": "Meccanica Finta Srl", "position": "Impiegata", "startDate": "2019-09",
                                     "location": "Bologna", "summary": "Contabilità <generale>",
                                     "highlights": ["Fatture"]}]
    assert values(back, "education") == [{"institution": "Università Finta", "studyType": "Laurea",
                                          "startDate": "2010", "endDate": "2014", "score": "105/110"}]
    assert [s["name"] for s in values(back, "skills")] == ["Excel"]  # l'editor Europass rifiuta i doppioni
    assert values(back, "languages") == [{"language": "Italiano", "fluency": "Madrelingua"},
                                         {"language": "Inglese", "fluency": "B2"}]
    assert values(back, "patenti") == [{"categorie": ["B"]}]
    assert b"Corso sicurezza" in xml  # certificazioni: sezione personalizzata dell'editor


def test_export_of_empty_sheet_is_valid() -> None:
    xml = imports.to_europass_xml(Sheet())
    assert b"PersonName" in xml and b'languageCode="it"' in xml
    assert imports.read_import("vuoto.xml", xml).items == []


# --- Revisione della PR #22: file rovinati o ostili danno 422 con un messaggio, mai un 500 ---

def _patch_zip(data: bytes, local_at: int, central_at: int, value: bytes) -> bytes:
    """Cambia gli stessi byte in ogni intestazione locale (PK 03 04) e centrale (PK 01 02)."""
    out = bytearray(data)
    for sig, at in ((b"PK\x03\x04", local_at), (b"PK\x01\x02", central_at)):
        start = out.find(sig)
        while start != -1:
            out[start + at:start + at + len(value)] = value
            start = out.find(sig, start + 4)
    return bytes(out)


def _skills_zip(skills: bytes) -> bytes:
    return linkedin_zip(only=["Profile.csv"], extra={"Skills.csv": skills})


def _bad_crc() -> bytes:
    return linkedin_zip(only=["Profile.csv"]).replace(b"Magazziniere", b"Magazzinierx", 1)


def test_linkedin_row_with_more_columns_than_header() -> None:
    result = imports.read_import("x.zip", _skills_zip(b"Name,Note\r\nMuletto,a,b,c\r\n"))
    assert values(result, "skills") == [{"name": "Muletto"}]


@pytest.mark.parametrize(("label", "build"), [
    ("campo enorme", lambda: _skills_zip(b"Name\r\n" + b"x" * 200_000 + b"\r\n")),
    ("CRC sbagliato", _bad_crc),
    ("cifrato", lambda: _patch_zip(linkedin_zip(only=["Profile.csv"]), 6, 8, b"\x01")),
    ("compressione sconosciuta", lambda: _patch_zip(linkedin_zip(only=["Profile.csv"]), 8, 10, b"\x63\x00")),
])
def test_broken_linkedin_archive_is_unsupported(label: str, build: Any) -> None:
    with pytest.raises(UnsupportedImport, match="archivio"):
        imports.read_import("x.zip", build())


def test_linkedin_detection_needs_linkedin_headers() -> None:
    other = io.BytesIO()
    with zipfile.ZipFile(other, "w") as z:  # un gestionale qualsiasi con un profile.csv
        z.writestr("profile.csv", "id,nome\n1,Mario\n")
        z.writestr("positions.csv", "id,ruolo\n1,Magazziniere\n")
    assert not imports.is_linkedin_archive(other.getvalue())
    assert not imports.is_linkedin_archive(_bad_crc())
    assert not imports.is_linkedin_archive(linkedin_zip(folder="a/b/c/"))  # non è più lo ZIP di LinkedIn com'era


@pytest.mark.parametrize("data", [
    '<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE x [<!ENTITY a "aaaa">]><Candidate>&a;</Candidate>'.encode("utf-16"),
    b'<!DOCTYPE Candidate SYSTEM "file:///etc/passwd"><Candidate/>',
    b'<?xml version="1.0"?>\n<!DOCTYPE l [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;">'
    b'<!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;">]><Candidate>&c;</Candidate>',
])
def test_xml_with_dtd_is_refused_in_any_encoding(data: bytes) -> None:
    with pytest.raises(UnsupportedImport, match="DTD"):
        imports.read_import("cv.xml", data)


@pytest.mark.parametrize("error", [RecursionError, AttributeError, IndexError, zlib.error])
def test_broken_pdf_is_unsupported(error: type[Exception], monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_: Any) -> Any:
        raise error("rotto")
    monkeypatch.setattr(europass, "PdfReader", broken)
    with pytest.raises(UnsupportedImport, match="PDF non leggibile"):
        imports.read_import("cv.pdf", b"%PDF-1.7")
