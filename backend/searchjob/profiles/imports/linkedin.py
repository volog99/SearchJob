"""Archivio LinkedIn («Impostazioni → Privacy dei dati → Scarica i tuoi dati»): CSV dentro uno ZIP.

Intestazioni dei CSV verificate su export reali pubblicati da progetti MIT (cgdops/project-clearspace,
remixed2/linkedin-zip-parser). Si leggono SOLO i dati dell'utente: mai collegamenti, messaggi o altri dati di terzi.
"""

import csv
import io
import re
import zipfile
import zlib
from collections.abc import Callable
from pathlib import PurePosixPath

from searchjob.profiles.dates import parse_it_date
from searchjob.profiles.imports.common import (
    ImportItem,
    ImportResult,
    UnsupportedImport,
    basics_items,
    collect,
)

MAX_CSV = 5 * 1024 * 1024  # un CSV del profilo pesa pochi kB: oltre è un archivio sospetto
SECTIONS = ("Profile.csv", "Positions.csv", "Education.csv", "Skills.csv", "Languages.csv", "Certifications.csv")
CONTACTS = ("Email Addresses.csv", "PhoneNumbers.csv")  # i propri contatti, se l'archivio li ha
_EN_MONTHS = {m: i + 1 for i, m in enumerate(
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))}
PROFICIENCY = {
    "native or bilingual proficiency": "Madrelingua",
    "full professional proficiency": "Professionale completa",
    "professional working proficiency": "Professionale",
    "limited working proficiency": "Limitata",
    "elementary proficiency": "Elementare",
}


# ZIP rovinato (CRC, troncato), cifrato (RuntimeError) o con una compressione sconosciuta (NotImplementedError)
ZIP_ERRORS = (zipfile.BadZipFile, zipfile.LargeZipFile, RuntimeError, NotImplementedError, EOFError, OSError,
              ValueError, zlib.error)
BROKEN = "L'archivio è rovinato o protetto da password: riscaricalo da LinkedIn → Impostazioni → Privacy dei dati"
PROFILE_HEADERS = {"first name", "last name", "headline"}  # intestazioni di Profile.csv nell'export di LinkedIn


def _open(data: bytes) -> tuple[zipfile.ZipFile, dict[str, zipfile.ZipInfo]] | None:
    """CSV dell'archivio per nome (senza maiuscole), alla radice o dentro una sola cartella in cima."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        infos = archive.infolist()
    except ZIP_ERRORS:
        return None
    return archive, {PurePosixPath(i.filename).name.lower(): i for i in infos
                     if not i.is_dir() and i.filename.lower().endswith(".csv")
                     and len(PurePosixPath(i.filename).parts) <= 2}


def _reader(archive: zipfile.ZipFile, info: zipfile.ZipInfo) -> csv.DictReader[str]:
    if info.file_size > MAX_CSV:
        raise UnsupportedImport(f"{PurePosixPath(info.filename).name}: file troppo grande per un profilo LinkedIn")
    text = archive.read(info).decode("utf-8-sig", errors="replace").replace("\r\n", "\n")
    lines = text.splitlines(keepends=True)
    start = 0
    if lines and lines[0].lower().startswith("notes:"):  # preambolo di alcuni CSV: fino alla prima riga vuota
        start = next((i + 1 for i, line in enumerate(lines) if not line.strip()), len(lines))
    return csv.DictReader(io.StringIO("".join(lines[start:])))


def is_linkedin_archive(data: bytes) -> bool:
    """Lo ZIP di «Scarica i tuoi dati»: Profile.csv con le intestazioni di LinkedIn, più Positions o Skills."""
    opened = _open(data)
    if not opened or "profile.csv" not in opened[1] or not {"positions.csv", "skills.csv"} & opened[1].keys():
        return False
    try:
        fields = _reader(opened[0], opened[1]["profile.csv"]).fieldnames or []
    except (UnsupportedImport, csv.Error, *ZIP_ERRORS):
        return False
    return PROFILE_HEADERS <= {f.strip().lower() for f in fields}


def _rows(archive: zipfile.ZipFile, info: zipfile.ZipInfo) -> list[dict[str, str]]:
    # una riga con più colonne dell'intestazione mette il resto sotto la chiave None, in una lista: si scarta
    return [{k.strip().lower(): v.strip() for k, v in row.items() if isinstance(k, str) and isinstance(v, str)}
            for row in _reader(archive, info)]


def _get(row: dict[str, str], *names: str) -> str:
    """Prima colonna presente tra i nomi possibili (gli export cambiano qualche intestazione negli anni)."""
    return next((row[n] for n in names if row.get(n)), "")


def _date(value: str) -> str | None:
    """«Jan 2024», «Mar 10, 1985», «2013», «gen 2024» → «2024-01», «1985-03», «2013». «Present» → nessuna fine."""
    s = value.strip().lower()
    if m := re.fullmatch(r"([a-z]{3})[a-z]*\.?\s+(?:\d{1,2},?\s+)?(\d{4})", s):
        if m.group(1) in _EN_MONTHS:
            return f"{m.group(2)}-{_EN_MONTHS[m.group(1)]:02d}"
    date = parse_it_date(s)
    return date.to_iso() if date else None


def _birth(value: str) -> str | None:
    """Solo una data completa con l'anno («Mar 10, 1985» o «10 Mar 1985»); senza anno si lascia vuota."""
    s = value.strip().lower()
    m = re.fullmatch(r"([a-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})", s) or re.fullmatch(
        r"(\d{1,2})\s+([a-z]{3})[a-z]*\.?\s+(\d{4})", s)
    if not m:
        return None
    month, day = (m.group(1), m.group(2)) if m.group(1).isalpha() else (m.group(2), m.group(1))
    return f"{m.group(3)}-{_EN_MONTHS[month]:02d}-{int(day):02d}" if month in _EN_MONTHS else None


