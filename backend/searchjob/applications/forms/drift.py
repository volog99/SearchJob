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
CONTACTS = (_EMAIL, _PHONE)  # contatti riconoscibili dalla forma, anche se non sono tra i valori noti
SHAPES = (_EMAIL, _URL, _PHONE)  # i contatti e gli indirizzi web (un profilo LinkedIn…)
_EMPTY_BRACKETS =re.compile(r"\(\s*\)|\[\s*\]")
_SPACES = re.compile(r"\s+")


class Element(NamedTuple):
    role: str
    name: str
    kind: str
    required: bool


def known_patterns(known: Iterable[str | None]) -> list[re.Pattern[str]]:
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
    return _normalize(name, known_patterns(known))


def elements(snap: Snapshot) -> list[Element]:
    """Campi e pulsanti dello snapshot in ordine di documento (senza ordine salvato: prima i campi, poi i pulsanti)."""
    by_ref = {f.ref: Element(f.role, f.label, f.kind, f.required) for f in snap.fields}
    by_ref |= {ref: Element("button", name, "button", False) for name, ref in snap.buttons.items()}
    order = snap.order or [*(f.ref for f in snap.fields), *snap.buttons.values()]
    return [by_ref[ref] for ref in order if ref in by_ref]


class Diff(NamedTuple):
    verdict: Drift
    added: list[str]  # voci di `fp_seq` nuove (un rinominato è una tolta più un'aggiunta)
    removed: list[str]
    moved: list[str]  # voci rimaste ma fuori posto


def _entry(e: Element, patterns: Sequence[re.Pattern[str]]) -> str:
    return f"{e.role}|{_normalize(e.name, patterns)}|{e.kind}|{int(e.required)}"


def entry(e: Element, known: Iterable[str | None] = ()) -> str:
    """La voce di `fp_seq` di un elemento: anche la chiave del campo nella ricetta (`FieldRule.key`)."""
    return _entry(e, known_patterns(known))


def fingerprint(items: Iterable[Element], known: Iterable[str | None] = ()) -> tuple[str, list[str]]:
    """(`fp_strict`, `fp_seq`): la sequenza `ruolo|nome|tipo|obbligatorio` e il suo hash."""
    patterns = known_patterns(known)
    return seq_hash(seq := [_entry(e, patterns) for e in items]), seq


def seq_hash(seq: Sequence[str]) -> str:
    return hashlib.sha256(json.dumps(list(seq)).encode()).hexdigest()


def scrub_seq(seq: Sequence[str], known: Iterable[str | None]) -> list[str]:
    """Toglie i valori noti dai nomi di un `fp_seq` già fatto (idempotente sui nomi già normalizzati)."""
    patterns = known_patterns(known)
    out = []
    for item in seq:
        role, _, rest = item.partition("|")
        name, _, tail = rest.rpartition("|")
        name, _, kind = name.rpartition("|")
        out.append(f"{role}|{_normalize(name, patterns)}|{kind}|{tail}")
    return out


def _required(item: str) -> bool:
    return item.endswith("|1")


def _lcs(a: Sequence[str], b: Sequence[str]) -> list[str]:
    """Una sottosequenza comune più lunga (le voci rimaste al loro posto)."""
    table = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) - 1, -1, -1):
        for j in range(len(b) - 1, -1, -1):
            table[i][j] = table[i + 1][j + 1] + 1 if a[i] == b[j] else max(table[i + 1][j], table[i][j + 1])
    out, i, j = [], 0, 0
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            out.append(a[i])
            i, j = i + 1, j + 1
        elif table[i + 1][j] >= table[i][j + 1]:
            i += 1
        else:
            j += 1
    return out


def _without(items: Sequence[str], extra: Counter[str]) -> list[str]:
    left = extra.copy()
    out = []
    for item in items:
        if left[item] > 0:
            left[item] -= 1
        else:
            out.append(item)
    return out


def compare(old: Sequence[str], new: Sequence[str]) -> Diff:
    """«uguale»: si riesegue senza LLM. «riparare»: al più 1 elemento diverso (aggiunto, tolto, rinominato o fuori
    posto; uno spostamento vale 1) e nessun obbligatorio nuovo, riparazione locale. «reimparare»: tutto il resto,
    anche quando una voce compare due volte (non si saprebbe quale campo è quale)."""
    old, new = list(old), list(new)
    if old == new:
        return Diff("uguale", [], [], [])
    added_c, removed_c = Counter(new) - Counter(old), Counter(old) - Counter(new)
    common_old, common_new = _without(old, removed_c), _without(new, added_c)
    moved = _without(common_old, Counter(_lcs(common_old, common_new)))
    added, removed = list(added_c.elements()), list(removed_c.elements())
    one_change = (len(added) <= 1 and len(removed) <= 1 and not moved) or (not added and not removed
                                                                          and len(moved) == 1)
    repairable = (one_change and not any(_required(item) for item in added)  # anche un obbligatorio rinominato
                  and len(set(old)) == len(old) and len(set(new)) == len(new))
    return Diff("riparare" if repairable else "reimparare", added, removed, moved)
