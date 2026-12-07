"""Sintesi con il ruolo `reputazione_soggetto` (spec indagine §4.4, §6, §7).

Al modello vanno solo `{n, categoria, sito, data, estratto, corrispondenza, voto}` (mai link né titoli), ripuliti da
`sanitize_external`: un estratto con istruzioni per l'AI resta contato ma senza testo. Il nome della persona (e le
sue varianti) diventa `<PERSONA_1>` **qui**, prima di `run_role` (che pseudonimizza solo i dati del capo); una prova
in cui il nome resta dopo la sostituzione non parte. Il nome torna in locale nell'uscita, dopo la verifica delle
fonti (`fidelity.check`), che lavora sugli stessi testi mandati al modello."""

import logging
import re
import unicodedata
import uuid
from datetime import date
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlmodel import Session

from searchjob.ai.runner import run_role
from searchjob.inquiry.fidelity import check
from searchjob.inquiry.policy import MAX_EVIDENCE
from searchjob.inquiry.types import (
    GIUDIZIO_MAX,
    Alarm,
    Evidence,
    Report,
    Sections,
    SectionSentence,
    Sentence,
    Subject,
)
from searchjob.privacy import Data, sanitize_external

log = logging.getLogger(__name__)

ROLE = "reputazione_soggetto"
DISCARDED = "[estratto scartato: conteneva istruzioni rivolte all'AI]"
_RANK = {"certa": 0, "probabile": 1, "incerta": 2}
_WORD = re.compile(r"[a-z0-9]+")
_PLACEHOLDER = re.compile(r"<PERSONA_\d+>")


def _fold(text: str) -> str:
    return unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()


def select(evidence: list[Evidence], limit: int = MAX_EVIDENCE) -> list[Evidence]:
    """Al massimo `limit` prove, a turno per categoria, le più `certa` e più recenti per prime; in ordine di `n`."""
    queues: dict[str, list[Evidence]] = {}
    for item in sorted(evidence, key=lambda e: (_RANK.get(e.match, 2), -(e.published_at or date.min).toordinal())):
        queues.setdefault(item.category, []).append(item)
    chosen: list[Evidence] = []
    while len(chosen) < limit and any(queues.values()):
        for queue in queues.values():
            if queue and len(chosen) < limit:
                chosen.append(queue.pop(0))
    return sorted(chosen, key=lambda e: e.n)


class PersonMask:
    """Nome della persona ↔ `<PERSONA_n>`. Varianti: nome e cognome nei due ordini, iniziale e cognome, ogni parola
    del nome di almeno 3 lettere; con e senza accenti, maiuscole o minuscole."""

    def __init__(self, people: list[Subject]) -> None:
        self._people: list[tuple[str, str, re.Pattern[str], list[str], str]] = []
        self.placeholders: dict[str, str] = {}  # nome → segnaposto
        names = list(dict.fromkeys(p.name for p in people if p.name.split()))
        for i, name in enumerate(names, 1):
            person = Subject(kind="persona", name=name)
            words = person.name.split()
            self.placeholders[name] = f"<PERSONA_{i}>"
            variants = {person.name, " ".join(reversed(words)), *(w for w in words if len(w) >= 3)}
            if len(words) > 1:
                variants |= {f"{words[0][0]}. {' '.join(words[1:])}", f"{words[0][0]} {' '.join(words[1:])}"}
            variants |= {_fold(v) for v in variants}
            alternation = "|".join(re.escape(v).replace(r"\ ", r"\s+")
                                   for v in sorted(variants, key=len, reverse=True))
            pattern = re.compile(rf"(?<!\w)(?:{alternation})(?!\w)", re.I)
            tokens = [t for t in _WORD.findall(_fold(person.name)) if len(t) >= 3]
            self._people.append((f"<PERSONA_{i}>", person.name, pattern, tokens, "".join(_WORD.findall(_fold(person.name)))))

    def mask(self, text: str) -> str:
        for placeholder, _name, pattern, _tokens, _compact in self._people:
            text = pattern.sub(placeholder, text)
        return text

    def leaks(self, text: str) -> bool:
        """Il nome resta riconoscibile (accenti diversi, parole attaccate…): il testo non parte."""
        folded = _fold(_PLACEHOLDER.sub(" ", text))
        words, compact = set(_WORD.findall(folded)), "".join(_WORD.findall(folded))
        return any((full and full in compact) or words & set(tokens) for _p, _n, _r, tokens, full in self._people)

    def safe(self, text: str) -> str | None:
        masked = self.mask(text)
        return None if self.leaks(masked) else masked

    def unmask(self, text: str) -> str:
        for placeholder, name, *_ in self._people:
            text = text.replace(placeholder, name)
        return text


def _clean(text: str) -> str:
    cleaned, flags = sanitize_external(text or "")
    return DISCARDED if any("istruzione" in f for f in flags) else cleaned


