"""Vecchio CV Europass v3 «SkillsPassport» (fino al 2020), in XML o JSON: molti CV salvati sono ancora così.

Struttura verificata sugli esempi ufficiali di europass/ewa-cedefop (solo il formato: quel codice è AGPL/EUPL e non
si copia). L'XML mette gli elenchi in un contenitore (`WorkExperienceList/WorkExperience`), il JSON no
(`WorkExperience: [...]`); le date XML sono attributi (`year`, `month="--03"`), quelle JSON chiavi (`Year`, `Month`).
"""

import xml.etree.ElementTree as ET
from typing import Any

from searchjob.profiles.imports.common import (
    NATIVE,
    ImportItem,
    ImportResult,
    basics_items,
    collect,
    common_level,
    html_text,
    language_name,
)

LEVELS = ("Listening", "Reading", "SpokenInteraction", "SpokenProduction", "Writing")


def xml_to_dict(node: ET.Element) -> Any:
    """Elemento XML → dizionario come il JSON v3: figli ripetuti in elenco, attributi con la maiuscola (`Year`)."""
    children = list(node)
    if not children and not node.attrib:
        return (node.text or "").strip()
    out: dict[str, Any] = {k[:1].upper() + k[1:]: v for k, v in node.attrib.items()}
    for child in children:
        tag = child.tag.split("}")[-1]
        value = xml_to_dict(child)
        if tag in out:
            out[tag] = out[tag] if isinstance(out[tag], list) else [out[tag]]
            out[tag].append(value)
        else:
            out[tag] = value
    return out


def _get(data: Any, *path: str) -> Any:
    for key in path:
        data = data.get(key) if isinstance(data, dict) else None
    return data


def _s(data: Any, *path: str) -> str:
    value = _get(data, *path)
    return str(value).strip() if isinstance(value, str | int | float) and not isinstance(value, bool) else ""


def _list(data: Any, name: str) -> list[Any]:
    """`XList/X` (XML) o `X` (JSON), una voce sola o un elenco."""
    value = _get(data, f"{name}List", name) if isinstance(_get(data, f"{name}List"), dict) else _get(data, name)
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _date(data: Any, *, day: bool = False) -> str | None:
    if not isinstance(data, dict):
        return None
    year = _s(data, "Year").lstrip("-")
    month = _s(data, "Month").lstrip("-")
    if not year.isdigit():
        return None
    if not month.isdigit():
        return year
    out = f"{int(year):04d}-{int(month):02d}"
    days = _s(data, "Day").lstrip("-")
    return f"{out}-{int(days):02d}" if day and days.isdigit() else out


def read_skillspassport(passport: dict[str, Any]) -> ImportResult:
    learner = _get(passport, "LearnerInfo") or {}
    items: list[ImportItem] = []
    ident = _get(learner, "Identification") or {}
    contact = _get(ident, "ContactInfo") or {}
    address = _get(contact, "Address", "Contact") or {}
    phones = _list(contact, "Telephone")
    sites = _list(contact, "Website")
    summary, _ = html_text(_s(learner, "Headline", "Description", "Label"))
    basics_items(items, {
        "name": " ".join(filter(None, (_s(ident, "PersonName", "FirstName"), _s(ident, "PersonName", "Surname")))),
        "label": summary,
        "email": _s(contact, "Email", "Contact"),
        "phone": _s(phones[0], "Contact") if phones else None,
        "url": _s(sites[0], "Contact") if sites else None,
        "birthDate": _date(_get(ident, "Demographics", "Birthdate"), day=True),
        "location": {"address": _s(address, "AddressLine"), "city": _s(address, "Municipality"),
                     "postalCode": _s(address, "PostalCode"), "countryCode": _s(address, "Country", "Code").upper()}})
    for work in _list(learner, "WorkExperience"):
        text, bullets = html_text(_s(work, "Activities"))
        current = _s(work, "Period", "Current").lower() == "true" or _get(work, "Period", "Current") is True
        collect(items, "work", {
            "name": _s(work, "Employer", "Name"), "position": _s(work, "Position", "Label"),
            "startDate": _date(_get(work, "Period", "From")),
            "endDate": None if current else _date(_get(work, "Period", "To")),
            "location": _s(work, "Employer", "ContactInfo", "Address", "Contact", "Municipality"),
            "summary": text, "highlights": bullets})
    for school in _list(learner, "Education"):
        collect(items, "education", {
            "institution": _s(school, "Organisation", "Name"), "studyType": _s(school, "Title"),
            "startDate": _date(_get(school, "Period", "From")), "endDate": _date(_get(school, "Period", "To"))})
    linguistic = _get(learner, "Skills", "Linguistic") or {}
    for mother in _list(linguistic, "MotherTongue"):
        name = _s(mother, "Description", "Label") or language_name(_s(mother, "Description", "Code"))
        collect(items, "languages", {"language": name, "fluency": NATIVE})
    for foreign in _list(linguistic, "ForeignLanguage"):
        name = _s(foreign, "Description", "Label") or language_name(_s(foreign, "Description", "Code"))
        levels = [_s(foreign, "ProficiencyLevel", level) for level in LEVELS]
        collect(items, "languages", {"language": name, "fluency": common_level(levels)})
    driving = _get(learner, "Skills", "Driving", "Description")
    licences = _get(driving, "Licence") if isinstance(driving, dict) else driving
    collect(items, "patenti", {"categorie": licences if isinstance(licences, list) else [licences]})
    return ImportResult(format="europass", items=items)
