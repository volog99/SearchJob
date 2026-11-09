# Forme societarie italiane adattate da cleanco (MIT), cleanco/termdata.py.
"""Deduplica delle aziende trovate da fonti diverse: stesso dominio, oppure nome normalizzato molto
simile (rapidfuzz) nello stesso comune o senza comune noto."""

import re

from rapidfuzz import fuzz

from searchjob.companies.models import CompanyCandidate

LEGAL = ("s.c.a.r.l.", "scarl", "soc. coop.", "soc coop", "società cooperativa", "societa cooperativa",
         "cooperativa", "s.r.l.s.", "srls", "s.r.l.", "srl", "s.p.a.", "spa", "s.n.c.", "snc", "s.a.s.", "sas",
         "s.s.", "s.a.p.a.", "sapa", "& c.", "e c.", "coop.", "coop")
SIMILAR = 90


def normalize_name(name: str) -> str:
    text = f" {name.lower()} "
    for form in LEGAL:
        text = re.sub(rf"(?<![\w]){re.escape(form)}(?![\w])", " ", text)
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", text)).strip()


def _same(a: CompanyCandidate, b: CompanyCandidate) -> bool:
    if a.domain and b.domain:
        return a.domain == b.domain
    if a.place_id and b.place_id:
        return a.place_id == b.place_id
    na, nb = normalize_name(a.name), normalize_name(b.name)
    if not na or not nb or fuzz.ratio(na, nb) < SIMILAR:
        return False
    return not (a.municipality and b.municipality and a.municipality.lower() != b.municipality.lower())


def _merge(a: CompanyCandidate, b: CompanyCandidate) -> CompanyCandidate:
    data = a.model_dump()
    for key, value in b.model_dump().items():
        if key == "found_by":
            data[key] = list(dict.fromkeys([*a.found_by, *b.found_by]))
        elif not data.get(key) and value:
            data[key] = value
    return CompanyCandidate(**data)


def dedup(candidates: list[CompanyCandidate]) -> list[CompanyCandidate]:
    out: list[CompanyCandidate] = []
    for cand in candidates:
        index = next((i for i, kept in enumerate(out) if _same(kept, cand)), None)
        if index is None:
            out.append(cand)
        else:
            out[index] = _merge(out[index], cand)
    return out
