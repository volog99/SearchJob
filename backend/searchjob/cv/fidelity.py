# Ispirato a Resume-Matcher/apps/backend/app/services/refiner.py (validate_master_alignment) e
# resume_preservation.py (campi protetti): ogni fatto del CV o della lettera deve esistere nella scheda.
"""Verifica di fedeltà: niente aziende, titoli, patenti, attestati o anni di esperienza inventati."""

import math
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

from rapidfuzz import fuzz, utils

from searchjob.core import clock
from searchjob.cv.self_facts import claimed
from searchjob.profiles import Sheet, normalize_name
from searchjob.profiles.dates import PartialDate, months_between, parse_it_date


@dataclass(frozen=True)
class Violation:
    kind: str
    detail: str


@dataclass(frozen=True)
class Provenance:
    """Origine di una frase (spec 2026-12-07 §6.5). `fatto`: nomi, numeri, date, ruoli, competenze; `libera`:
    cortesia e motivazione. `ref` è la voce citata dal ruolo che scrive, se la verifica la conferma (es. `work[0]`,
    `work[0]+patenti[0]`); `missing`: i fatti che la voce citata non ha (tutti, se manca il riferimento)."""
    sentence: str
    ref: str | None
    kind: Literal["fatto", "libera"]
    missing: tuple[str, ...] = ()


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


# Provenienza con i riferimenti (spec 2026-12-07 §6.5; decisione tecnica di Carlo del 07/12/2026): il ruolo che scrive
# cita per ogni frase la voce della scheda, qui nomi, numeri, date, ruoli e competenze si cercano solo in quella voce.
# Le voci come insiemi di fatti: adattato da applypilot/scoring/validator.py (_build_skills_set), AGPL-3.0, idea
# riscritta (b).
_MAIN = ("work", "education", "certificates", "attestati")  # al massimo una voce di lavoro o di studio per frase
# riferimento a tutta la scheda: solo per i testi che SearchJob compone da sé unendo più voci (`seed_from_sheet`), mai
# da un ruolo AI (il segno `[[…]]` del Copywriter non può contenere `*`)
WHOLE_SHEET = "*"
_LISTS = (*_MAIN, "skills", "languages", "patenti")
_PHRASE_FIELDS = {"work": ("position",), "education": ("studyType", "area"), "skills": ("name", "keywords"),
                  "languages": ("language",), "certificates": ("name",), "attestati": ("nome",)}
_TOKEN_RE = re.compile(r"[^\W\d_]+|\d+(?:[.,]\d{3})*")
_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[\"«A-ZÀ-Ý])")
_ABBREV_RE = re.compile(r"\b(?:dott|sig|ing|avv|prof|geom|rag|spett|gent)\.$", re.I)
# titoli abbreviati scritti per intero: il nome che segue un titolo è del destinatario, non un fatto sul capo
_TITLE_FORMS = ((re.compile(r"\bdott\.\s*ssa\b", re.I), "Dottoressa"), (re.compile(r"\bsig\.\s*ra\b", re.I), "Signora"),
                (re.compile(r"\bspett\.\s*le\b", re.I), "Spettabile"), (re.compile(r"\bgent\.\s*m[oa]\b", re.I), "Gentile"))
_HONORIFICS = frozenset({"gentile", "gentili", "egregio", "egregia", "egregi", "spettabile", "spett", "dott", "dottore",
                         "dottoressa", "sig", "signor", "signore", "signora", "ing", "avv", "prof", "geom", "rag", "caro",
                         "cara", "cari", "care"})
# maiuscole di cortesia e sigle di ogni lettera: non dicono nulla sul capo
_COURTESY = frozenset({"la", "le", "lei", "vi", "voi", "vostra", "vostro", "vostre", "vostri", "sua", "suo", "sue", "suoi",
                       "responsabile", "responsabili", "cordiali", "distinti", "saluti", "cv", "curriculum", "vitae",
                       "ufficio", "risorse", "umane", "personale", "selezione", "oggetto"})
