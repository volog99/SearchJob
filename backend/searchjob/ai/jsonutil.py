# Adattato da Resume-Matcher/apps/backend/app/llm.py (_strip_thinking_tags, _extract_json)
"""Estrazione robusta di un oggetto JSON dalla risposta di un modello."""

import json
import re
from typing import Any

MAX_CONTENT = 2_000_000


def strip_thinking_tags(content: str) -> str:
    stripped = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)
    return re.sub(r"<think>.*", "", stripped, flags=re.DOTALL).strip()


def _balanced_object(content: str) -> str | None:
    depth, in_string, escaped = 0, False, False
    for i, char in enumerate(content):
        if escaped:
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == '"':
            in_string = not in_string
        elif not in_string and char == "{":
            depth += 1
        elif not in_string and char == "}":
            depth -= 1
            if depth == 0:
                return content[: i + 1]
    return None


def extract_json(text: str) -> dict[str, Any]:
    """Restituisce il primo oggetto JSON completo. ValueError se manca, è troncato o è un array."""
    if len(text) > MAX_CONTENT:
        raise ValueError("Risposta troppo lunga")
    content = strip_thinking_tags(text) if "<think>" in text else text
    if "```json" in content:
        content = content.split("```json", 1)[1].split("```", 1)[0]
    elif content.count("```") >= 2:
        content = content.split("```")[1].removeprefix("json").removeprefix("JSON")
    content = content.strip()
    start = content.find("{")
    if start < 0 or content.startswith("["):
        raise ValueError("Nessun oggetto JSON nella risposta")
    candidate = _balanced_object(content[start:])
    if candidate is None:
        raise ValueError("JSON troncato o non bilanciato")
    value = json.loads(candidate)
    if not isinstance(value, dict):
        raise ValueError("Atteso un oggetto JSON")
    return value
