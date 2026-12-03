# Adattato da linkedin-resume-parser/linkedin_resume_parser/europass.py (firedigger, Unlicense)
"""Scheda → CV Europass XML «Candidate», da caricare nell'editor di europass.europa.eu («Importa CV»).

Dall'originale: struttura del documento, intestazioni, periodi e descrizioni in HTML. Cambiato secondo
docs/format.md di J0ker98/europass-cv (CC-BY-4.0, verificato sull'importatore): contatti in `Communication` con
`CountryDialing` obbligatorio, lingue con i livelli QCER, patenti, date con la loro precisione, competenze
senza doppioni (l'editor le rifiuta), certificazioni e attestati come sezione personalizzata (`Others`).
"""

import html
import re
import uuid
import xml.etree.ElementTree as ET

from searchjob.profiles.dates import parse_it_date
from searchjob.profiles.imports.common import language_code
from searchjob.profiles.sheet import Sheet, split_name

NS_DEFAULT = "http://www.europass.eu/1.0"
NS_OA = "http://www.openapplications.org/oagis/9"
NS_HR = "http://www.hr-xml.org/3"
NS_EURES = "http://www.europass_eures.eu/1.0"
NS_XSI = "http://www.w3.org/2001/XMLSchema-instance"
DIMENSIONS = ("CEF-Understanding-Listening", "CEF-Understanding-Reading", "CEF-Speaking-Interaction",
              "CEF-Speaking-Production", "CEF-Writing-Production")
LICENCES = {"AM", "A1", "A2", "A", "B1", "B", "BE", "C1", "C1E", "C", "CE", "D1", "D1E", "D", "DE"}
# Prefissi internazionali più comuni: si cerca il più lungo che combacia; senza «+» si assume l'Italia
_DIALING = {"1", "7", "20", "27", "30", "31", "32", "33", "34", "36", "39", "40", "41", "43", "44", "45", "46",
            "47", "48", "49", "51", "52", "54", "55", "56", "57", "58", "60", "61", "62", "63", "64", "65", "66",
            "81", "82", "84", "86", "90", "91", "92", "93", "94", "95", "98", "212", "213", "216", "220", "221",
            "233", "234", "251", "351", "352", "353", "354", "355", "356", "357", "358", "359", "370", "371",
            "372", "373", "374", "375", "376", "377", "378", "380", "381", "382", "383", "385", "386", "387",
            "389", "420", "421", "423", "880"}
_NATIVE = re.compile(r"madrelingua|nativ|native|bilingu|lingua madre", re.I)


def q(ns: str, tag: str) -> str:
    return f"{{{ns}}}{tag}"


def add_text(parent: ET.Element, ns: str, tag: str, value: str | None, attrs: dict[str, str] | None = None) -> None:
    element = ET.SubElement(parent, q(ns, tag), attrs or {})
    if value:
        element.text = value


def _html(text: str | None, bullets: list[str] | None = None) -> str:
    """Testo → HTML dell'editor (l'XML lo porta «escaped»: ci pensa ElementTree)."""
    parts = [f"<p>{html.escape(line)}</p>" for line in (text or "").splitlines() if line.strip()]
    items = "".join(f"<li>{html.escape(b)}</li>" for b in bullets or [] if b.strip())
    return "".join(parts) + (f"<ul>{items}</ul>" if items else "")


def _date(value: str | None) -> str | None:
    """Data della scheda → «YYYY» o «YYYY-MM» (una data impossibile farebbe rifiutare tutto il file)."""
    date = parse_it_date(value)
    return date.to_iso() if date else None


def _phone(value: str) -> tuple[str, str]:
    digits = re.sub(r"[^\d+]", "", value)
    if digits.startswith("00"):
        digits = "+" + digits[2:]
    if not digits.startswith("+"):
        return "39", digits
    rest = digits[1:]
    prefix = next((rest[:n] for n in (3, 2, 1) if rest[:n] in _DIALING), rest[:2])
    return prefix, rest[len(prefix):]


def _period(parent: ET.Element, ns: str, tag: str, start: str | None, end: str | None, flag: tuple[str, str]) -> None:
    period = ET.SubElement(parent, q(ns, tag))
    start_tag, end_tag = ("StartDate", "EndDate")
    if start := _date(start):
        add_text(ET.SubElement(period, q(ns, start_tag)), NS_HR, "FormattedDateTime", start)
    if end := _date(end):
        add_text(ET.SubElement(period, q(ns, end_tag)), NS_HR, "FormattedDateTime", end)
    add_text(period, *flag, "false" if end else "true")


