# Adattato da defusedxml/defusedxml/expatreader.py (PSF-2.0): solo il rifiuto di DTD ed entità in `_check_no_dtd`
"""CV Europass dal 2020 (XML «Candidate», anche dentro il PDF dell'editor come `attachment.xml`).

Formato verificato su docs/format.md di J0ker98/europass-cv (CC-BY-4.0, controllato sull'importatore di
europass.europa.eu) e su research/europass-candidate-format.md di Raskolny/europass-cv (MIT). Solo dati, niente codice copiato.
"""

import io
import logging
import xml.etree.ElementTree as ET
from xml.parsers import expat

from pypdf import PdfReader

from searchjob.profiles.imports.common import (
    NATIVE,
    ImportItem,
    ImportResult,
    UnsupportedImport,
    basics_items,
    collect,
    common_level,
    html_text,
    iso_month,
    language_name,
)

NS = {"e": "http://www.europass.eu/1.0", "hr": "http://www.hr-xml.org/3",
      "oa": "http://www.openapplications.org/oagis/9", "eures": "http://www.europass_eures.eu/1.0"}
MAX_XML = 5 * 1024 * 1024
logger = logging.getLogger(__name__)


class _Forbidden(Exception):
    pass


def _forbid(*_: object) -> None:
    raise _Forbidden


def _check_no_dtd(data: bytes) -> None:
    """Prima lettura con expat che si ferma a ogni DTD o entità, in qualunque codifica (UTF-16 compreso).

    Adattato da defusedxml/defusedxml/expatreader.py e ElementTree.py (Christian Heimes, licenza PSF-2.0):
    stessi gestori di expat (`StartDoctypeDeclHandler`, `EntityDeclHandler`, …) che rifiutano invece di espandere.
    """
    parser = expat.ParserCreate()
    parser.StartDoctypeDeclHandler = _forbid
    parser.EntityDeclHandler = _forbid
    parser.UnparsedEntityDeclHandler = _forbid
    parser.ExternalEntityRefHandler = _forbid  # type: ignore[assignment]
    try:
        parser.Parse(data, True)
    except _Forbidden:
        raise UnsupportedImport("Il file XML contiene una DTD: per sicurezza non si legge") from None
    except expat.ExpatError as exc:
        raise UnsupportedImport(f"Il file XML non è leggibile ({exc})") from None


def parse_xml(data: bytes) -> ET.Element:
    """XML da un file dell'utente: niente DTD né entità (bomba di espansione, file esterni), niente file enormi."""
    if len(data) > MAX_XML:
        raise UnsupportedImport("File XML troppo grande per un CV")
    _check_no_dtd(data)
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        raise UnsupportedImport(f"Il file XML non è leggibile ({exc})") from None


def xml_from_pdf(data: bytes) -> bytes:
    """Il PDF dell'editor Europass porta il CV come allegato `attachment.xml`."""
    try:
        attachments = PdfReader(io.BytesIO(data)).attachments
        for name in attachments:
            if name.lower().endswith(".xml") and attachments[name]:
                return attachments[name][0]
    except Exception:  # noqa: BLE001 - un PDF rovinato fa uscire di tutto da pypdf (ricorsione, zlib, indici)
        logger.warning("PDF Europass non leggibile", exc_info=True)  # la classe dell'errore resta nel log
        raise UnsupportedImport("PDF non leggibile: il file è rovinato. Riscaricalo dall'editor Europass") from None
    raise UnsupportedImport("Questo PDF non è un CV Europass: manca il file XML che l'editor Europass mette "
                            "dentro il PDF. Scarica il CV da Europass in formato XML o PDF e riprova.")


def _t(node: ET.Element | None, path: str) -> str:
    found = node.find(path, NS) if node is not None else None
    return (found.text or "").strip() if found is not None else ""


def read_candidate(root: ET.Element) -> ImportResult:
    items: list[ImportItem] = []
    person = root.find("e:CandidatePerson", NS)
    _basics(person, root.find("e:CandidateProfile", NS), items)
    profile = root.find("e:CandidateProfile", NS)
    for mother in person.findall("e:PrimaryLanguageCode", NS) if person is not None else []:
        collect(items, "languages", {"language": language_name(mother.text), "fluency": NATIVE})
    if profile is not None:
        _work(profile, items)
        _education(profile, items)
        _languages(profile, items)
        names = [_t(c, "hr:CompetencyName") for c in profile.findall("e:Skills//e:PersonCompetency", NS)]
        for name in names:
            collect(items, "skills", {"name": name})
        licences = [_t(lic, "hr:LicenseTypeCode") for lic in profile.findall("eures:Licenses/eures:License", NS)]
        collect(items, "patenti", {"categorie": licences})
    return ImportResult(format="europass", items=items)