def _name(text: str, mask: PersonMask) -> str | None:
    """Nome di un'azienda o agenzia verso l'AI: ripulito come un estratto; con istruzioni o col nome della persona
    non parte."""
    cleaned = _clean(text)
    return None if cleaned == DISCARDED else mask.safe(cleaned)


def _outgoing(items: list[Evidence], mask: PersonMask) -> list[Evidence]:
    """Le prove come partono: ripulite e col segnaposto; quelle in cui il nome resta (anche nel sito) si tolgono."""
    out = []
    for item in items:
        excerpt, site = mask.safe(_clean(item.excerpt)), mask.safe(item.site)
        if excerpt is None or site is None:
            continue
        out.append(item.model_copy(update={"excerpt": excerpt, "site": site, "title": "", "url": None}))
    return out


def _payload(subjects: list[Subject], evidence: list[Evidence], signals: list[Evidence],
             mask: PersonMask) -> dict[str, Any]:
    soggetti = []
    for subject in subjects:
        if subject.kind == "persona":
            entry = {"tipo": "persona", "nome": mask.placeholders.get(subject.name, "<PERSONA>")}
        else:
            entry = {"tipo": subject.kind, "nome": _name(subject.name, mask) or subject.kind}
        if subject.employer and (employer := _name(subject.employer, mask)):
            entry["per_conto_di"] = employer
        soggetti.append(entry)
    prove = []
    for item in evidence:
        row: dict[str, Any] = {"n": item.n, "categoria": item.category, "sito": item.site,
                               "data": item.published_at.isoformat() if item.published_at else "non indicata",
                               "estratto": item.excerpt, "corrispondenza": item.match}
        if item.rating is not None:
            row["voto"] = item.rating
        prove.append(row)
    return {"compito": "reputazione", "soggetti": soggetti, "prove": prove,
            "segnali_annuncio": [{"n": s.n, "estratto": s.excerpt} for s in signals]}


def _items[T: BaseModel](raw: Any, model: type[T]) -> tuple[list[T], int]:
    kept, dropped = [], 0
    for value in raw if isinstance(raw, list) else []:
        try:
            kept.append(model.model_validate(value))
        except ValidationError:
            dropped += 1
    return kept, dropped


def _parse(out: dict[str, Any]) -> Report:
    """Uscita del modello → `Report`, scartando (e contando) le voci fuori schema."""
    giudizio, lost = _items(out.get("giudizio"), Sentence)
    allarmi, lost_alarms = _items(out.get("allarmi"), Alarm)
    found = out.get("sezioni")
    raw_sections: dict[str, Any] = found if isinstance(found, dict) else {}
    sections: dict[str, list[SectionSentence]] = {}
    for name in Sections.model_fields:
        sections[name], dropped = _items(raw_sections.get(name), SectionSentence)
        lost += dropped
    allarmi = [a.model_copy(update={"isolata": False}) for a in allarmi]  # lo decide la verifica locale
    return Report(giudizio=giudizio[:GIUDIZIO_MAX], allarmi=allarmi, sezioni=Sections(**sections),
                  tolte=lost + lost_alarms)


def _unmask(report: Report, mask: PersonMask) -> Report:
    def fix[S: BaseModel](items: list[S]) -> list[S]:
        return [s.model_copy(update={"frase": mask.unmask(s.frase)}) for s in items]  # type: ignore[attr-defined]

    sections = Sections(**{name: fix(getattr(report.sezioni, name)) for name in Sections.model_fields})
    return report.model_copy(update={"giudizio": fix(report.giudizio), "allarmi": fix(report.allarmi),
                                     "sezioni": sections})


def synthesize(session: Session, subjects: list[Subject], evidence: list[Evidence], signals: list[Evidence], *,
               profile_id: uuid.UUID, hidden: list[Subject] | None = None) -> Report:
    """Prove numerate (max 60) + segnali locali → `run_role(data=Data.PUBLIC_TEXT)`; poi la verifica locale.
    `hidden`: persone dell'annuncio escluse dall'indagine (casella spenta), il cui nome va mascherato lo stesso.
    Senza prove né segnali nessuna chiamata: resoconto vuoto («Online si trova poco»). `AllModelsFailed` passa al
    chiamante (il servizio la mostra come errore dell'indagine)."""
    people = [s for s in subjects if s.kind == "persona"]
    mask = PersonMask(people + [s for s in hidden or [] if s.kind == "persona"])
    sent, sent_signals = _outgoing(select(evidence), mask), _outgoing(signals, mask)
    if not sent and not sent_signals:
        return Report()
    out = run_role(ROLE, _payload(subjects, sent, sent_signals, mask), profile_id=profile_id, session=session,
                   data=Data.PUBLIC_TEXT, skills=["persona"] if people else None)
    report, _reasons = check(_parse(out), sent + sent_signals)
    log.info("Indagine: sintesi con %d prove, %d frasi tolte", len(sent) + len(sent_signals), report.tolte)
    return _unmask(report, mask)
