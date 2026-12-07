"""CCNL e minimi contrattuali (spec Annunci affidabili §6.2): riconoscimento locale del contratto citato
nell'annuncio (archivio con codice CNEL) e confronto della RAL con il minimo del livello. Nessuna AI."""

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

DATA = Path(__file__).parent / "data"
ARCHIVE = DATA / "ccnl.yaml"
MINIMI = DATA / "minimi.yaml"
_ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9}
_LEVEL = [re.compile(p) for p in (r"\b(\d{1,2})\s*(?:°|o)?\s*livell", r"livell\w*\s*(\d{1,2}|[a-d]\d|quadr\w*)\b",
                                  r"\b(i{1,3}|iv|v|vi{1,3}|ix)\s*livell", r"livell\w*\s*(i{1,3}|iv|v|vi{1,3}|ix)\b")]


@dataclass
class CcnlMatch:
    code: str
    name: str
    months: int
    level: str | None


def _fold(text: str) -> str:
    s = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))


@lru_cache
def _archive() -> dict[str, Any]:
    return yaml.safe_load(ARCHIVE.read_text(encoding="utf-8")) or {}


@lru_cache
def _minimi() -> dict[str, Any]:
    return (yaml.safe_load(MINIMI.read_text(encoding="utf-8")) or {}).get("contratti", {}) if MINIMI.exists() else {}


_LANGUAGE_NEAR = re.compile(r"ingles|frances|tedesc|spagnol|lingu|english|conoscenz")


def _level(text: str) -> str | None:
    for pattern in _LEVEL:
        for m in pattern.finditer(text):
            if re.fullmatch(r"[a-c][12]", m.group(1)) and _LANGUAGE_NEAR.search(text[max(0, m.start() - 30):m.start()]):
                continue  # «inglese livello C1» è un livello di lingua, non del CCNL
            value = m.group(1)
            return str(_ROMAN.get(value, value)).upper() if not value.startswith("quadr") else "Q"
    return None


def mentions_ccnl(text: str) -> bool:
    return bool(re.search(_archive()["mention"], _fold(text)))


def match_ccnl(text: str) -> CcnlMatch | None:
    folded = _fold(text)
    mention = re.search(_archive()["mention"], folded)
    if not mention:
        return None
    window = folded[mention.start(): mention.end() + 120]  # il nome del contratto segue la parola «CCNL»
    aliases = sorted(((alias, code) for code, c in _archive()["contratti"].items() for alias in c["alias"]),
                     key=lambda a: -len(a[0]))
    code = next((code for alias, code in aliases if re.search(alias, window)), None)
    if code is None:
        return None
    c = _archive()["contratti"][code]
    return CcnlMatch(code, c["nome"], int(c["mensilita"]), _level(folded))


_PART_TIME_WORDS = re.compile(r"part[\s-]?time|tempo\s+parziale")
_WEEKLY_HOURS = re.compile(r"\b(\d{1,2})\s*(?:h|ore)\s*(?:settimanali|/\s*settimana|a\s+settimana|alla\s+settimana)")
FULL_TIME_HOURS = 36  # i CCNL a tempo pieno vanno da 36 a 40 ore: sotto è un part-time


def _fold_text(text: str) -> str:
    return (text or "").lower()


def _part_time(text: str) -> bool:
    """«Part-time» scritto, o un orario settimanale sotto il tempo pieno («20 ore settimanali»); «40 ore» no."""
    folded = _fold_text(text)
    return bool(_PART_TIME_WORDS.search(folded)) or any(int(h) < FULL_TIME_HOURS
                                                        for h in _WEEKLY_HOURS.findall(folded))


def ccnl_labels(text: str, ral: float | None, cfg: Any) -> list[dict[str, Any]]:
    if not mentions_ccnl(text):
        return [{"kind": "ccnl", "text": "CCNL non indicato", "malus": 0}]
    match = match_ccnl(text)
    if match is None:
        return [{"kind": "ccnl", "text": "CCNL non presente nell'archivio CNEL", "malus": 0}]
    if _part_time(text):
        return []  # minimi a tempo pieno: un part-time non si confronta (servirebbe l'orario esatto)
    table = _minimi().get(match.code) or {}
    minimum = (table.get("livelli") or {}).get(match.level or "")
    if ral and minimum and ral < float(minimum) * int(table.get("mensilita", match.months)):
        return [{"kind": "sotto_minimi", "text": "⚠ Sotto i minimi contrattuali", "malus": cfg.minimi_malus}]
    return []


def minimum_status(text: str, ral: float | None) -> tuple[str, str | None, int | None]:
    """Per il confronto offerte: (etichetta del CCNL, «sopra»|«al minimo»|«sotto»|None, mensilità).

    None se il CCNL è sconosciuto, manca la RAL o il livello, o l'orario è part-time (minimi a tempo pieno)."""
    if not mentions_ccnl(text):
        return "CCNL non indicato", None, None
    match = match_ccnl(text)
    if match is None:
        return "CCNL non presente nell'archivio CNEL", None, None
    label = f"{match.name}" + (f", livello {match.level}" if match.level else "")
    table = _minimi().get(match.code) or {}
    minimum = (table.get("livelli") or {}).get(match.level or "")
    if not ral or not minimum or _part_time(text):
        return label, None, match.months
    yearly = float(minimum) * int(table.get("mensilita", match.months))
    status = "sotto" if ral < yearly * 0.99 else "al minimo" if ral <= yearly * 1.02 else "sopra"
    return label, status, match.months
