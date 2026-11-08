"""Sostituisce i dati personali con segnaposto stabili prima di inviare testo a un provider cloud."""

import json
import re

from searchjob.privacy.recognizers import find_pii

_PLACEHOLDER_RE = re.compile(r"<([A-Z]+)_(\d+)>")


class PiiMap:
    """Mappa segnaposto -> valore originale. Si salva cifrata nella cassaforte."""

    def __init__(self, data: dict[str, str] | None = None) -> None:
        self.data: dict[str, str] = dict(data or {})

    def placeholder_for(self, kind: str, value: str) -> str:
        for placeholder, existing in self.data.items():
            if existing == value and placeholder.startswith(f"<{kind}_"):
                return placeholder
        n = 1 + sum(1 for p in self.data if p.startswith(f"<{kind}_"))
        placeholder = f"<{kind}_{n}>"
        self.data[placeholder] = value
        return placeholder

    def to_json(self) -> str:
        return json.dumps(self.data, ensure_ascii=False)

    @classmethod
    def from_json(cls, raw: str | None) -> PiiMap:
        return cls(json.loads(raw) if raw else None)


def pseudonymize(text: str, pii: PiiMap, known: dict[str, str]) -> str:
    out, last = [], 0
    for span in find_pii(text, known):
        out.append(text[last:span.start])
        out.append(pii.placeholder_for(span.kind, text[span.start:span.end]))
        last = span.end
    out.append(text[last:])
    return "".join(out)


def restore(text: str, pii: PiiMap) -> str:
    return _PLACEHOLDER_RE.sub(lambda m: pii.data.get(m.group(0), m.group(0)), text)