# parole di ogni annuncio: in una frase che cita una voce non sono un requisito copiato
_GENERIC = frozenset("""esperienza esperienze lavoro lavorare lavorato lavoratore lavoratori azienda aziende settore
    attivita mansioni capacita competenze competenza conoscenza conoscenze ambito disponibilita disponibile persona
    persone candidato candidata candidati candidatura candidature ricerca ricerchiamo cerchiamo cercasi offerta offriamo
    contratto inserimento requisiti richiesti richiesta richiede preferibile preferibilmente gradita gradito ottime ottima
    ottimo ottimi interessati interessato interessata inviare curriculum squadra motivazione motivato motivata serieta
    precisione affidabilita puntualita crescita professionale professionali ambiente dinamico dinamica giovane nostro
    nostra nostri nostre risorsa figura posizione annuncio orario tempo indeterminato determinato immediata possesso
    almeno minimo attenzione colloquio conoscitivo ringrazio ringraziamo ringraziando ringraziamento interesse
    disposizione trasferirmi trasferimento contribuire opportunita possibilita contattare contattati contatto cordiali
    saluti distinti presente proporre proposta proporre valutare valutazione considerazione occasione conoscere
    approfondire incontro trasformazione ampliamento organico selezionati selezione profili profilo pubblicata
    pubblicato leader offre offriamo sede proprio propria entusiasmo felice lieto grato mettere""".split())
_UNITS = {"due": 2, "tre": 3, "quattro": 4, "cinque": 5, "sei": 6, "sette": 7, "otto": 8, "nove": 9}
_TEENS = {"dieci": 10, "undici": 11, "dodici": 12, "tredici": 13, "quattordici": 14, "quindici": 15, "sedici": 16,
          "diciassette": 17, "diciotto": 18, "diciannove": 19, "cento": 100, "mille": 1000}
_TENS = {"venti": 20, "trenta": 30, "quaranta": 40, "cinquanta": 50, "sessanta": 60, "settanta": 70, "ottanta": 80,
         "novanta": 90}


@dataclass(frozen=True)
class Cited:
    """Una frase scritta da un ruolo AI con la voce della scheda che la sostiene (`work[0]`; una voce di lavoro o di
    studio più competenze, lingue, patenti: `work[0]+patenti[0]`); `None` per cortesia e motivazione."""
    text: str
    ref: str | None = None


@dataclass(frozen=True)
class AdWords:
    """Le parole dell'annuncio. `names` (azienda, fonte) non sono fatti sul capo; `title` è libero nelle frasi senza
    riferimento («mi candido come magazziniere»). Le parole chiave di `asks` (il testo dell'annuncio) sono fatti: in una
    frase che cita una voce, con quelle del titolo, devono stare nella voce; senza riferimento bloccano. È così che si
    copia un requisito che il capo non ha («mi occupavo di saldatura a filo»)."""
    names: tuple[str, ...] = ()
    title: str = ""
    asks: str = ""


@dataclass(frozen=True)
class _Entry:
    words: frozenset[str]  # radici delle parole
    nums: frozenset[int]  # numeri, date e durata in anni
    flat: str  # radici in fila, per ruoli e competenze di più parole


def _stem(word: str) -> str:
    return word[:-1] if len(word) > 3 and word[-1] in "aeio" else word


_GENERIC_STEMS = frozenset(_stem(w) for w in _GENERIC)


def _keyword(low: str) -> bool:
    """Parola chiave dell'annuncio (competenza, termine tecnico): lunga, e né cortesia né formula di ogni annuncio,
    anche in un'altra forma («candido» come «candidatura»)."""
    return len(low) >= 6 and not low[0].isdigit() and not _near(_stem(low), _GENERIC_STEMS)


def _int(token: str) -> int:
    return int(re.sub(r"[.,]", "", token))


def _number(word: str) -> int | None:
    """Numero scritto in lettere («sei», «ventidue»); «un», «una», «uno» da soli sono articoli o pronomi."""
    if word in _UNITS or word in _TEENS or word in _TENS:
        return _UNITS.get(word) or _TEENS.get(word) or _TENS[word]
    units = {**_UNITS, "uno": 1}
    for tens, value in _TENS.items():
        if word.startswith(tens[:-1]) and (unit := units.get(word[len(tens) - 1:]) or units.get(word[len(tens):])):
            return value + unit
    return None


def _stems(text: str) -> list[str]:
    return [_stem(t) for t in _TOKEN_RE.findall(_plain(text)) if not t[0].isdigit()]


def _flat(text: str) -> str:
    return " " + " ".join(_stems(text)) + " "


def _values(value: object) -> list[str]:
    if isinstance(value, dict):
        return [s for k, v in value.items() if k not in ("source", "manual_fields") for s in _values(v)]
    if isinstance(value, list):
        return [s for v in value for s in _values(v)]
    return [value] if isinstance(value, str) else []


