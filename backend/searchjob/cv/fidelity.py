# Ispirato a Resume-Matcher/apps/backend/app/services/refiner.py (validate_master_alignment) e
# resume_preservation.py (campi protetti): ogni fatto del CV o della lettera deve esistere nella scheda.
"""Verifica di fedeltà: niente aziende, titoli, patenti, attestati o anni di esperienza inventati."""

import math
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from typing import Literal

from rapidfuzz import fuzz, utils

from searchjob.core import clock
from searchjob.cv import claims
from searchjob.profiles import Sheet, normalize_name
from searchjob.profiles.dates import PartialDate, months_between, parse_it_date


@dataclass(frozen=True)
class Violation:
    kind: str
    detail: str


@dataclass(frozen=True)
class Provenance:
    """Origine di una frase (spec 2026-12-07 §6.5). `fatto`: ruoli, datori, date, titoli, competenze, numeri;
    `libera`: cortesia e motivazione. `ref` è il punto della scheda che la sostiene (es. `work[0]`)."""
    sentence: str
    ref: str | None
    kind: Literal["fatto", "libera"]


def unsupported(items: list[Provenance]) -> list[Provenance]:
    """Le affermazioni fattuali senza origine: bloccano l'invio."""
    return [p for p in items if p.kind == "fatto" and not p.ref]


class FidelityError(Exception):
    def __init__(self, violations: list[Violation]) -> None:
        super().__init__("; ".join(v.detail for v in violations))
        self.violations = violations


def _plain(text: str) -> str:
    s = unicodedata.normalize("NFD", text.lower())
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


def _master_text(master: Sheet) -> str:
    return _plain(master.model_dump_json(exclude={"basics"}))


def experience_years(master: Sheet, today: date | None = None) -> float:
    today = today or clock.today_rome()
    months = 0
    for w in master.work:
        start = parse_it_date(w.startDate)
        end = parse_it_date(w.endDate) if w.endDate else PartialDate(year=today.year, month=today.month)
        if start and start.year and end and end.year:
            months += max(0, months_between(start, end))
    return months / 12


_PATENTE_RE = claims.PATENTE_RE
_YEARS_RE = re.compile(r"\b(\d{1,2})\s+anni\s+di\s+esperienza|\besperienza\s+(?:di|da)\s+(\d{1,2})\s+anni", re.I)
_CERT_RE = re.compile(
    r"\b(certificazion[ei]|attestat[oi]|patentino|corso|laurea|diploma|master|dottorato)\s+(?:di\s+|in\s+|per\s+|del\s+|della\s+|sulla\s+)?"
    r"([\wÀ-ÿ][\wÀ-ÿ\- ]{2,40}?)(?=[,.;:]|\s+e\s|\s+con\s|\s+per\s|$)", re.I)


def _check_text(master: Sheet, text: str) -> list[Violation]:
    out: list[Violation] = []
    owned = {c for p in master.patenti for c in p.categorie} | ({"CQC"} if any(p.cqc for p in master.patenti) else set())
    for m in _PATENTE_RE.finditer(text):
        for cat in re.split(r"\s*(?:,|/|\be\b)\s*", m.group(1), flags=re.I):
            cat = cat.upper()
            if cat and cat not in owned:
                out.append(Violation("patente", f"Patente {cat} non presente nella scheda"))
    limit = math.ceil(experience_years(master))
    for m in _YEARS_RE.finditer(text):
        years = int(m.group(1) or m.group(2))
        if years > limit:
            out.append(Violation("anni", f"{years} anni di esperienza dichiarati, dalla scheda risultano al massimo {limit}"))
    corpus = _master_text(master)
    for m in _CERT_RE.finditer(text):
        words = [w for w in re.findall(r"[\wÀ-ÿ]+", _plain(m.group(2))) if len(w) > 3]
        if words and not any(w in corpus for w in words):
            out.append(Violation("certificazione", f"«{m.group(0).strip()}» non risulta dai documenti"))
    return out


TITLE_MIN = 80  # somiglianza minima (token_set_ratio) tra il titolo riscritto e una posizione della scheda
_NUM_RE = re.compile(r"\d+")


def title_refs(master: Sheet) -> list[str]:
    """Titoli a cui il titolo del CV può somigliare: quello già presente e le posizioni della scheda."""
    return [t for t in [master.basics.label, *(w.position for w in master.work)] if t and t.strip()]


