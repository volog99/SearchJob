"""Riferimenti normativi da `data/legal_it.yaml` (testo, fonte, data di verifica) e regole che ne derivano."""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

LEGAL = Path(__file__).parent / "data" / "legal_it.yaml"
CURRENT_SALARY = re.compile(
    r"\b(ral|retribuzion\w*|stipendi\w*|salari\w*|salary|compensation|guadagn\w*)\b[^.?\n]{0,25}"
    r"\b(attual\w*|corrent\w*|precedent\w*|ultim\w*|odiern\w*|current)"
    r"|\b(attual\w*|corrent\w*|precedent\w*|ultim\w*|current)\b[^.?\n]{0,25}\b(ral|retribuzion|stipendi|salary)"
    r"|\bquanto guadagn\w* (ora|oggi|attualmente)", re.I)
# serve una richiesta, non solo le parole: «RAL in linea con l'attuale mercato» non è una domanda
_REQUEST = re.compile(r"\?|\b(?:indic|comunic|specific|inform|invi|dic|forni|segnal|scriv|riport|allegh|alleg)\w*"
                      r"|\bqual\w*\b|\bquant\w*\b|\bchied\w*|\brichied\w*|\bpotrebbe\b|\bpuo\b|\bwhat\b|\bplease\b")


@lru_cache
def legal() -> dict[str, Any]:
    return yaml.safe_load(LEGAL.read_text(encoding="utf-8")) or {}


def _fold(text: str) -> str:
    s = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def asks_current_salary(text: str) -> bool:
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", _fold(text)):
        if CURRENT_SALARY.search(sentence) and _REQUEST.search(sentence):
            return True
    return False


def current_salary_request(text: str, profile: Any) -> dict[str, str] | None:
    """Domanda sulla retribuzione attuale (vietata): avviso e risposta cortese con la RAL desiderata, se nota."""
    if not asks_current_salary(text):
        return None
    rules = legal()["dlgs_96_2026"]
    prefs = getattr(profile, "preferences", None) or {}
    ral = prefs.get("salary_min") if prefs.get("salary_unit") == "ral" else None
    reply = (rules["risposta_con_ral"].format(ral=f"{float(ral):,.0f}".replace(",", ".")) if ral
             else rules["risposta_senza_ral"])
    return {"avviso": rules["avviso_richiesta"], "risposta": reply}