def _years(start: str | None, end: str | None) -> set[int]:
    """Durata di una voce in anni interi: «sei anni presso Ditta Finta» si cita dalle date della voce."""
    today = clock.today_rome()
    a = parse_it_date(start)
    b = parse_it_date(end) if end else PartialDate(year=today.year, month=today.month)
    if not (a and a.year and b and b.year):
        return set()
    years = max(0, months_between(a, b)) / 12
    return {math.floor(years), math.ceil(years)}


def _entry(texts: list[str], nums: set[int]) -> _Entry:
    text = " ".join(texts)
    digits = {_int(t) for t in _TOKEN_RE.findall(text) if t[0].isdigit()}
    return _Entry(frozenset(_stems(text)), frozenset(nums | digits), _flat(text))


def _entries(master: Sheet) -> dict[str, _Entry]:
    data = master.model_dump(mode="json")
    out: dict[str, _Entry] = {}
    for key in _LISTS:
        for i, item in enumerate(data[key]):
            texts, nums = _values(item), set()
            if key in ("work", "education"):
                nums = _years(item.get("startDate"), item.get("endDate"))
            if key == "patenti":
                texts += ["patente", *(["CQC"] if item.get("cqc") else [])]
            out[f"{key}[{i}]"] = _entry(texts, nums)
    for k in ("name", "label", "summary", "location"):
        out[f"basics.{k}"] = _entry(_values(data["basics"].get(k)), set())
    out["disponibilita"] = _entry(_values(data["disponibilita"]), set())
    return out


def _phrases(master: Sheet) -> frozenset[str]:
    """Ruoli, titoli, competenze e lingue del profilo: dirli è un fatto, anche in minuscolo."""
    data = master.model_dump(mode="json")
    found = {_flat(v).strip() for key, fields in _PHRASE_FIELDS.items() for item in data[key] for f in fields
             for v in _values(item.get(f))}
    return frozenset(p for p in found if len(p) >= 4)


def with_ids(master: Sheet) -> dict[str, Any]:
    """La scheda per il ruolo che scrive: ogni voce con il suo `id` (`work[0]`…), da citare frase per frase. Al cloud
    vanno gli identificativi; i testi li pseudonimizza `run_role`."""
    data = master.model_dump(mode="json", exclude_none=True)
    for key in _LISTS:
        data[key] = [{"id": f"{key}[{i}]", **item} for i, item in enumerate(data.get(key) or [])]
    return data


def _near(stem: str, words: frozenset[str]) -> bool:
    if stem in words:
        return True
    return len(stem) >= 5 and any(len(w) >= 5 and (w.startswith(stem) or stem.startswith(w)) for w in words)


@dataclass(frozen=True)
class _Ad:
    names: frozenset[str]
    title: frozenset[str]
    asks: frozenset[str]

    @classmethod
    def of(cls, ad: AdWords) -> _Ad:
        tokens = _TOKEN_RE.findall(_plain(f"{ad.title} {ad.asks}"))
        asks = frozenset(_stem(t) for t in tokens if _keyword(t))
        return cls(frozenset(_stems(" ".join(ad.names))), frozenset(_stems(ad.title)), asks)


def _marks(sentence: str, phrases: frozenset[str], ad: _Ad, cited: bool) -> dict[str, str]:
    """I fatti della frase (chiave confrontabile → come appaiono): numeri anche in lettere, nomi propri e sigle,
    ruoli e competenze del profilo, parole chiave dell'annuncio (il titolo solo in una frase che cita una voce)."""
    for rx, full in _TITLE_FORMS:
        sentence = rx.sub(full, sentence)
    out: dict[str, str] = {}
    after_title = False
    for i, tok in enumerate(_TOKEN_RE.findall(sentence)):
        low = _plain(tok)
        stem = _stem(low)
        if tok[0].isdigit() or (n := _number(low)) is not None:
            out[f"n:{_int(tok) if tok[0].isdigit() else n}"] = tok
        elif low in _HONORIFICS:
            after_title = True
            continue
        elif tok[0].isupper() and after_title:
            continue  # il nome del destinatario
        elif (tok[0].isupper() and (i > 0 or (tok.isupper() and len(tok) > 1)) and low not in _COURTESY
              and stem not in ad.names and (cited or stem not in ad.title)):  # titolo e città: liberi senza voce
            out[f"w:{stem}"] = tok
        elif (_keyword(low) and _near(stem, ad.asks)
              and (cited or not _near(stem, ad.title))):  # senza riferimento il titolo resta libero
            out[f"w:{stem}"] = tok
        after_title = False
    flat = _flat(sentence)
    for p in phrases:
        if f" {p} " in flat and (cited or not set(p.split()) <= ad.title):
            out[f"p:{p}"] = p
    return out