def _person(parent: ET.Element, sheet: Sheet) -> None:
    b = sheet.basics
    first, last = split_name(b.name)
    person = ET.SubElement(parent, q(NS_DEFAULT, "CandidatePerson"))
    name = ET.SubElement(person, q(NS_DEFAULT, "PersonName"))
    add_text(name, NS_OA, "GivenName", first)
    add_text(name, NS_HR, "FamilyName", last)
    if b.email:
        comm = ET.SubElement(person, q(NS_DEFAULT, "Communication"))
        add_text(comm, NS_DEFAULT, "ChannelCode", "Email")
        add_text(comm, NS_OA, "URI", b.email)
    if b.phone and (number := _phone(b.phone))[1]:
        comm = ET.SubElement(person, q(NS_DEFAULT, "Communication"))
        add_text(comm, NS_DEFAULT, "ChannelCode", "Telephone")
        add_text(comm, NS_DEFAULT, "UseCode", "mobile")
        add_text(comm, NS_DEFAULT, "CountryDialing", number[0])
        add_text(comm, NS_OA, "DialNumber", number[1])
    if b.url:
        comm = ET.SubElement(person, q(NS_DEFAULT, "Communication"))
        add_text(comm, NS_DEFAULT, "ChannelCode", "Web")
        add_text(comm, NS_OA, "URI", b.url)
    loc = b.location
    if loc.address or loc.city or loc.postalCode or loc.countryCode:
        comm = ET.SubElement(person, q(NS_DEFAULT, "Communication"))
        add_text(comm, NS_DEFAULT, "UseCode", "home")
        address = ET.SubElement(comm, q(NS_DEFAULT, "Address"), {"type": "home"})
        for ns, tag, value in ((NS_OA, "AddressLine", loc.address), (NS_OA, "CityName", loc.city),
                               (NS_DEFAULT, "CountryCode", (loc.countryCode or "").lower()),
                               (NS_OA, "PostalCode", loc.postalCode)):
            if value:
                add_text(address, ns, tag, value)
    if b.birthDate and re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", b.birthDate):
        add_text(person, NS_HR, "BirthDate", b.birthDate)
    for lang in sheet.languages:
        if lang.language and _NATIVE.search(lang.fluency or ""):
            code = language_code(lang.language)
            add_text(person, NS_DEFAULT, "PrimaryLanguageCode", code or lang.language,
                     {"name": "NORMAL" if code else "FREE_TEXT"})


def _work(profile: ET.Element, sheet: Sheet) -> bool:
    if not sheet.work:
        return False
    history = ET.SubElement(profile, q(NS_DEFAULT, "EmploymentHistory"))
    for entry in sheet.work:
        employer = ET.SubElement(history, q(NS_DEFAULT, "EmployerHistory"))
        add_text(employer, NS_HR, "OrganizationName", entry.name)
        position = ET.SubElement(employer, q(NS_DEFAULT, "PositionHistory"))
        add_text(position, NS_DEFAULT, "PositionTitle", entry.position, {"typeCode": "FREETEXT"})
        _period(position, NS_EURES, "EmploymentPeriod", entry.startDate, entry.endDate, (NS_HR, "CurrentIndicator"))
        if description := _html(entry.summary, entry.highlights):
            add_text(position, NS_OA, "Description", description)
        if entry.location:
            add_text(position, NS_DEFAULT, "City", entry.location)
    return True


def _education(profile: ET.Element, sheet: Sheet) -> bool:
    if not sheet.education:
        return False
    history = ET.SubElement(profile, q(NS_DEFAULT, "EducationHistory"))
    for entry in sheet.education:
        school = ET.SubElement(history, q(NS_DEFAULT, "EducationOrganizationAttendance"))
        add_text(school, NS_HR, "OrganizationName", entry.institution)
        _period(school, NS_DEFAULT, "AttendancePeriod", entry.startDate, entry.endDate, (NS_DEFAULT, "Ongoing"))
        degree = ET.SubElement(school, q(NS_DEFAULT, "EducationDegree"))
        add_text(degree, NS_HR, "DegreeName", entry.studyType or entry.area)
        if entry.area and entry.studyType:
            add_text(degree, NS_DEFAULT, "OccupationalSkillsCovered", _html(entry.area))
        if entry.score:
            add_text(ET.SubElement(degree, q(NS_DEFAULT, "FinalGrade")), NS_HR, "ScoreText", entry.score)
    return True


def _licences(profile: ET.Element, sheet: Sheet) -> bool:
    codes = list(dict.fromkeys(c.strip().upper() for p in sheet.patenti for c in p.categorie
                               if c.strip().upper() in LICENCES))
    if not codes:
        return False
    licences = ET.SubElement(profile, q(NS_EURES, "Licenses"))
    for code in codes:
        add_text(ET.SubElement(licences, q(NS_EURES, "License")), NS_HR, "LicenseTypeCode", code)
    return True


