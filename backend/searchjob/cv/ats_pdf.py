"""Controllo finale del PDF del CV come lo rilegge un filtro online (spec Fase 11 §E.2), con pdfplumber.

Idee da Reactive Resume v6 (MIT): blocchi che limitano il punteggio e colonne trovate dalla fascia verticale vuota.
"""

import io
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import pdfplumber
import yaml
from pydantic import BaseModel

from searchjob.profiles.sheet import Sheet, split_name

RULES_PATH = Path(__file__).parent / "data" / "ats_rules.yaml"
MIN_TEXT = 40
GUTTER, BAND_FROM, BAND_TO, STEP = 6.0, 0.25, 0.75, 4.0  # fascia vuota cercata nel 25–75% della larghezza
MAX_CROSSING, MIN_SPLIT_LINES, MIN_SPLIT_SHARE = 0.15, 5, 0.3
_DATE = re.compile(r"\b(?:0[1-9]|1[0-2])/(?:19|20)\d{2}\b|\b(?:19|20)\d{2}\b")
_LONG_DASH = re.compile(r"\d{4}\s*[–—]|[–—]\s*\d{1,2}/\d{4}")
_BROKEN = re.compile(r"[ﬀﬁﬂﬃﬄ�]|\(cid:\d+\)")
_GENERIC_NAME = re.compile(r"^(documento|scan|scansione|file|untitled|senza titolo|cv)\d*$", re.I)


class CheckItem(BaseModel):
    text: str
    ok: bool


class PdfCheck(BaseModel):
    score: int
    caps: list[str]
    warnings: list[str]
    checks: list[CheckItem]


@lru_cache
def _rules() -> dict[str, Any]:
    return yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))


def _lines(words: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    rows: dict[int, list[dict[str, Any]]] = {}
    for w in words:
        rows.setdefault(round(w["top"] / 3), []).append(w)
    return list(rows.values())


def has_columns(page: Any) -> bool:
    """Due colonne: una fascia verticale che quasi nessuna riga attraversa, con testo ai due lati in molte righe."""
    lines = _lines(page.extract_words())
    if len(lines) < MIN_SPLIT_LINES:
        return False
    x = page.width * BAND_FROM
    while x <= page.width * BAND_TO:
        crossing = sum(any(w["x0"] - GUTTER < x < w["x1"] + GUTTER for w in line) for line in lines)
        split = sum(any(w["x1"] < x for w in line) and any(w["x0"] > x for w in line) for line in lines)
        if crossing <= MAX_CROSSING * len(lines) and split >= max(MIN_SPLIT_LINES, MIN_SPLIT_SHARE * len(lines)):
            return True
        x += STEP
    return False


def _contacts_ok(text: str, sheet: Sheet) -> bool:
    b = sheet.basics
    low, digits = text.lower(), re.sub(r"\D", "", text)
    surname = split_name(b.name)[1]
    phone = re.sub(r"\D", "", b.phone or "")[-7:]
    return ((not b.email or b.email.lower() in low) and (not phone or phone in digits)
            and (not surname or surname.lower() in low))


def _warnings(pdf: Any, text: str, sheet: Sheet, filename: str) -> list[str]:
    msgs, out = _rules()["avvisi"], []
    chars = [c for p in pdf.pages for c in p.chars]
    if _LONG_DASH.search(text):
        out.append(msgs["trattini"])
    if _BROKEN.search(text):
        out.append(msgs["caratteri"])
    if chars and min(round(c["size"]) for c in chars) < 9:
        out.append(msgs["corpo_piccolo"])
    if len({c["fontname"] for c in chars}) > 3:
        out.append(msgs["troppi_caratteri"])
    if len(pdf.pages) > 2:
        out.append(msgs["pagine"])
    surname, stem = split_name(sheet.basics.name)[1], filename.rsplit(".", 1)[0]
    if (surname and surname.lower() not in filename.lower()) or (not surname and _GENERIC_NAME.match(stem)):
        out.append(msgs["nome_file"])
    return out


def check_pdf(data: bytes, sheet: Sheet, filename: str) -> PdfCheck:
    rules = _rules()
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        text = "\n".join(p.extract_text() or "" for p in pdf.pages)
        if len(text.strip()) < MIN_TEXT:
            failed = {"testo"}
        else:
            failed = set()
            if any(has_columns(p) for p in pdf.pages):
                failed.add("colonne")
            if not _contacts_ok(text, sheet):
                failed.add("contatti")
            if sheet.work and not _DATE.search(text):
                failed.add("date")
        warnings = _warnings(pdf, text, sheet, filename) if "testo" not in failed else []
    blocks = rules["blocchi"]
    caps = sorted(failed, key=lambda k: blocks[k]["limite"])
    return PdfCheck(score=min([100] + [blocks[k]["limite"] for k in caps]),
                    caps=[blocks[k]["messaggio"] for k in caps], warnings=warnings,
                    checks=[CheckItem(text=label, ok=key not in failed) for key, label in rules["controlli"].items()])