def facts_beyond(master: Sheet, text: str, source: str) -> bool:
    """Il testo ha fatti (numeri anche in lettere, nomi, ruoli, competenze) che `source` non dice: per le risposte
    tratte da una lettera, dove non basta che il fatto sia nella scheda. Ogni nome conta, anche quello del titolo; ruoli,
    lingue e titoli di studio contano anche fuori dal profilo (`self_facts`)."""
    phrases, ad = _phrases(master), _Ad.of(AdWords())
    nums = {int(k[2:]) for s in sentences(source) for k in _marks(s, phrases, ad, cited=True) if k.startswith("n:")}
    have = [_entry([source], nums)]
    return any(not _backed(key, have) for s in sentences(text)
               for key in {**_marks(s, phrases, ad, cited=True), **_self_facts(s)})


def _self_facts(sentence: str) -> dict[str, str]:
    """Ruoli, lingue e titoli di studio della frase, anche se il profilo non li ha; le formule di ogni annuncio no."""
    words = [t for t in _TOKEN_RE.findall(_plain(sentence)) if not t[0].isdigit()]
    return {f"w:{_stem(w)}": w for w in claimed(words) if not _near(_stem(w), _GENERIC_STEMS)}


def _backed(key: str, entries: list[_Entry]) -> bool:
    kind, value = key.split(":", 1)
    if kind == "n":
        return any(int(value) in e.nums for e in entries)
    if kind == "p":
        return any(f" {value} " in e.flat for e in entries)
    return any(_near(value, e.words) for e in entries)


def _cited(ref: str | None, entries: dict[str, _Entry]) -> list[_Entry] | None:
    """Le voci citate; `None` se manca il riferimento, se una voce non c'è o se si citano due voci di lavoro o studio."""
    if ref == WHOLE_SHEET:
        return list(entries.values())
    parts = [p.strip() for p in (ref or "").split("+") if p.strip()]
    if not parts or any(p not in entries for p in parts) or sum(p.startswith(_MAIN) for p in parts) > 1:
        return None
    return [entries[p] for p in parts]


def provenance(master: Sheet, cited: Sequence[Cited], ad: AdWords | None = None) -> list[Provenance]:
    """Frase per frase: `libera` se non ha fatti; altrimenti `fatto`, con il riferimento solo se ogni fatto sta nella
    voce citata (`ref=None` blocca). Profilo vuoto: ogni riferimento manca, le frasi senza fatti restano libere."""
    entries, phrases, words = _entries(master), _phrases(master), _Ad.of(ad or AdWords())
    out: list[Provenance] = []
    for item in cited:
        sentence = " ".join(item.text.split())
        if not sentence:
            continue
        parts = _cited(item.ref, entries)
        marks = _marks(sentence, phrases, words, cited=parts is not None)
        if not marks:
            out.append(Provenance(sentence, item.ref if parts else None, "libera"))
            continue
        missing = tuple(shown for key, shown in marks.items() if parts is None or not _backed(key, parts))
        out.append(Provenance(sentence, None if missing else item.ref, "fatto", missing))
    return out


def sentences(text: str) -> list[str]:
    """Le frasi di un testo senza riferimenti (risposte, lettere modificate): «Dott. Rossi» resta unito."""
    out: list[str] = []
    for para in re.split(r"\n\s*\n", text):
        start = len(out)
        for piece in _SPLIT_RE.split(" ".join(para.split())):
            if len(out) > start and _ABBREV_RE.search(out[-1]):
                out[-1] += " " + piece
            elif piece:
                out.append(piece)
    return out


def align(text: str, cited: Sequence[Cited]) -> list[Cited]:
    """Le frasi di `text` con il loro riferimento: le frasi scritte dal ruolo si ritrovano nel testo, ciò che resta
    (testo modificato o aggiunto) non ha riferimento."""
    flat = " ".join(text.split())
    out: list[Cited] = []
    pos = 0
    for c in cited:
        sentence = " ".join(c.text.split())
        at = flat.find(sentence, pos) if sentence else -1
        if at < 0:
            continue
        out += [Cited(s) for s in sentences(flat[pos:at])]
        out.append(Cited(sentence, c.ref))
        pos = at + len(sentence)
    return out + [Cited(s) for s in sentences(flat[pos:])]