def _basics(person: ET.Element | None, profile: ET.Element | None, items: list[ImportItem]) -> None:
    if person is None:
        return
    fields: dict[str, object] = {
        "name": " ".join(filter(None, (_t(person, "e:PersonName/oa:GivenName"),
                                       _t(person, "e:PersonName/hr:FamilyName"))))}
    social = ""
    for comm in person.findall("e:Communication", NS):
        channel = _t(comm, "e:ChannelCode").lower()
        if channel == "email":
            fields.setdefault("email", _t(comm, "oa:URI"))
        elif channel == "telephone":
            prefix = _t(comm, "e:CountryDialing")
            fields.setdefault("phone", f"+{prefix} {_t(comm, 'oa:DialNumber')}" if prefix else _t(comm, "oa:DialNumber"))
        elif channel == "web":
            fields.setdefault("url", _t(comm, "oa:URI"))
        elif channel == "social media":
            social = social or _t(comm, "oa:URI")
        address = comm.find("e:Address", NS)
        if address is not None and "location" not in fields:
            fields["location"] = {"address": _t(address, "oa:AddressLine"), "city": _t(address, "oa:CityName"),
                                  "postalCode": _t(address, "oa:PostalCode"),
                                  "countryCode": _t(address, "e:CountryCode").upper()}
    if social and not fields.get("url"):
        fields["url"] = social
    fields["birthDate"] = _t(person, "hr:BirthDate")
    text, bullets = html_text(_t(profile, "hr:ExecutiveSummary"))
    fields["summary"] = "\n".join(filter(None, [text, *bullets]))
    basics_items(items, fields)


def _work(profile: ET.Element, items: list[ImportItem]) -> None:
    for employer in profile.findall("e:EmploymentHistory/e:EmployerHistory", NS):
        company = _t(employer, "hr:OrganizationName")
        employer_city = _t(employer, "e:OrganizationContact/e:Communication/e:Address/oa:CityName")
        for position in employer.findall("e:PositionHistory", NS):
            summary, highlights = html_text(_t(position, "oa:Description"))
            current = _t(position, "eures:EmploymentPeriod/hr:CurrentIndicator").lower() == "true"
            collect(items, "work", {
                "name": company, "position": _t(position, "e:PositionTitle"),
                "startDate": iso_month(_t(position, "eures:EmploymentPeriod/eures:StartDate/hr:FormattedDateTime")),
                "endDate": None if current else iso_month(
                    _t(position, "eures:EmploymentPeriod/eures:EndDate/hr:FormattedDateTime")),
                "location": _t(position, "e:City") or employer_city, "summary": summary, "highlights": highlights})


def _education(profile: ET.Element, items: list[ImportItem]) -> None:
    for school in profile.findall("e:EducationHistory/e:EducationOrganizationAttendance", NS):
        area, _ = html_text(_t(school, "e:EducationDegree/e:OccupationalSkillsCovered"))
        collect(items, "education", {
            "institution": _t(school, "hr:OrganizationName"),
            "startDate": iso_month(_t(school, "e:AttendancePeriod/e:StartDate/hr:FormattedDateTime")),
            "endDate": iso_month(_t(school, "e:AttendancePeriod/e:EndDate/hr:FormattedDateTime")),
            "studyType": _t(school, "e:EducationDegree/hr:DegreeName"),
            "area": _t(school, "e:EducationDegree/e:FieldOfStudy") or area,
            "score": _t(school, "e:EducationDegree/e:FinalGrade/hr:ScoreText")})


def _languages(profile: ET.Element, items: list[ImportItem]) -> None:
    for comp in profile.findall("e:PersonQualifications/e:PersonCompetency", NS):
        if _t(comp, "hr:TaxonomyID").lower() != "language":
            continue
        cid = comp.find("e:CompetencyID", NS)
        label = (cid.text or "").strip() if cid is not None else ""
        name = label if cid is not None and cid.get("schemeName") == "FREE_TEXT" else language_name(label)
        levels = [_t(d, "eures:Score/hr:ScoreText") for d in comp.findall("eures:CompetencyDimension", NS)]
        collect(items, "languages", {"language": name, "fluency": common_level(levels)})