def _languages(profile: ET.Element, sheet: Sheet) -> bool:
    foreign = [lang for lang in sheet.languages if lang.language and not _NATIVE.search(lang.fluency or "")]
    if not foreign:
        return any(lang.language for lang in sheet.languages)
    quals = ET.SubElement(profile, q(NS_DEFAULT, "PersonQualifications"))
    for lang in foreign:
        comp = ET.SubElement(quals, q(NS_DEFAULT, "PersonCompetency"))
        code = language_code(lang.language)
        add_text(comp, NS_DEFAULT, "CompetencyID", code or lang.language,
                 {"schemeName": "NORMAL" if code else "FREE_TEXT"})
        add_text(comp, NS_HR, "TaxonomyID", "language")
        level = re.search(r"\b([ABC][12])\b", (lang.fluency or "").upper())
        for dimension in DIMENSIONS if level else ():
            dim = ET.SubElement(comp, q(NS_EURES, "CompetencyDimension"))
            add_text(dim, NS_HR, "CompetencyDimensionTypeCode", dimension)
            add_text(ET.SubElement(dim, q(NS_EURES, "Score")), NS_HR, "ScoreText", level.group(1) if level else None)
    return True


def _skills(profile: ET.Element, sheet: Sheet) -> bool:
    names = list({(s.name or "").strip().lower(): (s.name or "").strip() for s in reversed(sheet.skills)
                  if (s.name or "").strip()}.values())[::-1]
    if not names:
        return False
    skills = ET.SubElement(profile, q(NS_DEFAULT, "Skills"))
    for name in names:
        comp = ET.SubElement(skills, q(NS_DEFAULT, "PersonCompetency"))
        add_text(comp, NS_HR, "TaxonomyID", "Digital_Skill")
        add_text(comp, NS_HR, "CompetencyName", name)
    return True


def _others(profile: ET.Element, sheet: Sheet) -> None:
    """Certificazioni e attestati: un `Others` per voce con lo stesso titolo (l'editor tiene solo l'ultimo `Other`)."""
    entries = [(c.name, c.issuer, c.date) for c in sheet.certificates if c.name]
    entries += [(a.nome, a.ente, a.data) for a in sheet.attestati if a.nome]
    for title, issuer, date in entries:
        others = ET.SubElement(profile, q(NS_DEFAULT, "Others"))
        add_text(others, NS_DEFAULT, "Title", "Certificazioni e attestati")
        other = ET.SubElement(others, q(NS_DEFAULT, "Other"))
        add_text(other, NS_DEFAULT, "Title", title)
        if when := _date(date):
            add_text(ET.SubElement(ET.SubElement(other, q(NS_DEFAULT, "Date")), q(NS_DEFAULT, "StartDate")),
                     NS_HR, "FormattedDateTime", when)
        if issuer:
            add_text(other, NS_DEFAULT, "Description", _html(issuer))
    if sheet.disponibilita:
        others = ET.SubElement(profile, q(NS_DEFAULT, "Others"))
        add_text(others, NS_DEFAULT, "Title", "Ulteriori informazioni")
        other = ET.SubElement(others, q(NS_DEFAULT, "Other"))
        add_text(other, NS_DEFAULT, "Title", "Disponibilità")
        add_text(other, NS_DEFAULT, "Description", _html(sheet.disponibilita))


def to_europass_xml(sheet: Sheet) -> bytes:
    for prefix, ns in (("", NS_DEFAULT), ("oa", NS_OA), ("eures", NS_EURES), ("hr", NS_HR), ("xsi", NS_XSI)):
        ET.register_namespace(prefix, ns)
    root = ET.Element(q(NS_DEFAULT, "Candidate"), {q(NS_XSI, "schemaLocation"): f"{NS_DEFAULT} Candidate.xsd"})
    doc_id = uuid.uuid4().hex
    ET.SubElement(root, q(NS_HR, "DocumentID"), {"schemeID": doc_id, "schemeName": "DocumentIdentifier",
                                                  "schemeAgencyName": "EUROPASS", "schemeVersionID": "4.0"})
    _person(root, sheet)
    profile = ET.SubElement(root, q(NS_DEFAULT, "CandidateProfile"), {"languageCode": "it"})
    if summary := _html(sheet.basics.summary):
        add_text(profile, NS_HR, "ExecutiveSummary", summary)
    sections = [title for title, present in (
        ("work-experience", _work(profile, sheet)), ("education-training", _education(profile, sheet)),
        ("driving-licence", _licences(profile, sheet)), ("language", _languages(profile, sheet)),
        ("profile-skills", _skills(profile, sheet))) if present]
    _others(profile, sheet)
    design = ET.SubElement(ET.SubElement(root, q(NS_DEFAULT, "RenderingInformation")), q(NS_DEFAULT, "Design"))
    for tag, value in (("Template", "Template1"), ("Color", "Default"), ("FontSize", "Medium"),
                       ("Logo", "FirstPage"), ("PageNumbers", "true")):
        add_text(design, NS_DEFAULT, tag, value)
    order = ET.SubElement(design, q(NS_DEFAULT, "SectionsOrder"))  # senza, l'editor nasconde le sezioni
    for title in sections:
        add_text(ET.SubElement(order, q(NS_DEFAULT, "Section")), NS_DEFAULT, "Title", title)
    ET.indent(root, space="  ")
    body = ET.tostring(root, encoding="unicode").replace(" />", "/>")
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + body + "\n").encode()
