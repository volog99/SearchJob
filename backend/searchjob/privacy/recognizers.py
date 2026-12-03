# Modello di riferimento: career-ops/lib/privacy-guard.mjs (valori protetti + pattern)
"""Riconoscitori deterministici di dati personali italiani più i valori noti del profilo."""

import re
import unicodedata
from dataclasses import dataclass

_CF_RE = re.compile(
    r"\b[A-Z]{6}[0-9LMNPQRSTUV]{2}[A-EHLMPR-T][0-9LMNPQRSTUV]{2}[A-Z][0-9LMNPQRSTUV]{3}[A-Z]\b", re.I)
_IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]){11,32}", re.I)
_IBAN_LEN = {"IT": 27, "SM": 27, "FR": 27, "DE": 22, "ES": 24, "GB": 22, "CH": 21, "AT": 20, "BE": 16, "NL": 18}
_PHONE_RE = re.compile(r"(?<![\w+])(?:\+39|0039)? ?(?:3\d{2}|0\d{1,3})(?:[ .-]?\d){5,8}\b")
# Gli identificatori (UUID 8-4-4-4-12) non sono dati personali: le loro cifre non sono telefoni né altro
_UUID_RE = re.compile(r"(?<![\w-])[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}(?![\w-])", re.I)
_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
_DOC_RES = [re.compile(p) for p in (
    r"\b[A-Z]{2}\d{5}[A-Z]{2}\b",       # carta d'identità elettronica
    r"\b[A-Z]{2}\d{7}[A-Z]?\b",         # passaporto / patente
    r"\bU1[A-Z0-9]{7}[A-Z]\b",          # patente (formato U1)
)]
_MONTHS = "gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre"
_BIRTH_RE = re.compile(
    rf"(?:\bnat[oa]\b[^\n]{{0,40}}?\bil|\bdata di nascita:?)\s*(\d{{1,2}}[/.-]\d{{1,2}}[/.-]\d{{2,4}}|\d{{1,2}}\s+(?:{_MONTHS})\s+\d{{4}})", re.I)
_NAME_WORD = r"[A-ZÀ-Ý][A-Za-zÀ-ÿ'’]+"
_LABELLED_NAME_RE = re.compile(
    rf"(?:\b(?:sottoscritt[oa]|intestat[oa] a|assicurat[oa]|partecipante|mi chiamo|sig\.(?:ra)?|nome e cognome|cognome e nome|nominativo)\s*:?\s+)"
    rf"({_NAME_WORD}(?:\s+{_NAME_WORD}){{1,3}})", re.I)
_COMPANY_WORDS = {"SRL", "SPA", "SNC", "SAS", "SRLS", "S.R.L", "S.P.A", "COOP", "GROUP", "ITALIA"}
_HEADING_WORDS = {"CURRICULUM", "VITAE", "EUROPASS", "INFORMAZIONI", "PERSONALI", "CV", "PROFILO", "ESPERIENZE"}
_ADDRESS_RE = re.compile(
    r"\b(?:via|viale|piazza|piazzale|corso|vicolo|largo|strada|contrada|localit[aà])\s+"
    r"[A-ZÀ-Ý][\w'’ .]{1,40}?\s\d{1,4}[a-zA-Z]?\b", re.I)
_KNOWN_KIND = {"nome": "NOME", "cognome": "NOME", "indirizzo": "INDIRIZZO", "email": "EMAIL", "telefono": "TEL"}

_CF_ODD = dict(zip("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                   [1, 0, 5, 7, 9, 13, 15, 17, 19, 21, 1, 0, 5, 7, 9, 13, 15, 17, 19, 21, 2, 4, 18, 20, 11, 3,
                    6, 8, 12, 14, 16, 10, 22, 25, 24, 23], strict=True))
