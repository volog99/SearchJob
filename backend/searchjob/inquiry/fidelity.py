"""Verifica locale delle frasi della sintesi (spec indagine §6.3): il controllo vero, non il prompt.

- una frase con una fonte che non esiste si toglie;
- numeri e date della frase devono stare negli estratti citati (o nel voto e nella data della prova); «3,4» = «3.4»;
  un numero intero senza unità è ammesso come conteggio delle fonti se non supera le prove citate;
- una parola d'allarme (radici in `data/alarm_terms.yaml`) vuole un estratto citato con una radice dello stesso tipo
  senza una negazione nelle 4 parole prima;
- un allarme perde le prove `incerta` (si toglie se restano solo quelle), vuole una radice del suo tipo e con una
  sola fonte diventa «segnalazione isolata».
Testo normalizzato: minuscole e senza accenti. I segnaposto (`<PERSONA_1>`) non contano come numeri."""

import re
import unicodedata
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import yaml  # type: ignore[import-untyped]

from searchjob.inquiry.types import (
    Alarm,
    Evidence,
    Report,
    Sections,
    SectionSentence,
    Sentence,
)

TERMS = Path(__file__).parent / "data" / "alarm_terms.yaml"

_PLACEHOLDER = re.compile(r"<[A-Z]+_\d+>")
_NUMBER = re.compile(r"(€\s*)?(\d+(?:[.,]\d+)*)(\s*(?:%|€|euro\b|eur\b))?", re.I)
_WORD = re.compile(r"[a-z0-9]+")
_THOUSANDS = re.compile(r"^\d{1,3}(?:\.\d{3})+$")
_DATE = re.compile(r"(?<![\d.,/-])(?:(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})|(\d{1,2})[/-](\d{4}))(?![\d/-])")


@dataclass(frozen=True)
class _Terms:
    negations: frozenset[str]
    window: int
    kinds: dict[str, tuple[tuple[str, ...], ...]]  # tipo -> radici, ognuna come parole in fila


@cache
def _terms() -> _Terms:
    data = yaml.safe_load(TERMS.read_text(encoding="utf-8")) or {}
    kinds = {kind: tuple(tuple(_words(root)) for root in roots or []) for kind, roots in (data.get("tipi") or {}).items()}
    return _Terms(frozenset(data.get("negazioni") or []), int(data.get("finestra", 4)), kinds)


def _fold(text: str) -> str:
    return unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()


def _words(text: str) -> list[str]:
    return _WORD.findall(_fold(_PLACEHOLDER.sub(" ", text)))


def _hits(words: list[str], root: tuple[str, ...], terms: _Terms) -> tuple[bool, bool]:
    """(trovata senza negazione, trovata solo negata)."""
    plain = negated = False
    for i in range(len(words) - len(root) + 1):
        if all(words[i + j].startswith(part) for j, part in enumerate(root)):
            # una radice che comincia con una negazione («non pagat», «mai pagat») è già l'accusa: mai negata
            if root[0] not in terms.negations and terms.negations & set(words[max(0, i - terms.window):i]):
                negated = True
            else:
                plain = True
    return plain, negated and not plain


def _kinds_in(text: str) -> set[str]:
    """Tipi d'allarme nominati (senza negazione) nel testo."""
    terms, words = _terms(), _words(text)
    return {kind for kind, roots in terms.kinds.items() if any(_hits(words, root, terms)[0] for root in roots)}


def _number_key(raw: str) -> str:
    value = raw.replace(",", ".")
    head, _, tail = value.partition(".")
    return (head.lstrip("0") or "0") + ("." + tail if tail else "")


def _numbers(text: str) -> list[tuple[str, bool]]:
    """(numero normalizzato, è una misura: con %, € o euro accanto, oppure decimale)."""
    out = []
    for m in _NUMBER.finditer(_PLACEHOLDER.sub(" ", text)):
        key = _number_key(m.group(2))
        out.append((key, bool(m.group(1) or m.group(3)) or "." in key))
    return out


def _variants(key: str) -> set[str]:
    """«1.200» vale anche «1200» (punto delle migliaia, a gruppi di 3); «4.2» resta «4.2», mai «42»."""
    return {key, key.replace(".", "")} if _THOUSANDS.match(key) else {key}


def _dates(text: str) -> list[tuple[re.Match[str], tuple[int, ...]]]:
    """Date scritte nel testo: (giorno, mese, anno) oppure (mese, anno)."""
    out: list[tuple[re.Match[str], tuple[int, ...]]] = []
    for m in _DATE.finditer(text):
        if m.group(1):
            year = int(m.group(3)) + (2000 if len(m.group(3)) == 2 else 0)
            out.append((m, (int(m.group(1)), int(m.group(2)), year)))
        else:
            out.append((m, (int(m.group(4)), int(m.group(5)))))
    return out


