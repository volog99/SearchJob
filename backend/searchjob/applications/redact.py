"""Filtro locale per tipo e segnaposti tipizzati (spec dell'invio §6.1, `gate.final`).

Ciò che si compila nel modulo non arriva mai in chiaro all'AI:
- un campo preso dal profilo si confronta qui, in modo deterministico, e all'AI va solo `<TELEFONO:ok>` o
  `<TELEFONO:diverso>`;
- il testo libero (risposte della banca, alias, lettera) passa da `redact`, che mette i segnaposti sopra date,
  URL, importi, CAP, codici, indirizzo e città del profilo; poi `run_role` lo pseudonimizza.
Nessuna chiamata all'AI, nessun dato salvato."""

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from searchjob.profiles import split_name

_MONTHS = ("gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre|"
           "gen|feb|mar|apr|mag|giu|lug|ago|set|ott|nov|dic")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_URL = re.compile(r"\b(?:https?://|www\.)[^\s,;)]+|\b[\w-]+(?:\.[\w-]+)*\.(?:com|it|eu|net|org|io|me)/[^\s,;)]*",
                  re.I)
_DATE = re.compile(rf"\b(?:\d{{4}}-\d{{1,2}}-\d{{1,2}}|\d{{1,2}}[/.-]\d{{1,2}}[/.-]\d{{2,4}}|"
                   rf"\d{{1,2}}\s+(?:{_MONTHS})\.?\s+\d{{4}}|(?:{_MONTHS})\.?\s+\d{{4}})\b", re.I)
_CODE = re.compile(r"\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b", re.I)  # codice fiscale, anche con cifra errata
# codice dopo un'etichetta («matricola: AB12345», «n. matricola 4521», «tessera n. 88»): l'etichetta resta
_LABELLED_CODE = re.compile(r"(?<!\w)((?:n\.?\s*)?(?:matricola|tessera|badge|iscrizione)(?:\s+n\.?)?\s*[:°]?\s*)"
                            r"(?=[A-Z0-9-]*\d)[A-Z0-9-]{3,}", re.I)
_AMOUNT = re.compile(r"(?:€\s?)\d[\d.,]*|\b\d{1,3}(?:\.\d{3})+(?:,\d+)?(?:\s?(?:€|euro|eur)\b)?|"
                     r"\b\d+(?:[.,]\d+)?\s?(?:€|euro\b|eur\b|k\b|mila\b)", re.I)
_CAP = re.compile(r"\b\d{5}\b")


def fold(text: str) -> str:
    s = unicodedata.normalize("NFD", (text or "").lower())
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


def _digits(text: str) -> str:
    out = re.sub(r"\D", "", text or "")
    if out.startswith("0039"):
        out = out[4:]
    elif out.startswith("39") and len(out) >= 11:
        out = out[2:]
    return out


def _url(text: str) -> str:
    s = fold(text).removeprefix("https://").removeprefix("http://").removeprefix("www.")
    return s.rstrip("/")


def _day(text: str) -> date | None:
    text = (text or "").strip()
    if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text):
        y, mo, d = (int(x) for x in m.groups())
    elif m := re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", text):
        d, mo, y = (int(x) for x in m.groups())
    else:
        return None
    try:
        return date(y, mo, d)
    except ValueError:
        return None


@dataclass(frozen=True)
class Known:
    """I valori del profilo con cui si confronta un campo compilato, già normalizzati. Tutti facoltativi."""
    names: frozenset[str] = frozenset()  # nomi, cognomi e nomi completi (anche in ordine inverso)
    emails: frozenset[str] = frozenset()
    phones: frozenset[str] = frozenset()
    urls: frozenset[str] = frozenset()
    city: str = ""
    address: str = ""
    postal: str = ""
    birth: date | None = None
    raw_texts: tuple[str, ...] = field(default=())  # città e indirizzo come scritti, per `redact`

    @classmethod
    def from_sheet(cls, sheet: dict[str, Any] | None, *, contacts: dict[str, Any] | None,
                   names: tuple[str | None, ...] = ()) -> Known:
        basics = (sheet or {}).get("basics") or {}
        location = basics.get("location") or {}
        full_names: set[str] = set()
        for full in (basics.get("name"), *names):
            if not full:
                continue
            first, last = split_name(full)
            full_names |= {fold(x) for x in (full, first, last, f"{last} {first}") if x and fold(x)}
        urls = [basics.get("url"), *((p or {}).get("url") for p in basics.get("profiles") or [])]
        return cls(names=frozenset(full_names),
                   emails=frozenset(fold(x) for x in (basics.get("email"), (contacts or {}).get("email")) if x),
                   phones=frozenset(d for x in (basics.get("phone"), (contacts or {}).get("phone"))
                                    if x and (d := _digits(x))),
                   urls=frozenset(_url(x) for x in urls if x),
                   city=fold(location.get("city") or ""), address=fold(location.get("address") or ""),
                   postal=(location.get("postalCode") or "").strip(), birth=_day(basics.get("birthDate") or ""),
                   raw_texts=tuple(x for x in (location.get("address"), location.get("city")) if x))

    @classmethod
    def of(cls, profile: Any) -> Known:
        return cls.from_sheet(profile.sheet, contacts=profile.contacts, names=(profile.name,))


