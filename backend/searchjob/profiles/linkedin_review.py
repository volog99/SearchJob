"""Revisione di LinkedIn (spec connettori e carriera §2.4): l'utente incolla titolo, «Informazioni» e competenze; il
Revisore propone versioni per i ruoli cercati. Ogni proposta passa la verifica di fedeltà sul profilo: un testo che
aggiunge fatti si toglie e si spiega perché; un nome proprio che non risulta dal profilo si segnala «da verificare».
Nessun accesso a LinkedIn: l'utente copia a mano."""

import re
import unicodedata
from typing import Any

from pydantic import BaseModel, Field
from rapidfuzz import fuzz, utils
from sqlmodel import Session

from searchjob.agent_errors import service as agent_errors
from searchjob.ai.runner import run_role
from searchjob.cv import check_fidelity
from searchjob.profiles.preferences import Preferences
from searchjob.profiles.sheet import Sheet

ROLE = "revisore_linkedin"
MAX_ROLES = 3
TITLE_MAX, ABOUT_MAX, MAX_SKILLS = 220, 2600, 15  # limiti di LinkedIn per titolo e «Informazioni»
TITLE_MIN = 80  # somiglianza minima con una posizione della scheda (come cv.fidelity per i titoli)
_NUM = re.compile(r"\d+")
_SKILL_SOURCES = ("skills", "work", "education", "certificates", "attestati")
# Nomi propri: parole maiuscole consecutive. Quella a inizio frase o dopo « | » non conta: è solo la maiuscola.
_PROPER = re.compile(r"[A-ZÀ-Þ][\wÀ-ÿ&'-]*(?:[ \t]+[A-ZÀ-Þ][\wÀ-ÿ&'-]*)*")
_BOUNDARY = re.compile(r"(?:^|[.!?|\n•·])\s*$")
# Esperienza dichiarata («ho lavorato come X», «sono stato X»), non l'obiettivo («cerco lavoro come X»).
_DONE_AS = re.compile(r"(?<!cerco )(?<!cerca )\b(?:ho lavorato|lavoro|lavoravo|ho fatto esperienza)\s+come\s+"
                      r"([a-zà-ÿ]+(?:\s+[a-zà-ÿ]+)?)", re.I)
NO_ROLE = ("Scrivi la professione che cerchi nelle Preferenze (mansioni) o il tuo titolo nel profilo: le proposte "
           "sono per quei ruoli.")
NO_FACTS = ("Aggiungi al profilo almeno un'esperienza o una competenza: le proposte usano solo i fatti del profilo, "
            "mai fatti inventati.")


class LinkedInIn(BaseModel):
    titolo: str = Field(default="", max_length=300)
    informazioni: str = Field(default="", max_length=3000)
    competenze: list[str] = Field(default_factory=list, max_length=100)


class LinkedInProposal(BaseModel):
    ruolo: str
    titolo: str = ""
    informazioni: str = ""
    competenze: list[str] = []
    da_verificare: list[str] = []  # nomi propri del testo che non risultano dal profilo: l'utente controlla


class LinkedInReview(BaseModel):
    ruoli: list[str]
    proposte: list[LinkedInProposal]
    tolti: list[str] = []  # cosa è stato tolto perché non risulta dal profilo, e perché


class NothingToReview(ValueError):
    """Profilo senza ruolo o senza fatti: nessuna chiamata all'AI."""


def _fold(text: str) -> str:
    folded = unicodedata.normalize("NFD", text.lower())
    return " ".join("".join(c for c in folded if not unicodedata.combining(c)).split())


def target_roles(profile: Any) -> list[str]:
    """Mansioni cercate (al massimo 3); altrimenti il titolo della scheda o l'ultima posizione."""
    prefs = Preferences.model_validate(profile.preferences or {})
    sheet = Sheet.model_validate(profile.sheet or {})
    wanted = [r.strip() for r in prefs.roles_wanted if r and r.strip()]
    fallback = [t.strip() for t in [sheet.basics.label, *(w.position for w in sheet.work)] if t and t.strip()]
    return list(dict.fromkeys(wanted))[:MAX_ROLES] or fallback[:1]


def _values(data: Any) -> list[str]:
    """Solo i valori, mai le chiavi JSON come «name» o «level»."""
    if isinstance(data, dict):
        return [v for item in data.values() for v in _values(item)]
    if isinstance(data, list):
        return [v for item in data for v in _values(item)]
    return [] if data is None or data == "" else [str(data)]