def _known_dates(evidence: list[Evidence]) -> set[tuple[int, ...]]:
    known: set[tuple[int, ...]] = set()
    for item in evidence:
        for _m, found in _dates(item.excerpt):
            known |= {found, found[-2:]}
        if item.published_at:
            day = item.published_at
            known |= {(day.day, day.month, day.year), (day.month, day.year)}
    return known


def _known_numbers(evidence: list[Evidence]) -> set[str]:
    known: set[str] = set()
    for item in evidence:
        for key, _measure in _numbers(item.excerpt):
            known |= _variants(key)
        if item.rating is not None:
            known.add(_number_key(f"{item.rating:g}"))
        if item.published_at:  # giorno e mese della prova contano solo dentro una data (sopra)
            known.add(str(item.published_at.year))
    return known


def _numbers_ok(text: str, cited: list[Evidence]) -> bool:
    text = _PLACEHOLDER.sub(" ", text)
    dates = _dates(text)
    if dates and not all(found in _known_dates(cited) for _m, found in dates):
        return False
    for m, _found in reversed(dates):  # date confermate: i loro numeri non si contano di nuovo
        text = text[:m.start()] + " " + text[m.end():]
    known = _known_numbers(cited)
    for key, measure in _numbers(text):
        if _variants(key) & known:
            continue
        if not measure and key.isdigit() and int(key) <= len(cited):  # «2 dipendenti dicono…» con 2 prove citate
            continue
        return False
    return True


def _confirms(item: Evidence, kind: str) -> bool:
    terms, words = _terms(), _words(item.excerpt)
    return any(_hits(words, root, terms)[0] for root in terms.kinds.get(kind, ()))


def _text_ok(text: str, cited: list[Evidence]) -> bool:
    if not _numbers_ok(text, cited):
        return False
    return all(any(_confirms(item, kind) for item in cited) for kind in _kinds_in(text))


class _Checker:
    def __init__(self, evidence: list[Evidence]) -> None:
        self.by_n = {item.n: item for item in evidence}
        self.reasons: list[str] = []

    def _cited(self, fonti: list[int], where: str) -> list[Evidence] | None:
        missing = [n for n in fonti if n not in self.by_n]
        if missing or not fonti:
            self.reasons.append(f"{where}: la fonte {', '.join(map(str, missing)) or '?'} non esiste")
            return None
        return [self.by_n[n] for n in dict.fromkeys(fonti)]

    def sentence(self, item: Sentence | SectionSentence, where: str) -> bool:
        cited = self._cited(item.fonti, where)
        if cited is None:
            return False
        if not _text_ok(item.frase, cited):
            self.reasons.append(f"{where}: le fonti citate non confermano numeri o parole della frase")
            return False
        return True

    def alarm(self, item: Alarm) -> Alarm | None:
        where = f"allarme «{item.tipo}»"
        cited = self._cited(item.fonti, where)
        if cited is None:
            return None
        usable = [e for e in cited if e.match != "incerta"]
        confirming = usable if item.tipo == "altro" else [e for e in usable if _confirms(e, item.tipo)]
        if not usable or not confirming or not _text_ok(item.frase, confirming):
            why = "solo prove incerte" if not usable else "le fonti citate non lo confermano"
            self.reasons.append(f"{where}: {why}")
            return None
        return item.model_copy(update={"fonti": [e.n for e in confirming], "isolata": len(confirming) == 1})


def check(report: Report, evidence: list[Evidence]) -> tuple[Report, list[str]]:
    """Il resoconto con le sole frasi confermate e i motivi delle frasi tolte (senza il loro testo)."""
    checker = _Checker(evidence)
    giudizio = [s for s in report.giudizio if checker.sentence(s, "giudizio")]
    allarmi = [a for a in (checker.alarm(a) for a in report.allarmi) if a is not None]
    sections = {name: [s for s in getattr(report.sezioni, name) if checker.sentence(s, f"sezione {name}")]
                for name in Sections.model_fields}
    kept = len(giudizio) + len(allarmi) + sum(map(len, sections.values()))
    total = len(report.giudizio) + len(report.allarmi) + sum(len(getattr(report.sezioni, n)) for n in Sections.model_fields)
    return Report(giudizio=giudizio, allarmi=allarmi, sezioni=Sections(**sections),
                  tolte=report.tolte + total - kept), checker.reasons