def _word(value: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w){re.escape(value)}(?!\w)", re.I)


def redact(text: str, known: Known) -> str:
    """Segnaposti tipizzati sopra i valori che `pseudonymize` non copre (§6.1), dal più lungo al più corto."""
    out = _EMAIL.sub("<EMAIL>", text or "")
    out = _URL.sub("<URL>", out)
    if known.address and (address := next((x for x in known.raw_texts if fold(x) == known.address), "")):
        out = _word(address).sub("<INDIRIZZO>", out)
    out = _DATE.sub("<DATA>", out)
    out = _CODE.sub("<CODICE>", out)
    out = _LABELLED_CODE.sub(r"\1<CODICE>", out)
    out = _AMOUNT.sub("<IMPORTO>", out)
    out = _CAP.sub("<CAP>", out)
    if known.city and (city := next((x for x in known.raw_texts if fold(x) == known.city), "")):
        out = _word(city).sub("<CITTA>", out)
    return out


_TYPES = {"nome": "NOME", "cognome": "NOME", "nome_completo": "NOME", "email": "EMAIL", "telefono": "TELEFONO",
          "citta": "CITTA", "linkedin": "URL_PROFILO", "url": "URL_PROFILO", "sito": "URL_PROFILO",
          "data_nascita": "DATA_NASCITA", "indirizzo": "INDIRIZZO", "cap": "CODICE", "codice": "CODICE",
          "codice_fiscale": "CODICE", "matricola": "CODICE", "privacy_consenso": "CONSENSO"}
_YES = re.compile(r"^(si|yes|true|1)\b|accett|acconsent|consento|\bagree\b")
_NO = re.compile(r"\bnon\b|\bno\b|\bnot\b|nego|rifiut|disagree|false")


def _same(kind: str, text: str, known: Known) -> bool:
    value = fold(text)
    if kind == "NOME":
        return bool(value) and (value in known.names or " ".join(sorted(value.split())) in
                                {" ".join(sorted(n.split())) for n in known.names})
    if kind == "EMAIL":
        return value in known.emails
    if kind == "TELEFONO":
        return bool(_digits(text)) and _digits(text) in known.phones
    if kind == "CITTA":  # anche come opzione di un menu: «Lecco (LC)»
        return bool(known.city) and _word(known.city).search(value) is not None
    if kind == "URL_PROFILO":
        return bool(value) and _url(text) in known.urls
    if kind == "DATA_NASCITA":
        return known.birth is not None and _day(text) == known.birth
    if kind == "INDIRIZZO":
        return bool(known.address) and value == known.address
    if kind == "CODICE":
        return bool(known.postal) and value == fold(known.postal)
    if kind == "CONSENSO":
        return bool(_YES.search(value)) and not _NO.search(value)
    return False


def placeholder(canonical: str, text: str, known: Known) -> str:
    """`<TIPO:ok>` se il valore scritto è quello del profilo, altrimenti `<TIPO:diverso>` (anche con il profilo
    vuoto o un campo che il profilo non ha: mai «ok» senza riscontro)."""
    kind = _TYPES.get(canonical, "CAMPO")
    return f"<{kind}:{'ok' if _same(kind, text, known) else 'diverso'}>"


def differs(token: str) -> bool:
    return token.endswith(":diverso>")