_CF_EVEN = {**{str(i): i for i in range(10)}, **{c: i for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ")}}


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    kind: str


def cf_valid(cf: str) -> bool:
    cf = cf.upper()
    total = sum(_CF_ODD[c] if i % 2 == 0 else _CF_EVEN[c] for i, c in enumerate(cf[:15]))
    return chr(65 + total % 26) == cf[15]


def _iban_valid(compact: str) -> bool:
    rearranged = compact[4:] + compact[:4]
    return int("".join(str(int(c, 36)) for c in rearranged)) % 97 == 1


def _iban_spans(text: str) -> list[Span]:
    spans = []
    for m in _IBAN_RE.finditer(text):
        raw = m.group(0)
        lengths = [_IBAN_LEN[raw[:2].upper()]] if raw[:2].upper() in _IBAN_LEN else range(34, 14, -1)
        for n in lengths:
            count, end = 0, 0
            for i, ch in enumerate(raw):
                if ch != " ":
                    count += 1
                if count == n:
                    end = i + 1
                    break
            if end and _iban_valid(raw[:end].replace(" ", "").upper()):
                spans.append(Span(m.start(), m.start() + end, "IBAN"))
                break
    return spans


def fold(text: str) -> str:
    """Minuscole senza accenti, apostrofi tipografici normalizzati; stessa lunghezza del testo."""
    return "".join(unicodedata.normalize("NFD", c)[0].lower() if c not in "’‘`´" else "'" for c in text)


def _known_spans(text: str, known: dict[str, str]) -> list[Span]:
    folded, spans = fold(text), []
    for key, value in known.items():
        value = (value or "").strip()
        if len(value) < 2:
            continue
        pattern = r"\s+".join(re.escape(part) for part in fold(value).split())
        for m in re.finditer(rf"(?<!\w){pattern}(?!\w)", folded):
            spans.append(Span(m.start(), m.end(), _KNOWN_KIND.get(key, "NOME")))
    return spans


def _heading_name_spans(text: str) -> list[Span]:
    """Nome in testa al documento (prime righe brevi fatte solo di parole con l'iniziale maiuscola)."""
    spans, offset = [], 0
    for i, line in enumerate(text.splitlines(keepends=True)):
        stripped = line.strip()
        words = stripped.split()
        if i < 4 and 2 <= len(words) <= 4 and all(re.fullmatch(_NAME_WORD, w) for w in words) \
                and not {w.upper().strip(".") for w in words} & (_HEADING_WORDS | _COMPANY_WORDS):
            start = offset + line.index(stripped)
            spans.append(Span(start, start + len(stripped), "NOME"))
            for w in words:  # le stesse parole nel resto del testo
                for m in re.finditer(rf"(?<!\w){re.escape(fold(w))}(?!\w)", fold(text)):
                    spans.append(Span(m.start(), m.end(), "NOME"))
            break
        offset += len(line)
    return spans


def find_pii(text: str, known: dict[str, str]) -> list[Span]:
    spans = _known_spans(text, known) + _iban_spans(text) + _heading_name_spans(text)
    spans += [Span(m.start(1), m.end(1), "NOME") for m in _LABELLED_NAME_RE.finditer(text)]
    spans += [Span(m.start(), m.end(), "CF") for m in _CF_RE.finditer(text) if cf_valid(m.group(0))]
    spans += [Span(m.start(), m.end(), "EMAIL") for m in _EMAIL_RE.finditer(text)]
    spans += [Span(m.start(), m.end(), "TEL") for m in _PHONE_RE.finditer(text)]
    spans += [Span(m.start(), m.end(), "DOC") for r in _DOC_RES for m in r.finditer(text)]
    spans += [Span(m.start(1), m.end(1), "NASCITA") for m in _BIRTH_RE.finditer(text)]
    spans += [Span(m.start(), m.end(), "INDIRIZZO") for m in _ADDRESS_RE.finditer(text)]
    ids = [m.span() for m in _UUID_RE.finditer(text)]
    spans = [s for s in spans if not any(a <= s.start and s.end <= b for a, b in ids)]
    chosen: list[Span] = []
    for span in sorted(spans, key=lambda s: (s.start, -(s.end - s.start))):
        if not chosen or span.start >= chosen[-1].end:
            chosen.append(span)
    return chosen
