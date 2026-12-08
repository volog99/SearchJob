"""Scheda personale: schema JSON Resume esteso con campi italiani. Tutti i campi sono facoltativi."""

import re
import uuid
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Source(BaseModel):
    document_id: uuid.UUID | None = None
    manual: bool = False
    origin: Literal["linkedin", "europass"] | None = None  # importato da un file scelto dall'utente (spec C §2.4)


class _Item(BaseModel):
    model_config = ConfigDict(extra="ignore")
    source: Source = Field(default_factory=Source)
    manual_fields: list[str] = []  # campi cambiati a mano dopo la lettura («inserito a mano», F39)


class Location(BaseModel):
    model_config = ConfigDict(extra="ignore")
    address: str | None = None
    postalCode: str | None = None
    city: str | None = None
    region: str | None = None
    countryCode: str | None = None


class Basics(BaseModel):
    model_config = ConfigDict(extra="ignore")
    name: str | None = None
    label: str | None = None
    email: str | None = None
    phone: str | None = None
    url: str | None = None
    summary: str | None = None
    birthDate: str | None = None
    citizenship: str | None = None  # solo locale, per i requisiti dei concorsi: mai al cloud (CLOUD_EXCLUDED_BASICS)
    location: Location = Field(default_factory=Location)
    manual_fields: list[str] = []  # campi scritti a mano («inserito da te»); `location.city` per il comune


class WorkItem(_Item):
    name: str | None = None
    position: str | None = None
    location: str | None = None
    contract: str | None = None
    startDate: str | None = None
    endDate: str | None = None
    summary: str | None = None
    highlights: list[str] = []


class EducationItem(_Item):
    institution: str | None = None
    area: str | None = None
    studyType: str | None = None
    startDate: str | None = None
    endDate: str | None = None
    score: str | None = None


class Skill(_Item):
    name: str | None = None
    level: str | None = None
    keywords: list[str] = []


class Language(_Item):
    language: str | None = None
    fluency: str | None = None


class Certificate(_Item):
    name: str | None = None
    date: str | None = None
    issuer: str | None = None


class Patente(_Item):
    categorie: list[str] = []
    cqc: bool = False
    scadenza: str | None = None


class Attestato(_Item):
    nome: str | None = None
    ente: str | None = None
    data: str | None = None
    scadenza: str | None = None
    durata: str | None = None  # «4 ore» (F37)
    esito: str | None = None  # «positivo», «idoneo»…
    numero: str | None = None  # numero dell'attestato


class Albo(_Item):
    """Iscrizione a un ordine o albo professionale (concorsi, spec funzioni §2.8): solo locale, mai al cloud."""
    nome: str | None = None
    provincia: str | None = None
    numero: str | None = None


class Sheet(BaseModel):
    model_config = ConfigDict(extra="ignore")
    basics: Basics = Field(default_factory=Basics)
    work: list[WorkItem] = []
    education: list[EducationItem] = []
    skills: list[Skill] = []
    languages: list[Language] = []
    certificates: list[Certificate] = []
    patenti: list[Patente] = []
    attestati: list[Attestato] = []
    albi: list[Albo] = []
    disponibilita: str | None = None


_LISTS = {"work": WorkItem, "education": EducationItem, "skills": Skill, "languages": Language,
          "certificates": Certificate, "patenti": Patente, "attestati": Attestato,
          "albi": Albo}
_KEY_FIELDS = {"work": "name", "education": "institution", "skills": "name", "languages": "language",
               "certificates": "name", "patenti": None, "attestati": "nome",
               "albi": "nome"}


class Patch(BaseModel):
    op: Literal["add", "update"]
    path: str
    value: dict[str, Any]
    source: Source = Field(default_factory=Source)

    @model_validator(mode="after")
    def _no_update_on_whole_list(self) -> Patch:
        """Un `update` su un elenco intero (work, skills…) lo azzererebbe: serve l'indice («work/0»)."""
        if self.op == "update" and self.path in _LISTS:
            raise ValueError(f"Aggiornamento dell'elenco «{self.path}» senza indice")
        return self


class Conflict(BaseModel):
    path: str
    current: dict[str, Any]
    proposed: dict[str, Any]


def normalize_name(name: str | None) -> str:
    """Nome confrontabile: minuscolo, senza punteggiatura né forme societarie (srl, spa…)."""
    s = re.sub(r"[^\w ]", " ", (name or "").lower())
    s = re.sub(r"\b(s ?r ?l|s ?p ?a|s ?n ?c|s ?a ?s|srls|soc coop|spa|srl)\b", " ", s)
    return " ".join(s.split())


def apply_patch(sheet: Sheet, patch: Patch) -> Sheet:
    data = sheet.model_dump(mode="json")
    source = patch.source.model_dump(mode="json")
    if patch.op == "add" and patch.path in _LISTS:
        data[patch.path].append({**patch.value, "source": source})
    elif patch.op == "update" and patch.path == "basics":
        value = {k: v for k, v in patch.value.items() if k != "manual_fields" or patch.source.manual}
        location = {**data["basics"].get("location", {}), **value.get("location", {})}
        data["basics"] = {**data["basics"], **value, "location": location}
    elif patch.op == "update" and "/" in patch.path:
        name, index = patch.path.split("/", 1)
        data[name][int(index)] = {**data[name][int(index)], **patch.value, "source": source}
    elif patch.op == "update":
        data[patch.path] = patch.value.get("value")
    else:
        raise ValueError(f"Patch non supportata: {patch.op} {patch.path}")
    return Sheet.model_validate(data)


def conflicts(sheet: Sheet, patch: Patch) -> list[Conflict]:
    found: list[Conflict] = []
    if patch.op == "add" and _KEY_FIELDS.get(patch.path):
        key = _KEY_FIELDS[patch.path]
        for i, item in enumerate(getattr(sheet, patch.path)):
            current = item.model_dump(mode="json", exclude={"source"})
            if not key or normalize_name(current.get(key)) != normalize_name(patch.value.get(key)):
                continue
            differing = {k for k, v in patch.value.items() if v and current.get(k) and k != key
                         and str(current[k]).strip() != str(v).strip()}
            if differing:
                found.append(Conflict(path=f"{patch.path}/{i}", current=current, proposed=patch.value))
    elif patch.op == "update" and patch.path == "basics":
        current = sheet.basics.model_dump(mode="json")
        if any(v and current.get(k) and current[k] != v for k, v in patch.value.items() if k != "location"):
            found.append(Conflict(path="basics", current=current, proposed=patch.value))
    return found


def split_name(full: str | None) -> tuple[str | None, str | None]:
    """«Maria La Rosa» → («Maria», «La Rosa»): il cognome tiene le particelle (La, Di, De, Lo…)."""
    parts = (full or "").split()
    if not parts:
        return None, None
    return parts[0], " ".join(parts[1:]) or None
