"""Parole chiave senza forzature e controllo di stile (spec CV e colloqui §2), tutto in locale.

Il Redattore può aggiungere al massimo 5 parole chiave dell'annuncio, e solo se corrispondono a
competenze o esperienze già nel profilo. Il confronto è per lemmi (simplemma); sigle e nomi di
prodotto (SAP, HACCP, Excel) non si lemmatizzano."""

import re
from collections import Counter
from dataclasses import dataclass, field
from difflib import SequenceMatcher

import simplemma

from searchjob.profiles.sheet import Sheet

DEFAULT_LIMIT = 5
MAX_REWRITTEN = 70  # % di frasi riscritte oltre cui si avvisa
MAX_LENGTH_DELTA = 50  # % di differenza nella lunghezza media delle frasi
SIMILAR = 0.6
_WORD = re.compile(r"[A-Za-zÀ-ÿ0-9][A-Za-zÀ-ÿ0-9+#]*")
_SENTENCE = re.compile(r"[^.!?\n]+[.!?]?")
_STOP = {"di", "del", "dello", "della", "dei", "degli", "delle", "e", "ed", "il", "lo", "la", "i", "gli", "le",
         "un", "uno", "una", "uso", "con", "per", "in", "a", "da", "al", "alla", "ai", "su", "che", "non", "o"}
_KEEP = {"sap", "haccp", "excel", "word", "office", "autocad", "python", "java", "sql", "erp", "crm", "plc", "cnc",
         "ple", "cqc", "iso", "gdpr", "linkedin"}


def _forms(word: str) -> frozenset[str]:
    """Parola e lemma: simplemma a volte sbaglia il lemma del singolare («inventario» → «inventariare»),
    quindi si confrontano entrambe le forme."""
    low = word.lower()
    if low in _KEEP or (word.isupper() and len(word) > 1) or any(c.isdigit() for c in word):
        return frozenset({low})
    return frozenset({low, simplemma.lemmatize(low, lang="it").lower()})


def _lemmas(text: str) -> list[frozenset[str]]:
    return [_forms(w) for w in _WORD.findall(text or "")]


def _profile_terms(sheet: Sheet) -> list[str]:
    terms = [s.name for s in sheet.skills] + [k for s in sheet.skills for k in s.keywords]
    terms += [w.position for w in sheet.work] + [c.name for c in sheet.certificates]
    terms += [a.nome for a in sheet.attestati]
    seen: set[str] = set()
    out = []
    for term in (t.strip() for t in terms if t and t.strip()):
        if term.lower() not in seen:
            seen.add(term.lower())
            out.append(term)
    return out


def _position(term: str, words: list[frozenset[str]]) -> int | None:
    """Posizione del termine nel testo se tutte le sue parole (non vuote) ci sono, altrimenti None."""
    needed = [f for f in _lemmas(term) if not f & _STOP]
    if not needed:
        return None
    hits = [next((i for i, w in enumerate(words) if w & f), None) for f in needed]
    return None if None in hits else min(h for h in hits if h is not None)


def allowed_keywords(posting: str, sheet: Sheet, limit: int | None = DEFAULT_LIMIT) -> list[str]:
    """Termini del profilo che compaiono nell'annuncio, nell'ordine dell'annuncio, al massimo `limit`."""
    words = _lemmas(posting)
    found = [(pos, term) for term in _profile_terms(sheet) if (pos := _position(term, words)) is not None]
    return [term for _, term in sorted(found)][: DEFAULT_LIMIT if limit is None else limit]  # 0 = nessuna


def added_keywords(base: str, tailored: str, allowed: list[str]) -> list[str]:
    """Parole chiave ammesse presenti nel CV adattato ma non in quello base (da evidenziare)."""
    base_words, new_words = _lemmas(base), _lemmas(tailored)
    return [k for k in allowed if _position(k, new_words) is not None and _position(k, base_words) is None]


@dataclass
class StyleReport:
    avg_sentence_delta: int  # % di differenza della lunghezza media delle frasi
    rewritten_pct: int  # % di frasi del CV adattato senza una frase simile nel CV base
    repeated: list[str] = field(default_factory=list)
    gulpease_base: int = 0
    gulpease_tailored: int = 0
    warn: bool = False


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE.findall(text or "") if _WORD.search(s)]


def gulpease(text: str) -> int:
    """Indice di leggibilità per l'italiano (0–100, più alto = più facile)."""
    words = _WORD.findall(text or "")
    if not words:
        return 0
    letters = sum(len(w) for w in words)
    return round(89 + (300 * max(1, len(_sentences(text))) - 10 * letters) / len(words))


def _avg_len(sentences: list[str]) -> float:
    return sum(len(_WORD.findall(s)) for s in sentences) / len(sentences) if sentences else 0.0


def style_report(base_text: str, tailored_text: str, *, max_rewritten: int | None = MAX_REWRITTEN,
                 max_length_delta: int | None = MAX_LENGTH_DELTA) -> StyleReport:
    base, new = _sentences(base_text), _sentences(tailored_text)
    if not base or not new:
        return StyleReport(0, 0)
    delta = round(abs(_avg_len(new) - _avg_len(base)) / _avg_len(base) * 100) if _avg_len(base) else 0
    rewritten = sum(1 for s in new if max(SequenceMatcher(None, s.lower(), b.lower()).ratio() for b in base) < SIMILAR)
    pct = round(rewritten / len(new) * 100)
    counts_new = Counter(w.lower() for w in _WORD.findall(tailored_text) if len(w) >= 5)
    counts_base = Counter(w.lower() for w in _WORD.findall(base_text) if len(w) >= 5)
    repeated = sorted(w for w, n in counts_new.items() if n >= 3 and counts_base[w] < 3 and w not in _STOP)
    warn = (pct > (max_rewritten or MAX_REWRITTEN) or delta > (max_length_delta or MAX_LENGTH_DELTA)
            or bool(repeated))
    return StyleReport(delta, pct, repeated, gulpease(base_text), gulpease(tailored_text), warn)
