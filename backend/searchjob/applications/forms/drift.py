# Adattato da Skyvern/skyvern/webeye/scraper/scraper.py (`structural_identity`, `clean_element_before_hashing`;
# AGPL-3.0, commit 7a33296a, copia ammessa dal capo il 07/12/2026): l'identità è ciò che l'elemento È (ruolo, nome,
# tipo, obbligatorio), non dove sta né come è disegnato; `hashlib` al posto di `calculate_sha256`.
"""Impronta di un passo del modulo e metrica della deriva (spec invio automatico §5).

L'impronta si prende sullo snapshot **prima** di compilare il passo: entrano solo ruolo, nome normalizzato, tipo e
obbligatorio di campi e pulsanti, mai un valore, il CSS o i colori. I valori del profilo che il sito mostra nei nomi
(«Continua come Lucia Verdi») si tolgono, come email, telefoni e indirizzi web."""

import hashlib
import json
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Sequence
from typing import Literal, NamedTuple

from searchjob.applications.forms.snapshot import Snapshot

Drift = Literal["uguale", "riparare", "reimparare"]
NAME_CHARS = 120
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_URL = re.compile(r"(?:https?://|www\.)\S+", re.I)
_PHONE = re.compile(r"\+?\d[\d\s./-]{5,}\d")
_EMPTY_BRACKETS = re.compile(r"\(\s*\)|\[\s*\]")
_SPACES = re.compile(r"\s+")


class Element(NamedTuple):
    role: str
    name: str
    kind: str
    required: bool


def _known_patterns(known: Iterable[str | None]) -> list[re.Pattern[str]]:
    # i più lunghi prima («Lucia Verdi» prima di «Lucia»); parole intere, mai dentro un'altra parola
    values = sorted({v.strip() for v in known if v and len(v.strip()) >= 2}, key=len, reverse=True)
    return [re.compile(rf"(?<!\w){re.escape(v)}(?!\w)", re.I) for v in values]


def _normalize(name: str, patterns: Sequence[re.Pattern[str]]) -> str:
    text = unicodedata.normalize("NFKC", name or "")
    for rx in (_EMAIL, _URL, *patterns, _PHONE):
        text = rx.sub(" ", text)
    text = _EMPTY_BRACKETS.sub(" ", text.replace("*", " ").replace("|", " "))
    return _SPACES.sub(" ", text).strip(" :").casefold()[:NAME_CHARS]


def normalize_name(name: str, known: Iterable[str | None] = ()) -> str:
    """Nome confrontabile: senza asterischi, spazi in più, maiuscole, contatti e valori noti del profilo."""
    return _normalize(name, _known_patterns(known))


def elements(snap: Snapshot) -> list[Element]:
    """Campi e pulsanti dello snapshot in ordine di documento (senza ordine salvato: prima i campi, poi i pulsanti)."""
    by_ref = {f.ref: Element(f.role, f.label, f.kind, f.required) for f in snap.fields}
    by_ref |= {ref: Element("button", name, "button", False) for name, ref in snap.buttons.items()}
    order = snap.order or [*(f.ref for f in snap.fields), *snap.buttons.values()]
    return [by_ref[ref] for ref in order if ref in by_ref]


def fingerprint(items: Iterable[Element], known: Iterable[str | None] = ()) -> tuple[str, list[str]]:
    """(`fp_strict`, `fp_seq`): la sequenza `ruolo|nome|tipo|obbligatorio` e il suo hash."""
    patterns = _known_patterns(known)
    seq = [f"{e.role}|{_normalize(e.name, patterns)}|{e.kind}|{int(e.required)}" for e in items]
    return hashlib.sha256(json.dumps(seq).encode()).hexdigest(), seq


def _required(item: str) -> bool:
    return item.endswith("|1")


def _lcs(a: Sequence[str], b: Sequence[str]) -> int:
    row = [0] * (len(b) + 1)
    for x in a:
        prev = 0
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], prev + 1 if x == y else max(row[j], row[j - 1])
    return row[-1]


def _without(items: Sequence[str], extra: Counter[str]) -> list[str]:
    left = extra.copy()
    out = []
    for item in items:
        if left[item] > 0:
            left[item] -= 1
        else:
            out.append(item)
    return out


def compare(old: Sequence[str], new: Sequence[str]) -> Drift:
    """«uguale»: si riesegue senza LLM. «riparare»: al più 1 elemento diverso (aggiunto, tolto, rinominato o fuori
    posto) e nessun obbligatorio nuovo, riparazione locale. «reimparare»: tutto il resto."""
    if list(old) == list(new):
        return "uguale"
    added, removed = Counter(new) - Counter(old), Counter(old) - Counter(new)
    if any(_required(item) for item in added):
        return "reimparare"  # anche un obbligatorio rinominato o un facoltativo diventato obbligatorio
    if not added and not removed:  # stessi elementi: uno solo fuori posto (uno spostamento non vale 2)
        return "riparare" if _lcs(old, new) == len(old) - 1 else "reimparare"
    if sum(added.values()) > 1 or sum(removed.values()) > 1:
        return "reimparare"
    return "riparare" if _without(old, removed) == _without(new, added) else "reimparare"  # un cambio solo, non anche uno spostamento
