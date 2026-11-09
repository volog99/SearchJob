"""Requisiti degli annunci con regole locali (spec Dashboard §4.2–4.3), senza AI.

Ogni requisito: tipo, valore, obbligatorio (diciture «richiesto», «indispensabile» contro «preferibile»,
«gradito»). Un annuncio è «senza requisiti» se non ha requisiti obbligatori o se lo dice."""

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from searchjob.cv.fidelity import experience_years
from searchjob.jobs.requirements_check import Status, check_requirement
from searchjob.profiles.sheet import Sheet

RULES = Path(__file__).parent / "data" / "requirements_rules.yaml"
WINDOW = 80  # caratteri prima del requisito in cui cercare «richiesto» o «gradito»


@lru_cache(maxsize=1)
def _rules() -> dict[str, Any]:
    data = yaml.safe_load(RULES.read_text(encoding="utf-8"))
    data["compiled"] = {kind: [(re.compile(r["pattern"], re.I), r["valore"]) for r in rules]
                        for kind, rules in data["regole"].items()}
    return data


def _sentence_before(text: str, start: int) -> str:
    begin = max(text.rfind(".", 0, start), text.rfind("\n", 0, start), start - WINDOW)
    return text[begin + 1:start + 1]


def _mandatory(text: str, start: int, end: int) -> bool:
    r = _rules()
    after = re.split(r"[,;.\n]", text[end:end + 40])[0]  # solo fino alla fine della voce
    context = f"{_sentence_before(text, start)}{text[start:end]}{after}"
    if re.search(r["preferibile"], context, re.I):
        return False
    return True


def _value(template: str, m: re.Match[str]) -> str:
    value = template
    for i, group in enumerate(m.groups(), start=1):
        value = value.replace(f"{{{i}}}", (group or "").strip())
    value = re.sub(r"\s*\+\s*", "", value) if "+" in value else value
    return value.upper() if template == "{1}" and len(value) <= 3 else value


def extract_requirements(text: str) -> tuple[list[dict[str, Any]], bool]:
    text = text or ""
    found: dict[tuple[str, str], dict[str, Any]] = {}
    for kind, rules in _rules()["compiled"].items():
        for pattern, template in rules:
            for m in pattern.finditer(text):
                value = _value(template, m)
                if kind == "lingua":
                    value = value.lower().replace(" a", " A").replace(" b", " B").replace(" c", " C")
                key = (kind, value.lower())
                if key not in found:
                    found[key] = {"tipo": kind, "valore": value, "obbligatorio": _mandatory(text, m.start(), m.end())}
            if any(k[0] == kind for k in found) and kind != "abilitazione":
                break  # per tipo vale la regola più specifica
    reqs = list(found.values())
    none_phrase = any(re.search(p, text, re.I) for p in _rules()["senza_requisiti"])
    return reqs, none_phrase or not any(r["obbligatorio"] for r in reqs)


def compare(req: dict[str, Any], sheet: Sheet) -> Status:
    """✓ ok, ✗ missing, ? unknown (dato assente nel profilo)."""
    if req.get("tipo") == "esperienza":
        if not sheet.work:
            return "unknown"
        need = int(req["valore"]) if str(req.get("valore")).isdigit() else 1
        return "ok" if experience_years(sheet) >= need else "missing"
    return check_requirement(req, sheet)