def _profile(rows: list[dict[str, str]], items: list[ImportItem]) -> None:
    for row in rows[:1]:
        websites = re.findall(r"https?://[^\s,\]]+", _get(row, "websites"))
        basics_items(items, {
            "name": " ".join(filter(None, (_get(row, "first name"), _get(row, "last name")))),
            "label": _get(row, "headline"), "summary": _get(row, "summary"),
            "url": websites[0] if websites else None, "birthDate": _birth(_get(row, "birth date")),
            "location": {"city": _get(row, "geo location", "location").split(",")[0],
                         "postalCode": _get(row, "zip code")}})


def _contacts(name: str, rows: list[dict[str, str]], items: list[ImportItem]) -> None:
    if name == "email addresses.csv":
        primary = [r for r in rows if _get(r, "primary").lower() in ("yes", "sì", "si", "true")] or rows
        basics_items(items, {"email": _get(primary[0], "email address") if primary else None})
    elif rows:
        basics_items(items, {"phone": _get(rows[0], "number")})


def _positions(rows: list[dict[str, str]], items: list[ImportItem]) -> None:
    for r in rows:
        collect(items, "work", {"name": _get(r, "company name"), "position": _get(r, "title"),
                                "location": _get(r, "location"), "summary": _get(r, "description"),
                                "startDate": _date(_get(r, "started on")), "endDate": _date(_get(r, "finished on"))})


def _education(rows: list[dict[str, str]], items: list[ImportItem]) -> None:
    for r in rows:
        collect(items, "education", {"institution": _get(r, "school name"), "studyType": _get(r, "degree name"),
                                     "area": _get(r, "field of study"),
                                     "startDate": _date(_get(r, "start date")), "endDate": _date(_get(r, "end date"))})


def _skills(rows: list[dict[str, str]], items: list[ImportItem]) -> None:
    for r in rows:
        collect(items, "skills", {"name": _get(r, "name", "skill")})


def _languages(rows: list[dict[str, str]], items: list[ImportItem]) -> None:
    for r in rows:
        level = _get(r, "proficiency")
        collect(items, "languages", {"language": _get(r, "name", "language"),
                                     "fluency": PROFICIENCY.get(level.lower(), level)})


def _certifications(rows: list[dict[str, str]], items: list[ImportItem]) -> None:
    for r in rows:
        collect(items, "certificates", {"name": _get(r, "name"), "issuer": _get(r, "authority"),
                                        "date": _date(_get(r, "started on"))})


_READERS: dict[str, Callable[[list[dict[str, str]], list[ImportItem]], None]] = {
    "profile.csv": _profile, "positions.csv": _positions, "education.csv": _education, "skills.csv": _skills,
    "languages.csv": _languages, "certifications.csv": _certifications}


def read_archive(data: bytes) -> ImportResult:
    opened = _open(data)
    if not opened or not any(name.lower() in opened[1] for name in SECTIONS):
        raise UnsupportedImport("Non sembra l'archivio di LinkedIn: mancano Profile.csv, Positions.csv e gli altri "
                                "file del profilo. Scaricalo da LinkedIn → Impostazioni → Privacy dei dati.")
    try:
        return _read(*opened)
    except csv.Error as exc:  # es. un campo oltre il limite del modulo csv
        raise UnsupportedImport(f"Un file dell'archivio LinkedIn non è un CSV leggibile ({exc})") from None
    except ZIP_ERRORS:
        raise UnsupportedImport(BROKEN) from None


def _read(archive: zipfile.ZipFile, files: dict[str, zipfile.ZipInfo]) -> ImportResult:
    items: list[ImportItem] = []
    notes: list[str] = []
    for name in SECTIONS:
        info = files.get(name.lower())
        rows = _rows(archive, info) if info else []
        if not info:
            notes.append(f"{name} non è nell'archivio")
        elif not rows:
            notes.append(f"{name} è vuoto")
        _READERS[name.lower()](rows, items)
    for name in CONTACTS:
        if info := files.get(name.lower()):
            _contacts(name.lower(), _rows(archive, info), items)
    return ImportResult(format="linkedin", items=_basics_first(items), notes=notes)


def _basics_first(items: list[ImportItem]) -> list[ImportItem]:
    return sorted(items, key=lambda i: i.path != "basics")
