"""Omonimi e vita privata (spec §5 «Omonimi», §7 «Persona»). Tappa N1.

I raccoglitori restituiscono prove `incerta`; il servizio chiama `apply` una volta per soggetto, prima della sintesi.
`screen` è il solo filtro della persona: lo usa già il raccoglitore della persona, così una prova privata non si
salva nemmeno negli stati intermedi."""

import re
import unicodedata
from functools import cache
from pathlib import Path

import yaml  # type: ignore[import-untyped]

from searchjob.inquiry.policy import host_of
from searchjob.inquiry.types import Evidence, Match, Subject
from searchjob.jobs import similar

PRIVATE_TERMS = Path(__file__).parent / "data" / "private_terms.yaml"

_LEGAL_FORMS = {"srl", "srls", "spa", "snc", "sas", "sapa", "scarl", "scrl", "scpa", "coop", "onlus", "ets", "ltd",
                "gmbh", "inc", "sa"}
_RECRUITING = re.compile(r"\b(?:recruit\w*|selezion\w*|colloqui\w*|hr|risorse umane|agenzi[ae]|talent\w*|"
                         r"head ?hunter\w*|ricerca (?:e selezione|del personale|personale))\b")


def fold(text: str | None) -> str:
    """Minuscole, senza accenti, punteggiatura → spazio: «All'indirizzo E-mail» → «all indirizzo e mail»."""
    plain = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return " ".join(re.findall(r"[a-z0-9]+", plain))


def is_legal_form(word: str) -> bool:
    """«S.r.l.», «SpA», «srls»…: forma societaria in fondo a un nome."""
    return fold(word.replace(".", "")) in _LEGAL_FORMS


def name_words(name: str | None) -> str:
    """Nome piegato senza forma societaria: «Acme Finta S.r.l.» → «acme finta» (se resta vuoto, il nome intero)."""
    words = fold((name or "").replace(".", "")).split()
    core = list(words)
    while core and core[-1] in _LEGAL_FORMS:
        core.pop()
    return " ".join(core or words)


def cites(text: str, phrase: str) -> bool:
    """`phrase` (già piegata) nel testo piegato, a parole intere."""
    return bool(phrase) and f" {phrase} " in f" {text} "


@cache
def _private() -> tuple[tuple[str, ...], re.Pattern[str]]:
    data = yaml.safe_load(PRIVATE_TERMS.read_text(encoding="utf-8")) or {}
    sites = tuple(str(s).lower() for s in data.get("siti") or ())
    words = "|".join(f"(?:{w})" for w in data.get("parole") or ())
    return sites, re.compile(rf"\b(?:{words})\b" if words else r"(?!)")


def private_site(url_or_host: str | None) -> bool:
    name = host_of(url_or_host or "")
    return any(name == s or name.endswith("." + s) for s in _private()[0])


def private_text(text: str) -> bool:
    return bool(_private()[1].search(fold(text)))


def _without(text: str, phrases: list[str]) -> str:
    """Testo piegato senza le frasi date, a parole intere: «Chiesa» del cognome o «Figli» di «Bianchi & Figli» non
    sono vita privata. Si tolgono solo le frasi intere: «va in chiesa» resta."""
    for phrase in sorted({p for p in phrases if p}, key=len, reverse=True):
        text = re.sub(rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])", "|", text)
    return text


def _keeps_person(subject: Subject, ev: Evidence) -> bool:
    text = fold(f"{ev.title} {ev.excerpt}")
    names = [fold(subject.name), name_words(subject.name), fold(subject.employer), name_words(subject.employer)]
    if private_site(ev.site) or private_site(ev.url) or _private()[1].search(_without(text, names)):
        return False
    if not cites(text, name_words(subject.name)):
        return False
    return cites(text, name_words(subject.employer)) or bool(_RECRUITING.search(text))


def screen(subject: Subject, evidence: list[Evidence]) -> list[Evidence]:
    """Per la persona tiene solo le prove che citano il nome con l'`employer` o una parola del reclutamento, e
    scarta social personali, elenchi e parole di vita privata (`data/private_terms.yaml`). Altri soggetti: invariati."""
    if subject.kind != "persona":
        return list(evidence)
    return [ev for ev in evidence if _keeps_person(subject, ev)]


def _cites_domain(subject: Subject, ev: Evidence) -> bool:
    domain = (subject.domain or "").lower().removeprefix("www.")
    if not domain:
        return False
    url_host = host_of(ev.url or "")
    if url_host == domain or url_host.endswith("." + domain):
        return True
    raw = f"{ev.title} {ev.excerpt}".lower()
    return bool(re.search(rf"(?<![a-z0-9-]){re.escape(domain)}(?![a-z0-9-])", raw))


def _cites_vat(subject: Subject, ev: Evidence) -> bool:
    digits = re.sub(r"\D", "", subject.vat or "")
    return bool(digits) and bool(re.search(rf"(?<!\d){digits}(?!\d)", f"{ev.title} {ev.excerpt}"))


def _match(subject: Subject, ev: Evidence) -> Match:
    if _cites_domain(subject, ev) or _cites_vat(subject, ev):
        return "certa"
    text = fold(f"{ev.title} {ev.excerpt}")
    if cites(text, name_words(subject.name)) and (
            cites(text, city_words(subject.city)) or
            (subject.kind == "persona" and cites(text, name_words(subject.employer)))):
        return "probabile"
    return "incerta"


def city_words(city: str | None) -> str:
    """Solo la prima parte della città: «Bologna (BO)» → «bologna», «San Lazzaro di Savena, Bologna» → il comune."""
    return fold(re.split(r"[(,/;]| - ", city or "", maxsplit=1)[0])


def _url_key(url: str | None) -> str:
    return (url or "").split("#", 1)[0].rstrip("/").lower()


def apply(subject: Subject, evidence: list[Evidence]) -> list[Evidence]:
    """Assegna `match` (`certa` con dominio o partita IVA, `probabile` con nome e città, o per la persona con
    `employer`; `incerta` col solo nome) e scarta: i doppioni (stesso URL o estratto quasi uguale) e, per la persona,
    ciò che `screen` scarta. I segnali locali (`annuncio`) restano come sono. Non cambia l'ordine."""
    kept: list[Evidence] = []
    urls: set[str] = set()
    for ev in screen(subject, evidence):
        if ev.category == "annuncio":
            kept.append(ev)
            continue
        url = _url_key(ev.url)
        text = ev.excerpt.lower()
        if (url and url in urls) or any(similar(text, k.excerpt.lower()) for k in kept if k.category != "annuncio"):
            continue
        urls.add(url)
        kept.append(ev.model_copy(update={"match": _match(subject, ev)}))
    return kept
