# Adattato da ai-job-search/tools/posting_guard.py e page_decode.py (versione ridotta)
"""Pulisce testi esterni (annunci, pagine web) prima che arrivino all'AI e segnala istruzioni nascoste."""

import html
import re

_ZERO_WIDTH = "​‌‍⁠⁡⁢⁣⁤﻿"
_BIDI = "‎‏‪‫‬‭‮⁦⁧⁨⁩"
_INVISIBLE = {ord(c): None for c in _ZERO_WIDTH + _BIDI + "­"}
_TAG_RUN = re.compile("[\U000e0000-\U000e007f]+")
_HIDDEN_STYLE = (r"display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?![.\d]*[1-9])"
                 r"|font-size\s*:\s*0(?![.\d]*[1-9])|color\s*:\s*transparent")
_HIDDEN_ELEMENT = re.compile(
    rf"<(\w+)\b[^>]*(?:style\s*=\s*[\"'][^\"']*(?:{_HIDDEN_STYLE})[^\"']*[\"']|\shidden\b|aria-hidden\s*=\s*[\"']true)"
    r"[^>]*>.*?</\1\s*>", re.I | re.S)
_DROP = re.compile(r"<!--.*?(?:-->|\Z)|<(script|style|noscript|template|svg)\b[^>]*>.*?(?:</\1\s*>|\Z)", re.I | re.S)
_TAG = re.compile(r"<[^>]+>")
_BLOCK_END = re.compile(r"</?(p|div|li|br|h\d|tr|section|article)\b[^>]*>", re.I)
_INSTRUCTIONS = [re.compile(p, re.I | re.M) for p in (
    r"\bignore (all|any|the|previous|prior|above|earlier)\b",
    r"\b(disregard|forget)( all| any| the| your| my)? (previous|prior|above|earlier|system) (instructions?|prompts?)\b",
    r"\bignora (tutte |le )?(istruzioni|indicazioni) precedenti\b",
    r"\bsystem prompt\b",
    r"\byou are (?:an?|the) (?:ai|assistant|llm|language model)\b",
    r"^\s*(assistant|system|user)\s*:",
    r"<\||\[INST\]|###\s*(system|instruction)",
    r"\b(curl|wget|ssh|scp)\b",
)]


def strip_hidden(markup: str) -> str:
    """HTML senza gli elementi invisibili (display:none, hidden, aria-hidden): la struttura resta intatta."""
    return _HIDDEN_ELEMENT.sub(" ", markup or "")


def sanitize_external(text: str) -> tuple[str, list[str]]:
    flags: list[str] = []
    if re.search(r"<\s*(html|body|div|p|span)\b", text, re.I):
        if _HIDDEN_ELEMENT.search(text):
            flags.append("testo nascosto rimosso dalla pagina")
        text = _HIDDEN_ELEMENT.sub(" ", text)
        text = _DROP.sub(" ", text)
        text = _BLOCK_END.sub("\n", text)
        text = html.unescape(_TAG.sub(" ", text))
    if _TAG_RUN.search(text):
        flags.append("caratteri invisibili con testo nascosto")
        text = _TAG_RUN.sub("", text)
    if any(c in text for c in _ZERO_WIDTH + _BIDI):
        text = text.translate(_INVISIBLE)
    for pattern in _INSTRUCTIONS:
        m = pattern.search(text)
        if m:
            flags.append(f"possibile istruzione rivolta all'AI: «{m.group(0).strip()}»")
    text = re.sub(r"[ \t\xa0]+", " ", text)
    text = re.sub(r" *\n[ \n]*", "\n", text).strip()
    return text, flags
