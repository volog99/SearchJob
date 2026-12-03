"""Classificazioni ufficiali ISTAT in locale (T17, spec connettori e carriera §2.8).

- CP2021 (professioni, 5 cifre) con il raccordo ISTAT verso ISCO-08 (3 cifre), per legare le mansioni ESCO;
- ATECO 2025 fino alla classe (4 cifre), per il settore delle aziende;
- un abbinamento indicativo ATECO → CCNL dell'archivio CNEL (non ufficiale).
Dati ISTAT, licenza CC BY 4.0; gli estratti si rigenerano con `scripts/raccordi_istat.py`. Nessuna rete.
"""

import csv
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import yaml  # type: ignore[import-untyped]

DATA = Path(__file__).parent / "data"


@dataclass(frozen=True)
class Occupation:
    code: str  # CP2021, es. "2.7.1.1.1"
    name: str
    isco: str  # gruppo ISCO-08 a 3 cifre


@dataclass(frozen=True)
class Activity:
    code: str  # ATECO 2025, es. "47.11"
    title: str
    level: int  # 1 sezione, 2 divisione, 3 gruppo, 4 classe


def _rows(name: str) -> list[dict[str, str]]:
    with (DATA / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@cache
def all_occupations() -> tuple[Occupation, ...]:
    return tuple(Occupation(r["codice"], r["nome"], r["isco"]) for r in _rows("cp2021.csv"))


@cache
def _occupations() -> dict[str, Occupation]:
    return {o.code: o for o in all_occupations()}


@cache
def _activities() -> dict[str, Activity]:
    return {r["codice"]: Activity(r["codice"], r["titolo"], int(r["livello"])) for r in _rows("ateco2025.csv")}


@cache
def ccnl_mapping() -> dict[str, list[str]]:
    data = yaml.safe_load((DATA / "ateco_ccnl.yaml").read_text(encoding="utf-8")) or {}
    return {str(k): list(v) for k, v in (data.get("ccnl") or {}).items()}


def occupation(cp: str | None) -> Occupation | None:
    return _occupations().get((cp or "").strip())


def occupations_for_isco(isco: str | None) -> list[Occupation]:
    """Unità CP2021 del gruppo ISCO-08 (il codice ESCO a 4 cifre si legge dalle prime 3)."""
    group = (isco or "").strip()[:3]
    if len(group) != 3 or not group.isdigit():
        return []
    return [o for o in all_occupations() if o.isco == group]


def _prefixes(code: str) -> list[str]:
    """Da «47.11.10» a ["47.11.10", "47.11.1", "47.11", "47.1", "47"]."""
    code = code.strip().upper()
    if re.fullmatch(r"[A-Z]", code):  # sezione
        return [code]
    if not re.fullmatch(r"\d[\d.]*", code):
        return []
    out = []
    while code:
        out.append(code)
        code = code[:-1].rstrip(".")
    return out


def activity(ateco: str | None) -> Activity | None:
    """Voce ATECO 2025; le sottocategorie (5-6 cifre) ricadono sulla classe."""
    table = _activities()
    return next((table[p] for p in _prefixes(ateco or "") if p in table), None)


def ccnl_for_ateco(ateco: str | None) -> list[str]:
    """Codici CNEL probabili per il settore (indicativi): vince il prefisso ATECO più lungo."""
    mapping = ccnl_mapping()
    return next((list(mapping[p]) for p in _prefixes(ateco or "") if p in mapping), [])
