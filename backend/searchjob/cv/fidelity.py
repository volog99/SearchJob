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


_CAT = r"(?:[A-E]{1,2}[0-9]?|CQC)"
_PATENTE_RE = re.compile(rf"\bpatent[ei]\s+({_CAT}(?:\s*(?:,|/|\be\b)\s*{_CAT})*)\b", re.I)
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


# Insieme dei fatti del profilo: adattato da applypilot/scoring/validator.py (_build_skills_set), AGPL-3.0.
# Regola chiusa: libera è solo la cortesia o la motivazione riconosciuta; ogni altra frase è un fatto, e ha origine
# solo se tutte le sue parole di contenuto e tutti i suoi numeri stanno nella scheda.
_SENTENCE_RE = re.compile(r"\n+|(?<=[.!?;])\s+(?=[A-ZÀ-Ý])")
_FREE_RE = re.compile(
    r"^(gentil|egregi|spett|buongiorno|buonasera|salve|grazie|(vi |la )?ringrazi|cordial|distinti saluti|saluti|"
    r"in attesa|resto |rimango |allego |in allegato|spero |mi piacerebbe|vorrei |desidero |mi candido|mi propongo|"
    r"(con la presente )?(invio|presento) la mia candidatura|il vostro annuncio|la vostra (azienda|offerta|proposta)|"
    r"(sono|sarei) (molto |davvero |fortemente )?(interessat|motivat|disponibil|liet|felic|entusiast))")
# Segni di un'affermazione su di sé: tolgono la libertà anche a una frase che comincia con cortesia o motivazione.
_CLAIM_RE = re.compile(
    r"\d|\b(ho|so|conosco|parlo|uso|utilizzo|lavoro|lavorato|lavoravo|occupo|occupato|gestito|gestisco|essendo|"
    r"in quanto|in qualita di|da (anni|sempre|tempo)|"
    r"sono(?! (molto |davvero |fortemente )?(interessat|motivat|disponibil|liet|felic|entusiast))|"
    r"(mio|mia|miei|mie)(?! (candidatura|curriculum|cv|disponibilita|attenzione|interesse))|"
    r"esperienz\w*|espert\w*|competen\w*|conoscenz\w*|capac\w*|in grado|patent\w*|laure\w*|diplom\w*|"
    r"attestat\w*|certificat\w*|qualific\w*|abilitat\w*|specializzat\w*)\b")
# Parole che non affermano nulla da sole (articoli, preposizioni, verbi di servizio, nomi generici).
_PLAIN_WORDS = frozenset("""
a ad al allo alla ai agli alle all anche anni anno come con conosco conoscenza competenza competenze da dal dallo
dalla dai dagli dalle dall dei degli del dell della delle dello di ed esperienza gli ho il in la le lo maturato mi
mia mie miei mio nel nella nelle nello nei negli nell occupato occupata occupo ottenuto conseguito per possiedo
presso poi ruolo se si so sono stato stata su sul sulla svolto un una uno usare uso utilizzo utilizzare lavorato
lavoro lavoravo mansione mansioni posizione azienda ditta possesso buona ottima srl spa snc sas
""".split())


def _stem(word: str) -> str:
    return word[:-1] if len(word) > 3 and word[-1] in "aeio" else word


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", _plain(text))


def _values(value: object) -> list[str]:
    if isinstance(value, dict):
        return [s for k, v in value.items() if k not in ("source", "manual_fields") for s in _values(v)]
    if isinstance(value, list):
        return [s for v in value for s in _values(v)]
    return [value] if isinstance(value, str) else []


def _profile_facts(master: Sheet) -> dict[str, set[str]]:
    """Per ogni punto della scheda le parole che sostiene, nell'ordine in cui si cita."""
    data = master.model_dump(mode="json")
    lists = ("work", "education", "skills", "languages", "certificates", "patenti", "attestati")
    entries = {f"{key}[{i}]": item for key in lists for i, item in enumerate(data[key])}
    entries |= {f"basics.{k}": data["basics"][k] for k in ("name", "label", "summary", "location")}
    entries["disponibilita"] = data["disponibilita"]
    facts = {ref: {_stem(w) for s in _values(v) for w in _words(s)} for ref, v in entries.items()}
    for i, p in enumerate(master.patenti):
        facts[f"patenti[{i}]"] |= {_stem("patente")} | ({"cqc"} if p.cqc else set())
    return facts


def _origin(master: Sheet, facts: dict[str, set[str]], sentence: str) -> str | None:
    if _check_text(master, sentence):
        return None
    # Chi nomina un datore o una scuola può citare solo quella voce: niente ruoli presi da un altro lavoro.
    name = f" {normalize_name(_plain(sentence))} "
    places = [(f"work[{i}]", w.name) for i, w in enumerate(master.work)]
    places += [(f"education[{i}]", e.institution) for i, e in enumerate(master.education)]
    named = {ref for ref, place in places if place and f" {normalize_name(_plain(place))} " in name}
    if named:
        facts = {ref: words for ref, words in facts.items()
                 if ref in named or not ref.startswith(("work[", "education["))}
    plain = _plain(sentence)
    years = _YEARS_RE.search(plain)  # «6 anni di esperienza»: già confrontati con le date da `_check_text`
    if years:
        plain = plain[:years.start()] + " " + plain[years.end():]
    claimed = {_stem(w) for w in _words(plain) if (len(w) > 1 or w.isdigit()) and w not in _PLAIN_WORDS}
    if not claimed:
        return "work" if years and master.work else None
    if claimed - set().union(*facts.values()):
        return None
    # La voce nominata, altrimenti quella che sostiene più parole (a parità, la prima).
    return max(facts, key=lambda ref: (ref in named, len(facts[ref] & claimed)))


def provenance(master: Sheet, text: str) -> list[Provenance]:
    """Frase per frase: `libera`, oppure `fatto` con il punto della scheda che la sostiene (`ref=None`: blocca)."""
    facts = _profile_facts(master)
    out: list[Provenance] = []
    for sentence in filter(None, (s.strip() for s in _SENTENCE_RE.split(text))):
        plain = _plain(sentence)
        if _FREE_RE.search(plain) and not _CLAIM_RE.search(plain):
            out.append(Provenance(sentence, None, "libera"))
        else:
            out.append(Provenance(sentence, _origin(master, facts, sentence), "fatto"))
    return out