def _check_title(master: Sheet, label: str | None) -> list[Violation]:
    if not label or _plain(label) == _plain(master.basics.label or ""):
        return []
    if any(fuzz.token_set_ratio(label, ref, processor=utils.default_process) >= TITLE_MIN for ref in title_refs(master)):
        return []
    return [Violation("titolo", f"Titolo «{label}» diverso dalle posizioni della scheda")]


def _check_numbers(options: list, highlights: list[str]) -> list[Violation]:
    """I numeri dei punti riscritti devono comparire nella voce d'origine (punti, date, descrizione)."""
    origin = set(_NUM_RE.findall(" ".join(o.model_dump_json() for o in options)))
    invented = sorted({n for h in highlights for n in _NUM_RE.findall(h)} - origin)
    return [Violation("numeri", f"Numeri {', '.join(invented)} non presenti nella voce d'origine")] if invented else []


def _check_sheet(master: Sheet, cand: Sheet) -> list[Violation]:
    out: list[Violation] = []
    by_company: dict[str, list] = {}
    for w in master.work:
        by_company.setdefault(normalize_name(w.name), []).append(w)
    for w in cand.work:
        options = by_company.get(normalize_name(w.name))
        if not options:
            out.append(Violation("azienda", f"Azienda «{w.name}» non presente nella scheda"))
            continue
        if not any(_plain(o.position or "") == _plain(w.position or "") for o in options):
            out.append(Violation("ruolo", f"Ruolo «{w.position}» presso «{w.name}» diverso dalla scheda"))
        if not any((o.startDate, o.endDate) == (w.startDate, w.endDate) for o in options):
            out.append(Violation("date", f"Date di «{w.name}» diverse dalla scheda"))
        out += _check_numbers(options, w.highlights)
    institutions = {normalize_name(e.institution) for e in master.education}
    out += [Violation("istruzione", f"Istituto «{e.institution}» non presente") for e in cand.education
            if normalize_name(e.institution) not in institutions]
    owned = {c for p in master.patenti for c in p.categorie}
    out += [Violation("patente", f"Patente {c} non presente") for p in cand.patenti for c in p.categorie if c not in owned]
    corpus = _master_text(master)
    names = [a.nome for a in cand.attestati] + [c.name for c in cand.certificates] + [s.name for s in cand.skills]
    out += [Violation("certificazione", f"«{n}» non risulta dalla scheda") for n in names if n and _plain(n) not in corpus]
    out += _check_title(master, cand.basics.label)
    texts = [cand.basics.summary or "", cand.basics.label or ""] + [h for w in cand.work for h in w.highlights]
    out += _check_text(master, "\n".join(t for t in texts if t))
    return out


def check_fidelity(master: Sheet, candidate: Sheet | str) -> list[Violation]:
    if isinstance(candidate, str):
        return _check_text(master, candidate)
    return _check_sheet(master, candidate)


# Voci della scheda come insieme di fatti: adattato da applypilot/scoring/validator.py (_build_skills_set), AGPL-3.0,
# idea riscritta (b). Una frase è un fatto solo se ha appigli (`claims.hooks`); gli appigli di lavoro e di studio
# devono stare tutti nella stessa voce, competenze, lingue e strumenti si possono aggiungere da `skills`/`languages`.
_MAIN_LISTS = ("work", "education", "certificates", "attestati", "patenti")
_ADDABLE_LISTS = ("skills", "languages")
_ADDABLE_KINDS = frozenset({"competenza", "lingua", "nome"})
_NAME_FIELDS = {"work": ("name", "location"), "education": ("institution",), "skills": ("name", "keywords"),
                "languages": ("language",), "certificates": ("name", "issuer"), "attestati": ("nome", "ente")}


def _values(value: object) -> list[str]:
    if isinstance(value, dict):
        return [s for k, v in value.items() if k not in ("source", "manual_fields") for s in _values(v)]
    if isinstance(value, list):
        return [s for v in value for s in _values(v)]
    return [value] if isinstance(value, str) else []


def _facts(texts: list[str]) -> set[str]:
    out: set[str] = set()
    for word in re.findall(r"[a-z]+|\d+", claims.fold(" ".join(texts))):
        out.add(f"n:{int(word)}" if word.isdigit() else claims.stem(word))
        if (study := claims.study_word(word)) is not None:
            out.add(claims.stem(study))
    return out


def _years(start: str | None, end: str | None) -> set[str]:
    """Durata di una voce in anni interi: «6 anni presso Ditta Finta» si cita dalle date della voce."""
    today = clock.today_rome()
    a = parse_it_date(start)
    b = parse_it_date(end) if end else PartialDate(year=today.year, month=today.month)
    if not (a and a.year and b and b.year):
        return set()
    years = max(0, months_between(a, b)) / 12
    return {f"n:{math.floor(years)}", f"n:{math.ceil(years)}"}