class _Facts:
    """Cosa risulta dalla scheda: competenze, parole note, numeri e posizioni. I numeri vengono da tutta la scheda
    tranne i recapiti, quindi anche dalle date di lavoro e studio (rischio accettato: «dal 2018» è un fatto vero)."""

    def __init__(self, sheet: Sheet, roles: list[str]) -> None:
        dump = sheet.model_dump(mode="json")
        basics = dump.pop("basics", {}) or {}
        location = basics.get("location") or {}
        known = [*_values(dump), basics.get("label") or "", basics.get("summary") or "",
                 location.get("city") or "", location.get("region") or "", *roles, "LinkedIn"]
        self.skills = " | ".join(_fold(v) for k in _SKILL_SOURCES for v in _values(dump.get(k)))
        self.words = set(re.findall(r"\w+", _fold(" ".join(known))))
        self.numbers = set(_NUM.findall(" ".join(known)))
        self.titles = [t for t in [sheet.basics.label, *(w.position for w in sheet.work)] if t and t.strip()]

    def has_skill(self, name: str) -> bool:
        """Per parola intera fra competenze, esperienze, istruzione e attestati: «Go» non vale «Google»."""
        return re.search(rf"(?<!\w){re.escape(_fold(name))}(?!\w)", self.skills) is not None

    def unknown_names(self, text: str) -> list[str]:
        out: list[str] = []
        for m in _PROPER.finditer(text):
            words = m.group(0).split()[1:] if _BOUNDARY.search(text[:m.start()]) else m.group(0).split()
            if any(w not in self.words for w in re.findall(r"\w+", _fold(" ".join(words)))):
                out.append(" ".join(words))
        return list(dict.fromkeys(out))

    def invented_roles(self, text: str) -> list[str]:
        return [m.group(1) for m in _DONE_AS.finditer(text)
                if not any(fuzz.token_set_ratio(m.group(1), t, processor=utils.default_process) >= TITLE_MIN
                           for t in self.titles)]


def _problems(sheet: Sheet, facts: _Facts, text: str) -> list[str]:
    found = [v.detail for v in check_fidelity(sheet, text)]
    if invented := sorted(set(_NUM.findall(text)) - facts.numbers):
        found.append(f"numeri {', '.join(invented)} non presenti nel profilo")
    found += [f"esperienza come «{r}» non presente nel profilo" for r in facts.invented_roles(text)]
    return found


def _checked(sheet: Sheet, facts: _Facts, item: dict[str, Any], tolti: list[str]) -> LinkedInProposal | None:
    ruolo = str(item.get("ruolo") or "").strip()[:120]
    fields: dict[str, str] = {}
    for name, label, limit in (("titolo", "Titolo", TITLE_MAX), ("informazioni", "«Informazioni»", ABOUT_MAX)):
        text = str(item.get(name) or "").strip()[:limit].strip()
        if text and (problems := _problems(sheet, facts, text)):
            tolti.append(f"{label} per «{ruolo}» tolto: {'; '.join(problems)}")
            text = ""
        fields[name] = text
    skills: list[str] = []
    for raw in item.get("competenze") or []:
        name = str(raw).strip()
        if not name:
            continue
        if facts.has_skill(name):
            skills.append(name)
        else:
            tolti.append(f"Competenza «{name}» non risulta dal profilo: aggiungila al profilo se è vera")
    check = [*facts.unknown_names(fields["titolo"]), *facts.unknown_names(fields["informazioni"])]
    proposal = LinkedInProposal(ruolo=ruolo, competenze=list(dict.fromkeys(skills))[:MAX_SKILLS],
                                da_verificare=list(dict.fromkeys(check)), **fields)
    return proposal if proposal.titolo or proposal.informazioni or proposal.competenze else None


def review(session: Session, profile: Any, body: LinkedInIn) -> LinkedInReview:
    sheet = Sheet.model_validate(profile.sheet or {})
    roles = target_roles(profile)
    if not roles:
        raise NothingToReview(NO_ROLE)
    if not (sheet.work or sheet.skills):
        raise NothingToReview(NO_FACTS)
    out = run_role(ROLE, {"ruoli": roles, "scheda": sheet.model_dump(mode="json", exclude_none=True),
                          "linkedin_attuale": body.model_dump()}, profile_id=profile.id, session=session)
    facts = _Facts(sheet, roles)
    tolti: list[str] = []
    proposals = [p for item in (out.get("proposte") or [])[:MAX_ROLES] if isinstance(item, dict)
                 if (p := _checked(sheet, facts, item, tolti))]
    if tolti or any(p.da_verificare for p in proposals):
        agent_errors.record(session, ROLE, "bozza_non_fedele", f"Revisione LinkedIn: {len(tolti)} parti tolte, "
                            f"{sum(len(p.da_verificare) for p in proposals)} nomi da verificare", profile_id=profile.id)
    return LinkedInReview(ruoli=roles, proposte=proposals, tolti=tolti)
