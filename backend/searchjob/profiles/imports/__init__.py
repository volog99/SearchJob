"""Profilo da file esterni (spec C §2.4): archivio LinkedIn, CV Europass (XML, PDF, vecchio v3 XML/JSON) ed export
Europass. Niente AI e niente accesso a LinkedIn: si leggono solo i file scelti dall'utente, che sceglie cosa entra.

Interfaccia: `read_import` → anteprima (`preview`) → `apply_choices`; `to_europass_xml` per l'export.
"""

import json
from pathlib import PurePosixPath

from searchjob.profiles.imports.common import (
    ImportItem,
    ImportResult,
    Origin,
    UnsupportedImport,
)
from searchjob.profiles.imports.europass import parse_xml, read_candidate, xml_from_pdf
from searchjob.profiles.imports.europass_export import to_europass_xml
from searchjob.profiles.imports.europass_v3 import read_skillspassport, xml_to_dict
from searchjob.profiles.imports.linkedin import is_linkedin_archive, read_archive
from searchjob.profiles.imports.review import (
    ImportChoice,
    ImportPreviewItem,
    ImportSummary,
    apply_choices,
    preview,
)

__all__ = ["ImportSummary", "ImportChoice", "ImportItem", "ImportResult", "Origin", "ImportPreviewItem", "UnsupportedImport",
           "apply_choices", "is_linkedin_archive", "preview", "read_import", "to_europass_xml"]

EXTENSIONS = (".zip", ".xml", ".pdf", ".json")


def _from_xml(data: bytes) -> ImportResult:
    root = parse_xml(data)
    tag = root.tag.split("}")[-1]
    if tag == "Candidate":
        return read_candidate(root)
    if tag == "SkillsPassport":
        return read_skillspassport(xml_to_dict(root))
    raise UnsupportedImport("Questo XML non è un CV Europass")


def read_import(filename: str, data: bytes) -> ImportResult:
    """Legge il file e propone le voci; solleva `UnsupportedImport` con un messaggio per l'utente."""
    ext = PurePosixPath(filename.lower()).suffix
    if ext == ".zip":
        return read_archive(data)
    if ext == ".xml":
        return _from_xml(data)
    if ext == ".pdf":
        return _from_xml(xml_from_pdf(data))
    if ext == ".json":
        try:
            passport = json.loads(data.decode("utf-8-sig")).get("SkillsPassport")
        except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
            passport = None
        if not isinstance(passport, dict):
            raise UnsupportedImport("Questo JSON non è un CV Europass (SkillsPassport)")
        return read_skillspassport(passport)
    raise UnsupportedImport("Formato non supportato: carica lo ZIP di LinkedIn o un CV Europass (XML, PDF o JSON)")