def _entries(master: Sheet) -> dict[str, set[str]]:
    """Per ogni voce della scheda le radici delle parole e i numeri che sostiene, nell'ordine in cui si cita."""
    data = master.model_dump(mode="json")
    out: dict[str, set[str]] = {}
    for key in (*_MAIN_LISTS, *_ADDABLE_LISTS):
        for i, item in enumerate(data[key]):
            words = _facts(_values(item))
            if key in ("work", "education"):
                words |= _years(item.get("startDate"), item.get("endDate"))
            if key in ("certificates", "attestati"):
                words |= {claims.stem(w) for w in claims.STUDY_WORDS - {"laurea", "diploma", "master", "dottorato"}}
            if key == "patenti":
                words |= {"patent"} | {f"cat:{c.upper()}" for c in item["categorie"]} | (
                    {"cat:CQC", "cqc"} if item["cqc"] else set())
            out[f"{key}[{i}]"] = words
    for k in ("name", "label", "summary", "location"):
        out[f"basics.{k}"] = _facts(_values(data["basics"][k]))
    out["disponibilita"] = _facts(_values(data["disponibilita"]))
    return out


def _known_names(master: Sheet) -> frozenset[str]:
    data = master.model_dump(mode="json")
    texts = [data["basics"]["name"] or "", data["basics"]["location"]["city"] or ""]
    texts += [s for key, fields in _NAME_FIELDS.items() for item in data[key] for f in fields for s in _values(item[f])]
    return frozenset(w for w in _facts(texts) if not w.startswith("n:"))


def _has(words: set[str], value: str) -> bool:
    if value in words or ":" in value:
        return value in words
    return len(value) >= 5 and any(len(w) >= 5 and ":" not in w and (w.startswith(value) or value.startswith(w))
                                   for w in words)


def _origin(entries: dict[str, set[str]], hooks: list[claims.Hook]) -> str | None:
    """La voce che sostiene tutti gli appigli di lavoro e di studio; `None` se manca o se servono due voci."""
    addable = [ref for ref in entries if ref.startswith(_ADDABLE_LISTS)]
    mains: list[set[str]] = []
    extra: list[str] = []
    for hook in hooks:
        support = {ref for ref, words in entries.items() if _has(words, hook.value)}
        if not support:
            return None
        added = [ref for ref in addable if ref in support] if hook.kind in _ADDABLE_KINDS else []
        if added:
            extra.append(added[0])
        elif not (main := support - set(addable)):
            return None  # un ruolo, un datore o un numero non si citano dalle sole competenze
        else:
            mains.append(main)
    if not mains:
        return extra[0] if extra else None
    common = set.intersection(*mains)
    return next((ref for ref in entries if ref in common), None)


def provenance(master: Sheet, text: str) -> list[Provenance]:
    """Frase per frase: `libera`, oppure `fatto` con la voce della scheda che la sostiene (`ref=None`: blocca)."""
    entries, known = _entries(master), _known_names(master)
    out: list[Provenance] = []
    for sentence in claims.sentences(text):
        if claims.is_date_line(sentence):
            out.append(Provenance(sentence, None, "libera"))
            continue
        digits = claims.to_digits(sentence)
        hooks = claims.hooks(digits, known)
        years = _YEARS_RE.search(digits)  # «6 anni di esperienza»: si confronta con le date da `_check_text`
        if years:
            hooks = [h for h in hooks if h.value != f"n:{int(years.group(1) or years.group(2))}"]
        # patente e anni restano a `_check_text`; i titoli li coprono gli appigli («nel corso del tempo» non è un corso)
        wrong = [v for v in _check_text(master, digits) if v.kind != "certificazione"]
        if not (hooks or wrong or years):
            out.append(Provenance(sentence, None, "libera"))
            continue
        ref = None if wrong else _origin(entries, hooks) if hooks else "work" if master.work else None
        out.append(Provenance(sentence, ref, "fatto"))
    return out


def facts_beyond(master: Sheet, text: str, source: str) -> bool:
    """Il testo ha appigli (ruoli, nomi, numeri, competenze) che `source` non dice: per le risposte tratte da una
    lettera, dove non basta che il fatto sia nella scheda."""
    have = _facts([claims.to_digits(source)])
    known = _known_names(master)
    return any(not _has(have, h.value) for sentence in claims.sentences(text)
               for h in claims.hooks(claims.to_digits(sentence), known))
